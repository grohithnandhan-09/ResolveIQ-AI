"""Hindsight Persistent Memory Inspector & Privacy Controls routes."""

import time
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import get_current_user, require_customer_scope, require_roles
from app.database import get_db
from app.models.entities import Customer, MemoryActivityLog, User
from app.schemas.schemas import (
    MemoryActivityLogOut,
    MemoryRecallRequest,
    MemoryRetainRequest,
    MemoryUpdateRequest,
)
from app.services.hindsight_service import HindsightOperationResult, hindsight_service
from app.services.memory_service import log_memory_activity, recall_customer_context

router = APIRouter(prefix="/api/memory", tags=["Hindsight Memory"])

_status_cache: dict = {"checked_at": 0.0, "health": None, "config_key": None}


@router.get("/status")
async def hindsight_status(
    refresh: bool = Query(False),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    base_url, api_key = hindsight_service.get_credentials()
    config_key = (base_url, api_key)
    now = time.monotonic()
    cache_ttl = max(0, settings.HINDSIGHT_STATUS_CACHE_SECONDS)
    allow_refresh = refresh and current_user.role == "admin"

    cached_health: Optional[HindsightOperationResult] = _status_cache.get("health")
    cache_valid = (
        not allow_refresh
        and cached_health is not None
        and _status_cache.get("config_key") == config_key
        and (now - float(_status_cache.get("checked_at", 0.0))) < cache_ttl
    )

    if cache_valid and cached_health is not None:
        health = cached_health
        from_cache = True
    else:
        health = await hindsight_service.check_health()
        _status_cache["checked_at"] = now
        _status_cache["health"] = health
        _status_cache["config_key"] = config_key
        from_cache = False

    if current_user.role != "admin":
        # Non-admins only receive non-sensitive availability state
        return {
            "configured": hindsight_service.is_configured(),
            "status": health.status,
            "success": health.success,
            "cached": from_cache,
        }
    return {
        "configured": hindsight_service.is_configured(),
        "status": health.status,
        "success": health.success,
        "cached": from_cache,
        "base_url": base_url,
        "api_key_masked": (f"{api_key[:6]}...{api_key[-4:]}" if len(api_key) > 10 else ("configured" if api_key else "")),
        "version_info": health.data,
        "error": health.error,
    }


@router.get("/{customer_id}")
async def list_customer_memories(
    customer_id: str,
    search: Optional[str] = Query(None),
    memory_type: Optional[str] = Query(None),
    state: Optional[str] = Query("valid"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await hindsight_service.list_memories(
        customer_id=cid,
        search_query=search,
        memory_type=memory_type,
        state=state,
        limit=100,
    )
    logs = (
        db.query(MemoryActivityLog)
        .filter(MemoryActivityLog.customer_id == cid)
        .order_by(MemoryActivityLog.created_at.desc())
        .limit(40)
        .all()
    )
    return {
        "customer_id": cid,
        "customer_name": customer.name,
        "bank_id": hindsight_service.bank_id_for_customer(cid),
        "hindsight_status": res.status,
        "success": res.success,
        "error": res.error,
        "total": (res.data or {}).get("total", len(res.raw_items)) if isinstance(res.data, dict) else len(res.raw_items),
        "memories": res.raw_items,
        "activity_logs": [MemoryActivityLogOut.model_validate(l) for l in logs],
    }


@router.post("/retain")
async def retain_memory(
    payload: MemoryRetainRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    cid = payload.customer_id.strip().upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    await hindsight_service.ensure_bank(cid, customer.name)
    doc_id = f"manual-{uuid.uuid4().hex[:10]}"
    res = await hindsight_service.retain(
        customer_id=cid,
        content=payload.content.strip(),
        context=payload.context or f"Agent-recorded {payload.category} memory for {customer.name}",
        document_id=doc_id,
        metadata={"customer_id": cid, "category": payload.category, "added_by": current_user.email},
        tags=payload.tags or [payload.category],
    )
    log_memory_activity(
        db=db,
        customer_id=cid,
        operation="retain",
        result=res,
        summary=(
            f"Retained {payload.category} memory into Hindsight."
            if res.success
            else f"Retain failed: {res.error}"
        ),
        category=payload.category,
        items_affected=1 if res.success else 0,
        payload_preview={"document_id": doc_id, "excerpt": payload.content[:180]},
    )
    if not res.success:
        raise HTTPException(status_code=503, detail=res.error or "Hindsight retain failed.")
    return {"success": True, "bank_id": hindsight_service.bank_id_for_customer(cid), "data": res.data}


@router.post("/recall")
async def recall_memories(
    payload: MemoryRecallRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, payload.customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await recall_customer_context(db=db, customer=customer, query=payload.query, budget=payload.budget)
    return {
        "customer_id": cid,
        "bank_id": hindsight_service.bank_id_for_customer(cid),
        "hindsight_status": res.status,
        "success": res.success,
        "error": res.error,
        "results": res.raw_items,
    }


@router.post("/{customer_id}/reflect")
async def reflect_customer_memories(
    customer_id: str,
    query: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    cid = customer_id.strip().upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await hindsight_service.reflect(customer_id=cid, query=query, budget="mid")
    log_memory_activity(
        db=db,
        customer_id=cid,
        operation="reflect",
        result=res,
        summary="Executed Hindsight reflect query." if res.success else f"Reflect failed: {res.error}",
        category="reflection",
        items_affected=1 if res.success else 0,
        payload_preview={"query": query[:140]},
    )
    if not res.success:
        raise HTTPException(status_code=503, detail=res.error or "Hindsight reflect failed.")
    return {"customer_id": cid, "reflection": res.data}


@router.patch("/{customer_id}/units/{memory_id}")
async def update_memory_unit(
    customer_id: str,
    memory_id: str,
    payload: MemoryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Privacy Control: admins/agents can manage memories; customers can correct/invalidate their own."""
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await hindsight_service.update_or_invalidate_memory(
        customer_id=cid,
        memory_id=memory_id,
        text=payload.text,
        context=payload.context,
        state=payload.state,
        reason=payload.reason or f"Updated via ResolveIQ Privacy Controls by {current_user.email}",
    )
    op = "delete" if payload.state == "invalidated" else "update"
    log_memory_activity(
        db=db,
        customer_id=cid,
        operation=op,
        result=res,
        summary=(
            f"Memory {memory_id} {'invalidated/removed' if payload.state == 'invalidated' else 'corrected'} in Hindsight."
            if res.success
            else f"Memory update failed: {res.error}"
        ),
        category="privacy_control",
        items_affected=1 if res.success else 0,
        payload_preview={"memory_id": memory_id, "state": payload.state},
    )
    if not res.success:
        raise HTTPException(status_code=503, detail=res.error or "Hindsight memory update failed.")
    return {"success": True, "memory": res.data}


@router.delete("/{customer_id}/clear")
async def clear_customer_memory_bank(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Privacy Control: admins can clear any bank; customers can clear only their own bank."""
    if current_user.role == "agent":
        raise HTTPException(
            status_code=403,
            detail="Only administrators or the owning customer can clear a memory bank.",
        )
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await hindsight_service.clear_customer_memories(cid)
    log_memory_activity(
        db=db,
        customer_id=cid,
        operation="clear_bank",
        result=res,
        summary=(
            f"Cleared all Hindsight memories for {cid}."
            if res.success
            else f"Clear bank failed: {res.error}"
        ),
        category="privacy_control",
        items_affected=1 if res.success else 0,
    )
    if not res.success:
        raise HTTPException(status_code=503, detail=res.error or "Hindsight clear bank failed.")
    return {"cleared": True, "customer_id": cid, "data": res.data}
