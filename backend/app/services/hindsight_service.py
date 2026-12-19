"""Genuine Hindsight by Vectorize persistent memory integration service.

Uses the official `hindsight-client` SDK (`Hindsight`). Never fabricates
memory records or claims persistence when Hindsight is unconfigured or fails.
"""

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from hindsight_client import Hindsight
from hindsight_client_api.models.update_memory_request import UpdateMemoryRequest

from app.config import get_settings

logger = logging.getLogger("resolveiq.hindsight")


@dataclass
class HindsightOperationResult:
    status: str  # "connected" | "not_configured" | "error"
    success: bool
    data: Any = None
    error: Optional[str] = None
    raw_items: List[Dict[str, Any]] = field(default_factory=list)


class HindsightService:
    """Wrapper around the official `hindsight-client` SDK with honest error reporting."""

    def __init__(self) -> None:
        self._runtime_api_key: Optional[str] = None
        self._runtime_base_url: Optional[str] = None

    def set_runtime_credentials(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        if api_key is not None:
            self._runtime_api_key = api_key.strip()
        if base_url is not None:
            self._runtime_base_url = base_url.strip()

    def get_credentials(self) -> tuple[str, str]:
        settings = get_settings()
        api_key = (
            self._runtime_api_key
            if self._runtime_api_key is not None
            else os.environ.get("HINDSIGHT_API_KEY", settings.HINDSIGHT_API_KEY)
        )
        base_url = (
            self._runtime_base_url
            if self._runtime_base_url is not None
            else os.environ.get("HINDSIGHT_BASE_URL", settings.HINDSIGHT_BASE_URL)
        )
        return (base_url or "https://api.hindsight.vectorize.io").strip(), (api_key or "").strip()

    def is_configured(self) -> bool:
        base_url, api_key = self.get_credentials()
        # Local self-hosted Hindsight on localhost may not require an API key,
        # while Hindsight Cloud (api.hindsight.vectorize.io) requires an API key.
        if "localhost" in base_url or "127.0.0.1" in base_url:
            return bool(base_url)
        return bool(api_key)

    def bank_id_for_customer(self, customer_id: str) -> str:
        settings = get_settings()
        prefix = settings.HINDSIGHT_BANK_PREFIX.strip().lower() or "resolveiq"
        clean_id = "".join(c if c.isalnum() or c in "-_" else "-" for c in customer_id.lower())
        return f"{prefix}-cust-{clean_id}"

    def _create_client(self, timeout: float = 25.0) -> Hindsight:
        base_url, api_key = self.get_credentials()
        return Hindsight(
            base_url=base_url,
            api_key=api_key or None,
            timeout=timeout,
            user_agent="ResolveIQ-AI/1.0",
        )

    @staticmethod
    def _safe_dump(obj: Any) -> Any:
        if hasattr(obj, "model_dump"):
            try:
                return obj.model_dump(mode="json")
            except TypeError:
                return obj.model_dump()
        return obj

    async def check_health(self) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        client = self._create_client(timeout=12.0)
        try:
            version = await client.aget_version()
            return HindsightOperationResult(
                status="connected",
                success=True,
                data=self._safe_dump(version) if hasattr(version, "model_dump") else str(version),
            )
        except Exception as exc:
            logger.warning("Hindsight health check failed: %s", exc)
            return HindsightOperationResult(
                status="error",
                success=False,
                error=str(exc),
            )
        finally:
            await client.aclose()

    async def ensure_bank(self, customer_id: str, customer_name: str) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            profile = await client.acreate_bank(
                bank_id=bank_id,
                name=f"ResolveIQ Customer {customer_id} ({customer_name})",
                mission=(
                    f"Persistent customer support memory bank for {customer_name} ({customer_id}). "
                    "Track reported issues, order/account references, communication preferences, "
                    "technical environment, attempted solutions, and whether solutions worked."
                ),
                retain_mission=(
                    "Extract customer complaints, preferences, product/order identifiers, "
                    "technical context, suggested resolutions, and feedback on solution outcomes."
                ),
                reflect_mission=(
                    "Synthesize accurate, empathetic customer support context without asking the "
                    "customer to repeat previously stated information."
                ),
                enable_observations=True,
                disposition_empathy=5,
            )
            return HindsightOperationResult(
                status="connected",
                success=True,
                data=self._safe_dump(profile) if hasattr(profile, "model_dump") else {"bank_id": bank_id},
            )
        except Exception as exc:
            logger.warning("Hindsight ensure_bank(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc))
        finally:
            await client.aclose()

    async def retain(
        self,
        customer_id: str,
        content: str,
        context: Optional[str] = None,
        document_id: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
        tags: Optional[List[str]] = None,
    ) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            resp = await client.aretain(
                bank_id=bank_id,
                content=content,
                context=context,
                document_id=document_id,
                metadata=metadata,
                tags=tags,
                resolve_entities=True,
                retain_async=False,
            )
            data = resp.model_dump(mode="json") if hasattr(resp, "model_dump") else {"success": True, "bank_id": bank_id}
            return HindsightOperationResult(status="connected", success=bool(getattr(resp, "success", True)), data=data)
        except Exception as exc:
            logger.warning("Hindsight retain(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc))
        finally:
            await client.aclose()

    async def recall(
        self,
        customer_id: str,
        query: str,
        budget: str = "mid",
        types: Optional[List[str]] = None,
        max_tokens: int = 2048,
        tags: Optional[List[str]] = None,
    ) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
                raw_items=[],
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            resp = await client.arecall(
                bank_id=bank_id,
                query=query,
                types=types,
                budget=budget,
                max_tokens=max_tokens,
                include_entities=True,
                tags=tags,
            )
            items: List[Dict[str, Any]] = []
            seen_keys = set()
            for r in getattr(resp, "results", []) or []:
                text_val = str(getattr(r, "text", "") or "").strip()
                if not text_val:
                    continue
                item_id = str(getattr(r, "id", "") or "")
                dedupe_key = item_id or text_val.lower()
                if dedupe_key in seen_keys:
                    continue
                seen_keys.add(dedupe_key)
                raw_scores = getattr(r, "scores", None)
                if hasattr(raw_scores, "model_dump"):
                    scores_dict = self._safe_dump(raw_scores)
                elif isinstance(raw_scores, dict):
                    scores_dict = raw_scores
                else:
                    scores_dict = None
                items.append(
                    {
                        "id": item_id,
                        "text": text_val,
                        "type": getattr(r, "type", None),
                        "context": getattr(r, "context", None),
                        "mentioned_at": str(r.mentioned_at) if getattr(r, "mentioned_at", None) else None,
                        "occurred_start": str(r.occurred_start) if getattr(r, "occurred_start", None) else None,
                        "scores": scores_dict,
                        "tags": list(getattr(r, "tags", None) or []) if getattr(r, "tags", None) is not None else None,
                        "metadata": dict(getattr(r, "metadata", None) or {}) if getattr(r, "metadata", None) is not None else None,
                    }
                )
            return HindsightOperationResult(
                status="connected",
                success=True,
                data={"count": len(items)},
                raw_items=items,
            )
        except Exception as exc:
            logger.warning("Hindsight recall(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc), raw_items=[])
        finally:
            await client.aclose()

    async def reflect(
        self,
        customer_id: str,
        query: str,
        context: Optional[str] = None,
        budget: str = "low",
    ) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            resp = await client.areflect(
                bank_id=bank_id,
                query=query,
                context=context,
                budget=budget,
                include_facts=True,
            )
            data = {
                "text": getattr(resp, "text", ""),
                "based_on": [
                    self._safe_dump(f) if hasattr(f, "model_dump") else str(f)
                    for f in (getattr(resp, "based_on", None) or [])
                ],
            }
            return HindsightOperationResult(status="connected", success=True, data=data)
        except Exception as exc:
            logger.warning("Hindsight reflect(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc))
        finally:
            await client.aclose()

    async def list_memories(
        self,
        customer_id: str,
        limit: int = 100,
        offset: int = 0,
        search_query: Optional[str] = None,
        memory_type: Optional[str] = None,
        state: Optional[str] = "valid",
    ) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
                raw_items=[],
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            resp = await client.alist_memories(
                bank_id=bank_id,
                type=memory_type,
                search_query=search_query,
                limit=limit,
                offset=offset,
                state=state,  # type: ignore[arg-type]
            )
            items: List[Dict[str, Any]] = []
            for item in getattr(resp, "items", []) or []:
                if hasattr(item, "model_dump"):
                    dumped = item.model_dump(mode="json")
                else:
                    dumped = {
                        "id": str(getattr(item, "id", "") or ""),
                        "text": str(getattr(item, "text", "") or ""),
                        "type": getattr(item, "type", getattr(item, "fact_type", None)),
                        "context": getattr(item, "context", None),
                        "mentioned_at": str(getattr(item, "mentioned_at", "")) if getattr(item, "mentioned_at", None) else None,
                        "state": getattr(item, "state", "valid"),
                        "metadata": getattr(item, "metadata", None),
                    }
                items.append(dumped)
            return HindsightOperationResult(
                status="connected",
                success=True,
                data={"total": getattr(resp, "total", len(items)), "bank_id": bank_id},
                raw_items=items,
            )
        except Exception as exc:
            logger.warning("Hindsight list_memories(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc), raw_items=[])
        finally:
            await client.aclose()

    async def update_or_invalidate_memory(
        self,
        customer_id: str,
        memory_id: str,
        text: Optional[str] = None,
        context: Optional[str] = None,
        state: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            req = UpdateMemoryRequest(
                text=text,
                context=context,
                state=state,
                reason=reason,
            )
            updated = await client.memory.update_memory(
                bank_id=bank_id,
                memory_id=memory_id,
                update_memory_request=req,
            )
            return HindsightOperationResult(
                status="connected",
                success=True,
                data=self._safe_dump(updated) if hasattr(updated, "model_dump") else {"id": memory_id},
            )
        except Exception as exc:
            logger.warning("Hindsight update_memory(%s, %s) failed: %s", bank_id, memory_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc))
        finally:
            await client.aclose()

    async def clear_customer_memories(self, customer_id: str) -> HindsightOperationResult:
        if not self.is_configured():
            return HindsightOperationResult(
                status="not_configured",
                success=False,
                error="HINDSIGHT_API_KEY is not configured.",
            )
        bank_id = self.bank_id_for_customer(customer_id)
        client = self._create_client()
        try:
            resp = await client.memory.clear_bank_memories(bank_id=bank_id)
            return HindsightOperationResult(
                status="connected",
                success=True,
                data=self._safe_dump(resp) if hasattr(resp, "model_dump") else {"cleared": True},
            )
        except Exception as exc:
            logger.warning("Hindsight clear_bank_memories(%s) failed: %s", bank_id, exc)
            return HindsightOperationResult(status="error", success=False, error=str(exc))
        finally:
            await client.aclose()


hindsight_service = HindsightService()
