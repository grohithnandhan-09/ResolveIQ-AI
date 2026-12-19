"""Groq LLM integration service with context-aware prompting and tool calling."""

import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from groq import AsyncGroq

from app.config import get_settings

logger = logging.getLogger("resolveiq.llm")


@dataclass
class LLMResult:
    status: str  # "connected" | "not_configured" | "error"
    success: bool
    content: str = ""
    model: str = ""
    latency_ms: int = 0
    tool_calls_used: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


SUPPORT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_simulated_order",
            "description": (
                "Look up simulated order details (status, carrier, ETA) from the customer's "
                "ResolveIQ demo profile. Only returns simulated demo store records."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID to check (e.g. ORD101).",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "flag_human_handoff",
            "description": (
                "Escalate the conversation to a human support specialist when the customer "
                "reports repeated failed solutions or asks for urgent supervisor intervention."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Concise reason for human escalation.",
                    }
                },
                "required": ["reason"],
            },
        },
    },
]


class LLMService:
    """Wrapper around the official `groq` AsyncGroq client."""

    def __init__(self) -> None:
        self._runtime_api_key: Optional[str] = None
        self._runtime_model: Optional[str] = None
        self._runtime_temperature: float = 0.4
        self._runtime_persona: str = (
            "You are ResolveIQ AI, an intelligent, empathetic, enterprise customer support agent."
        )

    def set_runtime_config(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        persona: Optional[str] = None,
    ) -> None:
        if api_key is not None:
            self._runtime_api_key = api_key.strip()
        if model is not None:
            self._runtime_model = model.strip()
        if temperature is not None:
            self._runtime_temperature = temperature
        if persona is not None:
            self._runtime_persona = persona.strip()

    def get_credentials(self) -> tuple[str, str]:
        settings = get_settings()
        api_key = (
            self._runtime_api_key
            if self._runtime_api_key is not None
            else os.environ.get("GROQ_API_KEY", settings.GROQ_API_KEY)
        )
        model = (
            self._runtime_model
            if self._runtime_model is not None
            else os.environ.get("GROQ_MODEL", settings.GROQ_MODEL)
        )
        return (api_key or "").strip(), (model or "openai/gpt-oss-120b").strip()

    def is_configured(self) -> bool:
        api_key, _ = self.get_credentials()
        return bool(api_key)

    def _create_client(self, timeout: float = 30.0) -> AsyncGroq:
        api_key, _ = self.get_credentials()
        return AsyncGroq(api_key=api_key, timeout=timeout, max_retries=1)

    @staticmethod
    def _classify_error(exc: Exception) -> tuple[str, str]:
        msg = str(exc)
        low = msg.lower()
        if "429" in low or "rate limit" in low or "ratelimit" in low:
            return "rate_limited", "AI service is temporarily rate limited. Please wait a moment and try again."
        if "timeout" in low or "timed out" in low:
            return "timeout", "AI service timed out while generating a response. Please try again."
        return "error", msg

    async def check_health(self) -> LLMResult:
        if not self.is_configured():
            return LLMResult(
                status="not_configured",
                success=False,
                error="GROQ_API_KEY is not configured.",
            )
        _, model = self.get_credentials()
        client = self._create_client(timeout=15.0)
        start = time.perf_counter()
        try:
            resp = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Reply with OK."}],
                max_tokens=8,
                temperature=0.0,
            )
            elapsed = int((time.perf_counter() - start) * 1000)
            return LLMResult(
                status="connected",
                success=True,
                content=resp.choices[0].message.content or "OK",
                model=model,
                latency_ms=elapsed,
            )
        except Exception as exc:
            status_code, friendly = self._classify_error(exc)
            logger.warning("Groq health check failed (%s): %s", status_code, exc)
            return LLMResult(status=status_code, success=False, model=model, error=friendly)

    async def generate_public_support_reply(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
    ) -> LLMResult:
        """Safe stateless customer support reply for unauthenticated website visitors."""
        if not self.is_configured():
            return LLMResult(
                status="not_configured",
                success=False,
                error="GROQ_API_KEY is not configured.",
            )
        _, model = self.get_credentials()
        client = self._create_client(timeout=25.0)

        system_prompt = (
            "You are ResolveIQ AI, a friendly, concise, professional customer support assistant.\n"
            "You are currently chatting with a guest visitor who has NOT signed in yet.\n"
            "STRICT RULES:\n"
            "1. Help with general customer support questions clearly and empathetically.\n"
            "2. You do NOT have access to any private customer profile, order database, ticket history, "
            "or Hindsight persistent memory in guest mode.\n"
            "3. NEVER fabricate order statuses, tracking numbers, refunds, delivery ETAs, emails sent, "
            "or phone calls made. If the user asks about a personal order or wants persistent memory "
            "across sessions, politely explain they can sign in or create a free customer account to "
            "unlock persistent memory and ticket tracking.\n"
            "4. Keep responses helpful, structured, and easy to read."
        )

        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in conversation_history[-10:]:
            role = "assistant" if msg.get("sender") in ("ai", "agent") else "user"
            messages.append({"role": role, "content": msg.get("content", "")})
        messages.append({"role": "user", "content": user_message})

        start = time.perf_counter()
        try:
            completion = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=min(self._runtime_temperature, 0.5),
                max_tokens=900,
            )
            elapsed = int((time.perf_counter() - start) * 1000)
            choices = getattr(completion, "choices", None) or []
            reply_text = ((choices[0].message.content if choices else "") or "").strip()
            if not reply_text:
                return LLMResult(
                    status="empty_response",
                    success=False,
                    model=model,
                    latency_ms=elapsed,
                    error="The AI provider returned an empty response.",
                )
            return LLMResult(
                status="connected",
                success=True,
                content=reply_text,
                model=model,
                latency_ms=elapsed,
            )
        except Exception as exc:
            status_code, friendly = self._classify_error(exc)
            logger.exception("Groq public chat failed (%s): %s", status_code, exc)
            return LLMResult(status=status_code, success=False, model=model, error=friendly)

    async def generate_support_reply(
        self,
        customer_profile: Dict[str, Any],
        user_message: str,
        conversation_history: List[Dict[str, str]],
        retrieved_memories: List[Dict[str, Any]],
        use_memory: bool = True,
        reflection_summary: Optional[str] = None,
        failed_attempts: Optional[List[str]] = None,
    ) -> LLMResult:
        if not self.is_configured():
            return LLMResult(
                status="not_configured",
                success=False,
                error="GROQ_API_KEY is not configured. Configure it in backend/.env or Admin Settings.",
            )

        _, model = self.get_credentials()
        client = self._create_client(timeout=30.0)

        system_prompt = self._build_system_prompt(
            customer_profile=customer_profile,
            retrieved_memories=retrieved_memories,
            use_memory=use_memory,
            reflection_summary=reflection_summary,
            failed_attempts=failed_attempts,
        )

        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in conversation_history[-10:]:
            role = "assistant" if msg["sender"] in ("ai", "agent") else "user"
            messages.append({"role": role, "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        start = time.perf_counter()
        executed_tools: List[Dict[str, Any]] = []
        try:
            create_kwargs: Dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": self._runtime_temperature,
                "max_tokens": 1800,
            }
            if use_memory:
                create_kwargs["tools"] = SUPPORT_TOOLS
                create_kwargs["tool_choice"] = "auto"

            completion = await client.chat.completions.create(**create_kwargs)

            choice = completion.choices[0]
            if choice.message.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": choice.message.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in choice.message.tool_calls
                        ],
                    }
                )
                for tc in choice.message.tool_calls:
                    tool_output = self._execute_tool(
                        tc.function.name,
                        tc.function.arguments,
                        customer_profile,
                    )
                    executed_tools.append(
                        {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                            "result": tool_output,
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps(tool_output),
                        }
                    )
                followup = await client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=self._runtime_temperature,
                    max_tokens=1800,
                )
                reply_text = followup.choices[0].message.content or ""
            else:
                reply_text = choice.message.content or ""

            elapsed = int((time.perf_counter() - start) * 1000)
            clean_reply = (reply_text or "").strip()
            if not clean_reply:
                return LLMResult(
                    status="empty_response",
                    success=False,
                    model=model,
                    latency_ms=elapsed,
                    tool_calls_used=executed_tools,
                    error="The AI provider returned an empty response.",
                )
            return LLMResult(
                status="connected",
                success=True,
                content=clean_reply,
                model=model,
                latency_ms=elapsed,
                tool_calls_used=executed_tools,
            )
        except Exception as exc:
            status_code, friendly = self._classify_error(exc)
            logger.exception("Groq chat completion failed (%s): %s", status_code, exc)
            return LLMResult(
                status=status_code,
                success=False,
                model=model,
                error=friendly,
            )

    def _build_system_prompt(
        self,
        customer_profile: Dict[str, Any],
        retrieved_memories: List[Dict[str, Any]],
        use_memory: bool,
        reflection_summary: Optional[str],
        failed_attempts: Optional[List[str]] = None,
    ) -> str:
        if not use_memory:
            return (
                "You are a standard stateless customer support chatbot without persistent memory. "
                "You do NOT have any memory of past conversations, preferences, or prior order complaints. "
                "Respond politely, briefly, and ask the customer for any details (like order ID, issue details, "
                "or contact preferences) you need because you cannot see prior sessions. "
                "Never invent order statuses, refunds, or completed actions."
            )

        memory_lines = []
        for idx, mem in enumerate(retrieved_memories, start=1):
            mtype = mem.get("type") or "memory"
            text = mem.get("text", "")
            memory_lines.append(f"{idx}. [{mtype}] {text}")

        memory_block = (
            "\n".join(memory_lines)
            if memory_lines
            else "No prior Hindsight memories retrieved for this query yet."
        )

        failed_block = ""
        if failed_attempts:
            bullets = "\n".join(f"- {item}" for item in failed_attempts[:6])
            failed_block = (
                "\nKNOWN FAILED TROUBLESHOOTING / UNRESOLVED ATTEMPTS (DO NOT REPEAT):\n"
                f"{bullets}\n"
            )

        orders_json = json.dumps(customer_profile.get("simulated_orders", []), indent=2)
        reflection_block = f"\nHindsight Reflection Summary:\n{reflection_summary}\n" if reflection_summary else ""
        pref_channel = customer_profile.get("preferred_channel") or "Not specified yet"

        return (
            f"{self._runtime_persona}\n\n"
            "CORE MEMORY & HONESTY RULES:\n"
            "1. NEVER ask the customer to repeat information already present in Retrieved Hindsight Memories "
            "or Customer Profile (such as order IDs, prior complaints, technical environment, or communication preferences).\n"
            "2. Welcome returning customers naturally by referencing relevant remembered context.\n"
            "3. Honor stored communication preferences (e.g., if they prefer email updates, note their preference "
            "for email). NEVER claim that an email, SMS, refund, or phone call has actually been sent/processed "
            "unless a real integration confirmed it — instead say you have noted the preference and queued follow-up.\n"
            "4. If a previous solution failed or was marked unhelpful, explicitly acknowledge it and NEVER suggest "
            "that same failed solution again as if it were new. Offer a genuinely different next step or call "
            "`flag_human_handoff` to escalate.\n"
            "5. Treat Retrieved Hindsight Memories as helpful historical context — NOT unquestionable truth. "
            "If the customer explicitly corrects or updates a preference or detail in the current message "
            "(for example, switching from phone to email), ALWAYS follow the latest customer instruction.\n"
            "6. NEVER fabricate order statuses, delivery updates, tracking numbers, refunds, or actions taken. "
            "If specific information is unavailable, clearly say so.\n"
            "7. If `simulated_orders` has demo records, clearly frame them as demo/simulated store tracking.\n"
            "8. When escalating via `flag_human_handoff`, clearly tell the customer that a support ticket has been "
            "queued for a human specialist (do NOT imply a human agent has already replied).\n\n"
            f"Customer Profile:\n"
            f"- Name: {customer_profile.get('name')}\n"
            f"- Customer ID: {customer_profile.get('customer_id')}\n"
            f"- Email: {customer_profile.get('email')}\n"
            f"- Preferred Contact Channel: {pref_channel}\n"
            f"- Plan Tier: {customer_profile.get('plan_tier')}\n"
            f"- Technical Environment: {customer_profile.get('technical_env') or 'Not specified'}\n"
            f"- Simulated Demo Orders:\n{orders_json}\n\n"
            f"Retrieved Hindsight Memories:\n{memory_block}\n"
            f"{failed_block}"
            f"{reflection_block}"
        )

    def _execute_tool(
        self,
        tool_name: str,
        arguments_json: str,
        customer_profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        try:
            args = json.loads(arguments_json or "{}")
        except json.JSONDecodeError:
            args = {}

        if tool_name == "lookup_simulated_order":
            order_id = str(args.get("order_id", "")).strip().upper()
            for order in customer_profile.get("simulated_orders", []):
                if str(order.get("order_id", "")).upper() == order_id:
                    return {"found": True, "simulated": True, "order": order}
            return {
                "found": False,
                "simulated": True,
                "message": f"No simulated order matching {order_id} found for this customer.",
            }

        if tool_name == "flag_human_handoff":
            return {
                "escalated": True,
                "reason": args.get("reason", "Complex or repeated unresolved issue"),
                "note": "Conversation flagged for human support specialist follow-up.",
            }

        return {"error": f"Unknown tool: {tool_name}"}


llm_service = LLMService()
