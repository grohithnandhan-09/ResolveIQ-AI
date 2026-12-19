"""Customer feedback and memory-based learning routes."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_customer_scope
from app.database import get_db
from app.models.entities import Conversation, Customer, Feedback, Message, User
from app.schemas.schemas import FeedbackCreate, FeedbackOut
from app.services.memory_service import retain_feedback_memory

router = APIRouter(prefix="/api/feedback", tags=["Feedback"])


@router.get("", response_model=List[FeedbackOut])
async def list_feedback(
    customer_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Feedback)
    if current_user.role == "customer":
        if not current_user.customer_id:
            return []
        query = query.filter(Feedback.customer_id == current_user.customer_id.upper())
    elif customer_id:
        query = query.filter(Feedback.customer_id == customer_id.upper())
    return query.order_by(Feedback.created_at.desc()).limit(100).all()


@router.post("", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, payload.customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    # Verify optional conversation/message references belong to this customer
    if payload.conversation_id is not None:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.id == payload.conversation_id,
                Conversation.customer_id == cid,
            )
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found for this customer.")
    if payload.message_id is not None:
        msg = (
            db.query(Message)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .filter(
                Message.id == payload.message_id,
                Conversation.customer_id == cid,
            )
            .first()
        )
        if not msg:
            raise HTTPException(status_code=404, detail="Message not found for this customer.")

    res = await retain_feedback_memory(
        db=db,
        customer=customer,
        feedback_type=payload.feedback_type,
        comment=payload.comment,
    )

    fb = Feedback(
        customer_id=cid,
        conversation_id=payload.conversation_id,
        message_id=payload.message_id,
        feedback_type=payload.feedback_type,
        comment=payload.comment.strip(),
        retained_in_hindsight=res.success,
        hindsight_status=res.status,
        is_demo_seeded=False,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb
