"""AI Customer Support Chat, Public Guest Chat, Human Escalation, and Conversation History routes."""

import logging
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.limiter import limiter
from app.core.security import get_current_user, require_customer_scope, require_roles
from app.database import get_db
from app.models.entities import Conversation, Customer, Message, SystemSetting, Ticket, User
from app.schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationOut,
    EscalateRequest,
    MessageOut,
    PublicChatRequest,
    PublicChatResponse,
)
from app.services.hindsight_service import HindsightOperationResult, hindsight_service
from app.services.llm_service import llm_service
from app.services.memory_service import (
    build_memory_explanation,
    extract_customer_signals,
    extract_failed_attempts,
    get_smart_customer_context,
    log_memory_activity,
    recall_customer_context,
    retain_interaction_memory,
)
from app.services.ticket_service import generate_ticket_id

logger = logging.getLogger("resolveiq.chat")
router = APIRouter(prefix="/api/chat", tags=["AI Support Chat"])


class AgentReplyRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


def _sync_customer_signals(db: Session, customer: Customer, text: str):
    signals = extract_customer_signals(text, current_channel=customer.preferred_channel or "")
    if signals.new_preferred_channel:
        customer.preferred_channel = signals.new_preferred_channel
        db.commit()
    return signals


def _create_or_update_escalation_ticket(
    db: Session,
    customer: Customer,
    conv: Conversation,
    reason: str,
) -> Ticket:
    """Ensure every human escalation creates or updates a real support ticket."""
    marker = f"[{conv.conversation_uid}]"
    existing = (
        db.query(Ticket)
        .filter(
            Ticket.customer_id == customer.customer_id,
            Ticket.status != "Resolved",
            Ticket.subject.contains(marker),
        )
        .first()
    )
    if existing:
        existing.priority = "Urgent"
        existing.description = f"{existing.description}\n\nEscalation update: {reason}".strip()
        db.commit()
        db.refresh(existing)
        return existing

    ticket = Ticket(
        ticket_id=generate_ticket_id(db),
        customer_id=customer.customer_id,
        customer_name=customer.name,
        issue_category="Escalated Support",
        priority="High",
        status="Open",
        subject=f"Human escalation needed {marker}",
        description=(
            f"Conversation {conv.conversation_uid} was escalated for human specialist review.\n"
            f"Reason: {reason}\n"
            f"Preferred contact channel: {customer.preferred_channel or 'Not specified'}"
        ),
        assigned_agent="Unassigned",
        is_demo_seeded=False,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/public", response_model=PublicChatResponse)
@limiter.limit("20/minute")
async def public_guest_chat(request: Request, payload: PublicChatRequest):
    """Anonymous customer-facing support chat. Strictly stateless — no private data or memory exposure."""
    history = [{"sender": m.sender, "content": m.content} for m in payload.history]
    llm_res = await llm_service.generate_public_support_reply(
        user_message=payload.message.strip(),
        conversation_history=history,
    )
    if not llm_res.success:
        reply = (
            "I'm having trouble connecting to the AI support engine right now. "
            "Please try again in a moment, or sign in to create a support ticket."
        )
    else:
        reply = llm_res.content

    return PublicChatResponse(
        reply=reply,
        llm_status=llm_res.status,
        llm_error=None,  # Never expose raw provider errors to anonymous visitors
        model_used=llm_res.model or "not_configured",
        response_time_ms=llm_res.latency_ms,
        memory_mode="guest_stateless",
    )


@router.get("/conversations", response_model=List[ConversationOut])
async def list_conversations(
    customer_id: Optional[str] = Query(None),
    escalated_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Conversation)
    if current_user.role == "customer":
        if not current_user.customer_id:
            return []
        query = query.filter(Conversation.customer_id == current_user.customer_id.upper())
    elif customer_id:
        query = query.filter(Conversation.customer_id == customer_id.strip().upper())

    if escalated_only:
        query = query.filter(Conversation.escalated_to_human == True)  # noqa: E712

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
    require_customer_scope(current_user, conv.customer_id)
    return conv


@router.delete("/conversations/{conversation_uid}")
async def clear_conversation(
    conversation_uid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a conversation thread. Only the owning customer or an admin may delete conversations."""
    if current_user.role == "agent":
        raise HTTPException(
            status_code=403,
            detail="Support agents cannot delete customer conversations. Contact an administrator.",
        )
    conv = db.query(Conversation).filter(Conversation.conversation_uid == conversation_uid).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    require_customer_scope(current_user, conv.customer_id)

    target_customer_id = conv.customer_id
    db.delete(conv)
    db.commit()

    logger.info(
        "Conversation %s (customer=%s) deleted by user_id=%s role=%s",
        conversation_uid,
        target_customer_id,
        current_user.id,
        current_user.role,
    )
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
    require_customer_scope(current_user, conv.customer_id)

    customer = db.query(Customer).filter(Customer.customer_id == conv.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    reason = payload.reason.strip()
    conv.escalated_to_human = True
    conv.status = "escalated"
    conv.escalation_reason = reason

    ticket = _create_or_update_escalation_ticket(db, customer, conv, reason)

    sys_msg = Message(
        conversation_id=conv.id,
        sender="system",
        content=(
            f"Escalated and queued for a human support specialist (Ticket {ticket.ticket_id}). "
            f"No human agent has replied yet. Reason: {reason}"
        ),
        hindsight_status="system",
    )
    db.add(sys_msg)
    db.commit()

    # Best-effort retain escalation in Hindsight
    res = await hindsight_service.retain(
        customer_id=customer.customer_id,
        content=f"Conversation {conv.conversation_uid} escalated to human support (Ticket {ticket.ticket_id}). Reason: {reason}",
        context=f"Escalation {ticket.ticket_id}",
        document_id=f"escalation-{conv.conversation_uid}-{ticket.ticket_id}",
        tags=["escalation", "human_handoff", ticket.ticket_id],
    )
    log_memory_activity(
        db=db,
        customer_id=customer.customer_id,
        operation="retain",
        result=res,
        summary=(
            f"Retained escalation for ticket {ticket.ticket_id} in Hindsight."
            if res.success
            else f"Escalation retain skipped: {res.error or res.status}"
        ),
        category="escalation",
        items_affected=1 if res.success else 0,
    )

    return {
        "escalated": True,
        "conversation_uid": conversation_uid,
        "ticket_id": ticket.ticket_id,
        "reason": conv.escalation_reason,
    }


@router.post("/conversations/{conversation_uid}/agent-reply", response_model=MessageOut)
async def agent_reply_to_conversation(
    conversation_uid: str,
    payload: AgentReplyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    """Allow an authorized support agent or admin to reply directly in a customer conversation."""
    conv = db.query(Conversation).filter(Conversation.conversation_uid == conversation_uid).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    customer = db.query(Customer).filter(Customer.customer_id == conv.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    agent_msg = Message(
        conversation_id=conv.id,
        sender="agent",
        content=payload.message.strip(),
        hindsight_status="human_agent",
        model_used=f"agent:{current_user.full_name}",
    )
    conv.status = "active"
    db.add(agent_msg)
    db.commit()
    db.refresh(agent_msg)

    res = await retain_interaction_memory(
        db=db,
        customer=customer,
        customer_message="(Human specialist follow-up)",
        ai_reply=f"Agent {current_user.full_name}: {agent_msg.content}",
        category="human_agent_reply",
        tags=["human_agent", conv.conversation_uid],
    )
    agent_msg.retained_to_hindsight = res.success
    db.commit()
    db.refresh(agent_msg)
    return MessageOut.model_validate(agent_msg)


@router.post("/send", response_model=ChatResponse)
async def send_chat_message(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "customer":
        target_cid = current_user.customer_id or ""
        if payload.customer_id and payload.customer_id.strip().upper() != target_cid.upper():
            raise HTTPException(
                status_code=403,
                detail="Customers can only chat under their own Customer ID.",
            )
        cid = require_customer_scope(current_user, target_cid)
    else:
        cid = (payload.customer_id or "").strip().upper()
        if not cid:
            raise HTTPException(status_code=400, detail="customer_id is required for staff accounts.")

    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer '{cid}' not found.")

    # Load runtime settings from DB
    settings_rows = {s.key: s.value for s in db.query(SystemSetting).all()}
    effective_budget = payload.memory_budget or settings_rows.get("memory_budget", "mid")
    if effective_budget not in ("low", "mid", "high"):
        effective_budget = "mid"
    auto_retain = settings_rows.get("auto_retain_enabled", "true") == "true"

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
            # Verify the conversation doesn't belong to another customer
            other = (
                db.query(Conversation)
                .filter(Conversation.conversation_uid == payload.conversation_uid)
                .first()
            )
            if other:
                raise HTTPException(status_code=403, detail="Access denied to that conversation.")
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
        .filter(Message.conversation_id == conv.id, Message.sender.in_(["customer", "ai", "agent"]))
        .order_by(Message.created_at.asc())
        .all()
    ]

    clean_user_msg = payload.message.strip()
    customer_msg = Message(
        conversation_id=conv.id,
        sender="customer",
        content=clean_user_msg,
        hindsight_status="pending",
    )
    db.add(customer_msg)
    db.commit()
    db.refresh(customer_msg)

    # Detect preferences/orders/failed troubleshooting immediately so current turn also honors them
    signals = _sync_customer_signals(db, customer, clean_user_msg)
    category = signals.category

    # 1. Recall relevant Hindsight memories (if use_memory=True)
    if payload.use_memory:
        recall_res = await recall_customer_context(
            db=db,
            customer=customer,
            query=clean_user_msg,
            budget=effective_budget,
        )
    else:
        recall_res = HindsightOperationResult(status="disabled", success=False, raw_items=[])

    failed_attempts = (
        extract_failed_attempts(db, customer.customer_id, recall_res.raw_items)
        if payload.use_memory
        else []
    )

    # 2. Generate Groq response with retrieved Hindsight context
    profile_dict = {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "preferred_channel": customer.preferred_channel,
        "plan_tier": customer.plan_tier,
        "technical_env": customer.technical_env,
        "simulated_orders": customer.simulated_orders or [],
    }
    llm_res = await llm_service.generate_support_reply(
        customer_profile=profile_dict,
        user_message=clean_user_msg,
        conversation_history=history,
        retrieved_memories=recall_res.raw_items,
        use_memory=payload.use_memory,
        failed_attempts=failed_attempts,
    )

    if not llm_res.success:
        if current_user.role == "customer":
            ai_content = (
                "I'm sorry, our AI support service is temporarily unavailable. "
                "Your message has been saved—please try again shortly or click Handoff to queue a ticket for our support team."
            )
        else:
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
            reason = str(tc.get("result", {}).get("reason", "AI flagged for human handoff"))
            conv.escalated_to_human = True
            conv.status = "escalated"
            conv.escalation_reason = reason
            ticket = _create_or_update_escalation_ticket(db, customer, conv, reason)
            db.add(
                Message(
                    conversation_id=conv.id,
                    sender="system",
                    content=(
                        f"Escalated and queued for a human support specialist (Ticket {ticket.ticket_id}). "
                        f"No human agent has replied yet. Reason: {reason}"
                    ),
                    hindsight_status="system",
                )
            )

    # 3. Retain new interaction in Hindsight (when memory enabled, auto_retain enabled, and AI responded)
    retain_status = "skipped"
    retained_ok = False
    if payload.use_memory and auto_retain and llm_res.success:
        tags = ["support_chat", category, conv.conversation_uid]
        if signals.preference_changed:
            tags.append("preference_change")
        for oid in signals.order_ids:
            tags.append(oid.lower())
        retain_note = clean_user_msg
        if signals.preference_changed and signals.previous_preferred_channel:
            retain_note = (
                f"{clean_user_msg} (Updated preferred communication channel from "
                f"{signals.previous_preferred_channel} to {signals.new_preferred_channel}.)"
            )
        retain_res = await retain_interaction_memory(
            db=db,
            customer=customer,
            customer_message=retain_note,
            ai_reply=ai_content,
            category=category,
            tags=tags,
        )
        retain_status = retain_res.status
        retained_ok = retain_res.success
    elif not payload.use_memory:
        retain_status = "disabled"

    explanation = build_memory_explanation(
        use_memory=payload.use_memory,
        recall_result=recall_res,
        preferred_channel=customer.preferred_channel if payload.use_memory else "",
        failed_attempts=failed_attempts if payload.use_memory else None,
    )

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

    smart_ctx = await get_smart_customer_context(db, customer, include_reflection=False)

    safe_hindsight_error = (
        None
        if current_user.role == "customer" and recall_res.error
        else recall_res.error
    )
    safe_llm_error = (
        "AI service is temporarily unavailable."
        if current_user.role == "customer" and llm_res.error
        else llm_res.error
    )

    return ChatResponse(
        conversation_uid=conv.conversation_uid,
        customer_id=customer.customer_id,
        customer_message=MessageOut.model_validate(customer_msg),
        ai_message=MessageOut.model_validate(ai_msg),
        hindsight_recall_status=recall_res.status,
        hindsight_retain_status=retain_status,
        hindsight_error=safe_hindsight_error,
        llm_status=llm_res.status,
        llm_error=safe_llm_error,
        retrieved_memories=recall_res.raw_items,
        smart_context_summary=smart_ctx.get("hindsight_reflection"),
        escalated_to_human=escalated,
    )
