"""AI Customer Support Chat and Conversation History routes."""

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models.entities import Conversation, Customer, Message, User
from app.schemas.schemas import ChatRequest, ChatResponse, ConversationOut, EscalateRequest, MessageOut
from app.services.llm_service import llm_service
from app.services.memory_service import (
    build_memory_explanation,
    get_smart_customer_context,
    recall_customer_context,
    retain_interaction_memory,
)

router = APIRouter(prefix="/api/chat", tags=["AI Support Chat"])


def _detect_and_sync_preference(db: Session, customer: Customer, text: str) -> str:
    lower = text.lower()
    if "prefer email" in lower or "through email" in lower or "via email" in lower:
        customer.preferred_channel = "Email"
        db.commit()
        return "preference"
    if "prefer phone" in lower or "call me" in lower:
        customer.preferred_channel = "Phone"
        db.commit()
        return "preference"
    if "did not help" in lower or "didn't help" in lower or "not resolved" in lower:
        return "failed_resolution"
    if "order" in lower or "delay" in lower or "issue" in lower or "broken" in lower:
        return "complaint"
    return "interaction"


@router.get("/conversations", response_model=List[ConversationOut])
async def list_conversations(
    customer_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Conversation)
    if current_user.role == "customer" and current_user.customer_id:
        query = query.filter(Conversation.customer_id == current_user.customer_id)
    elif customer_id:
        query = query.filter(Conversation.customer_id == customer_id.upper())
    return query.order_by(Conversation.updated_at.desc()).limit(50).all()


@router.get("/conversations/{conversation_uid}", response_model=ConversationOut)
async def get_conversation(
    conversation_uid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(Conversation).filter(Conversation.conversation_uid == conversation_uid).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if current_user.role == "customer" and current_user.customer_id != conv.customer_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    return conv


@router.delete("/conversations/{conversation_uid}")
async def clear_conversation(
    conversation_uid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(Conversation).filter(Conversation.conversation_uid == conversation_uid).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if current_user.role == "customer" and current_user.customer_id != conv.customer_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "conversation_uid": conversation_uid}


@router.post("/conversations/{conversation_uid}/escalate")
async def escalate_conversation(
    conversation_uid: str,
    payload: EscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(Conversation).filter(Conversation.conversation_uid == conversation_uid).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    conv.escalated_to_human = True
    conv.status = "escalated"
    conv.escalation_reason = payload.reason.strip()
    sys_msg = Message(
        conversation_id=conv.id,
        sender="system",
        content=f"Conversation escalated to a human support specialist. Reason: {payload.reason.strip()}",
        hindsight_status="system",
    )
    db.add(sys_msg)
    db.commit()
    return {"escalated": True, "conversation_uid": conversation_uid, "reason": conv.escalation_reason}


@router.post("/send", response_model=ChatResponse)
async def send_chat_message(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = payload.customer_id.strip().upper()
    if current_user.role == "customer" and current_user.customer_id and current_user.customer_id != cid:
        raise HTTPException(status_code=403, detail="Customers can only chat under their own Customer ID.")

    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer '{cid}' not found.")

    conv = None
    if payload.conversation_uid:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.conversation_uid == payload.conversation_uid,
                Conversation.customer_id == cid,
            )
            .first()
        )
    if not conv:
        conv = Conversation(
            conversation_uid=f"CONV-{uuid.uuid4().hex[:8].upper()}",
            customer_id=cid,
            title=payload.message[:65] + ("..." if len(payload.message) > 65 else ""),
            status="active",
            is_demo_seeded=False,
        )
        db.add(conv)
        db.flush()

    history = [
        {"sender": m.sender, "content": m.content}
        for m in db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
        .all()
    ]

    customer_msg = Message(
        conversation_id=conv.id,
        sender="customer",
        content=payload.message.strip(),
        hindsight_status="pending",
    )
    db.add(customer_msg)
    db.commit()
    db.refresh(customer_msg)

    # 1. Recall relevant Hindsight memories (if use_memory=True)
    if payload.use_memory:
        recall_res = await recall_customer_context(
            db=db,
            customer=customer,
            query=payload.message.strip(),
            budget=payload.memory_budget,
        )
    else:
        from app.services.hindsight_service import HindsightOperationResult
        recall_res = HindsightOperationResult(status="disabled", success=False, raw_items=[])

    # 2. Generate Groq response with retrieved Hindsight context
    profile_dict = {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "plan_tier": customer.plan_tier,
        "technical_env": customer.technical_env,
        "simulated_orders": customer.simulated_orders or [],
    }
    llm_res = await llm_service.generate_support_reply(
        customer_profile=profile_dict,
        user_message=payload.message.strip(),
        conversation_history=history,
        retrieved_memories=recall_res.raw_items,
        use_memory=payload.use_memory,
    )

    if not llm_res.success:
        ai_content = (
            f"[AI Service Unavailable — {llm_res.status}] {llm_res.error or 'Groq API call failed.'} "
            "Configure GROQ_API_KEY in backend/.env or Admin Settings to enable live AI responses."
        )
    else:
        ai_content = llm_res.content

    # Check if Groq invoked human handoff tool
    escalated = conv.escalated_to_human
    for tc in llm_res.tool_calls_used:
        if tc.get("name") == "flag_human_handoff":
            escalated = True
            conv.escalated_to_human = True
            conv.status = "escalated"
            conv.escalation_reason = tc.get("result", {}).get("reason", "AI flagged for human handoff")

    # 3. Retain new interaction in Hindsight (only when memory enabled and AI responded)
    retain_status = "skipped"
    retained_ok = False
    if payload.use_memory and llm_res.success:
        category = _detect_and_sync_preference(db, customer, payload.message.strip())
        retain_res = await retain_interaction_memory(
            db=db,
            customer=customer,
            customer_message=payload.message.strip(),
            ai_reply=ai_content,
            category=category,
            tags=["support_chat", category, conv.conversation_uid],
        )
        retain_status = retain_res.status
        retained_ok = retain_res.success
    elif not payload.use_memory:
        retain_status = "disabled"

    explanation = build_memory_explanation(payload.use_memory, recall_res)

    ai_msg = Message(
        conversation_id=conv.id,
        sender="ai",
        content=ai_content,
        retrieved_memories=recall_res.raw_items,
        memory_explanation=explanation,
        hindsight_status=recall_res.status,
        retained_to_hindsight=retained_ok,
        response_time_ms=llm_res.latency_ms,
        model_used=llm_res.model or "not_configured",
        tool_calls_used=llm_res.tool_calls_used,
    )
    customer_msg.hindsight_status = recall_res.status
    customer_msg.retained_to_hindsight = retained_ok
    db.add(ai_msg)
    db.commit()
    db.refresh(ai_msg)
    db.refresh(customer_msg)

    smart_ctx = await get_smart_customer_context(db, customer)

    return ChatResponse(
        conversation_uid=conv.conversation_uid,
        customer_id=customer.customer_id,
        customer_message=MessageOut.model_validate(customer_msg),
        ai_message=MessageOut.model_validate(ai_msg),
        hindsight_recall_status=recall_res.status,
        hindsight_retain_status=retain_status,
        hindsight_error=recall_res.error,
        llm_status=llm_res.status,
        llm_error=llm_res.error,
        retrieved_memories=recall_res.raw_items,
        smart_context_summary=smart_ctx.get("hindsight_reflection"),
        escalated_to_human=escalated,
    )
