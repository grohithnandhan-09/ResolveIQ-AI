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

    async def check_health(self) -> LLMResult:
        if not self.is_configured():
            return LLMResult(
                status="not_configured",
                success=False,
                error="GROQ_API_KEY is not configured.",
            )
        api_key, model = self.get_credentials()
        client = AsyncGroq(api_key=api_key)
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
            logger.warning("Groq health check failed: %s", exc)
            return LLMResult(status="error", success=False, model=model, error=str(exc))

    async def generate_support_reply(
        self,
        customer_profile: Dict[str, Any],
        user_message: str,
        conversation_history: List[Dict[str, str]],
        retrieved_memories: List[Dict[str, Any]],
        use_memory: bool = True,
        reflection_summary: Optional[str] = None,
    ) -> LLMResult:
        if not self.is_configured():
            return LLMResult(
                status="not_configured",
                success=False,
                error="GROQ_API_KEY is not configured. Configure it in backend/.env or Admin Settings.",
            )

        api_key, model = self.get_credentials()
        client = AsyncGroq(api_key=api_key)

        system_prompt = self._build_system_prompt(
            customer_profile=customer_profile,
            retrieved_memories=retrieved_memories,
            use_memory=use_memory,
            reflection_summary=reflection_summary,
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
            return LLMResult(
                status="connected",
                success=True,
                content=reply_text.strip(),
                model=model,
                latency_ms=elapsed,
                tool_calls_used=executed_tools,
            )
        except Exception as exc:
            logger.exception("Groq chat completion failed: %s", exc)
            return LLMResult(
                status="error",
                success=False,
                model=model,
                error=str(exc),
            )

    def _build_system_prompt(
        self,
        customer_profile: Dict[str, Any],
        retrieved_memories: List[Dict[str, Any]],
        use_memory: bool,
        reflection_summary: Optional[str],
    ) -> str:
        if not use_memory:
            return (
                "You are a standard stateless customer support chatbot without persistent memory. "
                "You do NOT have any memory of past conversations, preferences, or prior order complaints. "
                "Respond politely, briefly, and ask the customer for any details (like order ID, issue details, "
                "or contact preferences) you need because you cannot see prior sessions."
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

        orders_json = json.dumps(customer_profile.get("simulated_orders", []), indent=2)
        reflection_block = f"\nHindsight Reflection Summary:\n{reflection_summary}\n" if reflection_summary else ""

        return (
            f"{self._runtime_persona}\n\n"
            "CORE MEMORY RULES:\n"
            "1. NEVER ask the customer to repeat information already present in Retrieved Hindsight Memories "
            "(such as order IDs, prior complaints, technical environment, or communication preferences).\n"
            "2. Welcome returning customers naturally by referencing relevant remembered context.\n"
            "3. Honor stored communication preferences (e.g., if they prefer email updates, confirm updates will go via email).\n"
            "4. If a previous solution failed or was marked unhelpful, acknowledge that empathetically and offer a "
            "different concrete next step (or human specialist escalation) instead of repeating the failed advice.\n"
            "5. Simulated order data is demo-only internal context; clearly frame order updates as simulated store tracking "
            "when quoting order details, never claim live external carrier API access.\n\n"
            f"Customer Profile:\n"
            f"- Name: {customer_profile.get('name')}\n"
            f"- Customer ID: {customer_profile.get('customer_id')}\n"
            f"- Email: {customer_profile.get('email')}\n"
            f"- Plan Tier: {customer_profile.get('plan_tier')}\n"
            f"- Technical Environment: {customer_profile.get('technical_env') or 'Not specified'}\n"
            f"- Simulated Demo Orders:\n{orders_json}\n\n"
            f"Retrieved Hindsight Memories:\n{memory_block}\n"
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
