"""Customer profile, history, smart context, and timeline routes."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_customer_scope, require_roles
from app.database import get_db
from app.models.entities import Conversation, Customer, Feedback, MemoryActivityLog, Ticket, User
from app.schemas.schemas import CustomerCreate, CustomerOut, CustomerUpdate, FeedbackOut, TicketOut
from app.services.hindsight_service import hindsight_service
from app.services.memory_service import get_smart_customer_context

router = APIRouter(prefix="/api/customers", tags=["Customers"])


@router.get("", response_model=List[CustomerOut])
async def list_customers(
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Customer)
    if current_user.role == "customer":
        if not current_user.customer_id:
            return []
        query = query.filter(Customer.customer_id == current_user.customer_id.upper())
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Customer.name.ilike(term))
            | (Customer.customer_id.ilike(term))
            | (Customer.email.ilike(term))
            | (Customer.company.ilike(term))
        )
    return query.order_by(Customer.created_at.desc()).all()


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    cid = (payload.customer_id or "").strip().upper()
    if not cid:
        count = db.query(Customer).count() + 1001
        cid = f"CUST{count}"
        while db.query(Customer).filter(Customer.customer_id == cid).first():
            count += 1
            cid = f"CUST{count}"
    elif db.query(Customer).filter(Customer.customer_id == cid).first():
        raise HTTPException(status_code=400, detail=f"Customer ID {cid} already exists.")

    customer = Customer(
        customer_id=cid,
        name=payload.name.strip(),
        email=payload.email.lower(),
        phone=payload.phone.strip(),
        company=payload.company.strip(),
        plan_tier=payload.plan_tier,
        preferred_channel=payload.preferred_channel.strip(),
        technical_env=payload.technical_env.strip(),
        simulated_orders=[o.model_dump() for o in payload.simulated_orders],
        hindsight_bank_id=hindsight_service.bank_id_for_customer(cid),
        is_demo_seeded=False,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)

    # Best-effort provision of Hindsight memory bank (honest non-blocking)
    await hindsight_service.ensure_bank(customer.customer_id, customer.name)
    return customer


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return customer


@router.patch("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    update_data = payload.model_dump(exclude_unset=True)
    # Customers can update their contact preference and technical environment only
    if current_user.role == "customer":
        allowed_customer_fields = {"preferred_channel", "technical_env", "phone"}
        update_data = {k: v for k, v in update_data.items() if k in allowed_customer_fields}

    for field, value in update_data.items():
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}/profile")
async def get_customer_full_profile(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    tickets = (
        db.query(Ticket)
        .filter(Ticket.customer_id == customer.customer_id)
        .order_by(Ticket.created_at.desc())
        .all()
    )
    conversations = (
        db.query(Conversation)
        .filter(Conversation.customer_id == customer.customer_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.customer_id == customer.customer_id)
        .order_by(Feedback.created_at.desc())
        .all()
    )
    smart_context = await get_smart_customer_context(db, customer)
    memories_res = await hindsight_service.list_memories(customer.customer_id, limit=50)

    issue_freq = {}
    for t in tickets:
        issue_freq[t.issue_category] = issue_freq.get(t.issue_category, 0) + 1

    return {
        "customer": CustomerOut.model_validate(customer),
        "smart_context": smart_context,
        "tickets": [TicketOut.model_validate(t) for t in tickets],
        "conversations": [
            {
                "id": c.id,
                "conversation_uid": c.conversation_uid,
                "title": c.title,
                "status": c.status,
                "escalated_to_human": c.escalated_to_human,
                "is_demo_seeded": c.is_demo_seeded,
                "message_count": len(c.messages),
                "updated_at": c.updated_at,
            }
            for c in conversations
        ],
        "feedbacks": [FeedbackOut.model_validate(f) for f in feedbacks],
        "frequent_issues": [
            {"category": k, "count": v}
            for k, v in sorted(issue_freq.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "hindsight_memories": {
            "status": memories_res.status,
            "error": memories_res.error,
            "items": memories_res.raw_items,
            "bank_id": customer.hindsight_bank_id,
        },
    }


@router.get("/{customer_id}/timeline")
async def get_customer_timeline(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    conversations = (
        db.query(Conversation)
        .filter(Conversation.customer_id == customer.customer_id)
        .order_by(Conversation.created_at.asc())
        .all()
    )
    logs = (
        db.query(MemoryActivityLog)
        .filter(MemoryActivityLog.customer_id == customer.customer_id)
        .order_by(MemoryActivityLog.created_at.asc())
        .all()
    )
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.customer_id == customer.customer_id)
        .order_by(Feedback.created_at.asc())
        .all()
    )
    hindsight_list = await hindsight_service.list_memories(customer.customer_id, limit=50)

    events = []
    for conv in conversations:
        for msg in conv.messages:
            events.append(
                {
                    "id": f"msg-{msg.id}",
                    "kind": "interaction",
                    "sender": msg.sender,
                    "title": (
                        f"Customer message in {conv.conversation_uid}"
                        if msg.sender == "customer"
                        else f"ResolveIQ AI response ({msg.model_used or 'AI'})"
                    ),
                    "content": msg.content,
                    "retrieved_memories": msg.retrieved_memories,
                    "memory_explanation": msg.memory_explanation,
                    "hindsight_status": msg.hindsight_status,
                    "retained_to_hindsight": msg.retained_to_hindsight,
                    "is_demo_seeded": conv.is_demo_seeded,
                    "timestamp": msg.created_at.isoformat(),
                }
            )

    for fb in feedbacks:
        events.append(
            {
                "id": f"fb-{fb.id}",
                "kind": "feedback",
                "sender": "customer",
                "title": f"Customer feedback: {fb.feedback_type.replace('_', ' ').title()}",
                "content": fb.comment or f"Marked as {fb.feedback_type}",
                "retrieved_memories": [],
                "memory_explanation": f"Hindsight retain status: {fb.hindsight_status}",
                "hindsight_status": fb.hindsight_status,
                "retained_to_hindsight": fb.retained_in_hindsight,
                "is_demo_seeded": fb.is_demo_seeded,
                "timestamp": fb.created_at.isoformat(),
            }
        )

    for log in logs:
        events.append(
            {
                "id": f"mem-{log.id}",
                "kind": "memory_op",
                "sender": "hindsight",
                "title": f"Hindsight {log.operation.upper()} ({log.status})",
                "content": log.summary,
                "retrieved_memories": [],
                "memory_explanation": log.error_detail or "",
                "hindsight_status": log.status,
                "retained_to_hindsight": log.operation == "retain" and log.status == "success",
                "is_demo_seeded": log.is_demo_seeded,
                "timestamp": log.created_at.isoformat(),
            }
        )

    events.sort(key=lambda e: e["timestamp"])

    return {
        "customer": CustomerOut.model_validate(customer),
        "events": events,
        "live_hindsight_memories": {
            "status": hindsight_list.status,
            "error": hindsight_list.error,
            "items": hindsight_list.raw_items,
        },
    }
