"""Smart Ticket Management routes with Hindsight-powered AI assistance."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_customer_scope, require_roles
from app.database import get_db
from app.models.entities import Customer, Ticket, User
from app.schemas.schemas import TicketCreate, TicketOut, TicketUpdate
from app.services.hindsight_service import hindsight_service
from app.services.memory_service import log_memory_activity
from app.services.ticket_service import generate_ticket_ai_assist, generate_ticket_id

router = APIRouter(prefix="/api/tickets", tags=["Tickets"])


@router.get("", response_model=List[TicketOut])
async def list_tickets(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    customer_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    if current_user.role == "customer":
        if not current_user.customer_id:
            return []
        query = query.filter(Ticket.customer_id == current_user.customer_id.upper())
    elif customer_id:
        query = query.filter(Ticket.customer_id == customer_id.upper())

    if status_filter and status_filter != "All":
        query = query.filter(Ticket.status == status_filter)
    if priority and priority != "All":
        query = query.filter(Ticket.priority == priority)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Ticket.ticket_id.ilike(term))
            | (Ticket.subject.ilike(term))
            | (Ticket.description.ilike(term))
            | (Ticket.customer_name.ilike(term))
            | (Ticket.issue_category.ilike(term))
        )

    return query.order_by(Ticket.created_at.desc()).all()


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cid = require_customer_scope(current_user, payload.customer_id)
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer '{cid}' not found.")

    assigned_agent = (
        "Unassigned"
        if current_user.role == "customer"
        else (payload.assigned_agent.strip() or "Unassigned")
    )
    ticket = Ticket(
        ticket_id=generate_ticket_id(db),
        customer_id=cid,
        customer_name=customer.name,
        issue_category=payload.issue_category.strip(),
        priority=payload.priority,
        status="Open",
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        assigned_agent=assigned_agent,
        is_demo_seeded=False,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    # Retain ticket creation in Hindsight
    await hindsight_service.ensure_bank(cid, customer.name)
    res = await hindsight_service.retain(
        customer_id=cid,
        content=(
            f"Support ticket {ticket.ticket_id} opened ({ticket.priority} priority, {ticket.issue_category}): "
            f"{ticket.subject}. Details: {ticket.description}"
        ),
        context=f"Ticket {ticket.ticket_id}",
        document_id=f"ticket-{ticket.ticket_id}",
        tags=["ticket", ticket.issue_category.lower()],
    )
    log_memory_activity(
        db=db,
        customer_id=cid,
        operation="retain",
        result=res,
        summary=(
            f"Retained ticket {ticket.ticket_id} in Hindsight."
            if res.success
            else f"Ticket memory retain skipped: {res.error or res.status}"
        ),
        category="ticket",
        items_affected=1 if res.success else 0,
    )
    return ticket


@router.patch("/{ticket_id}", response_model=TicketOut)
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    ticket = db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ticket, field, value)
    db.commit()
    db.refresh(ticket)

    if payload.status == "Resolved" or payload.resolution_notes:
        res = await hindsight_service.retain(
            customer_id=ticket.customer_id,
            content=(
                f"Ticket {ticket.ticket_id} ({ticket.subject}) updated to status '{ticket.status}'. "
                f"Resolution notes: {ticket.resolution_notes or 'None provided.'}"
            ),
            context=f"Ticket update {ticket.ticket_id}",
            document_id=f"ticket-update-{ticket.ticket_id}",
            tags=["ticket_resolution", ticket.status.lower()],
        )
        log_memory_activity(
            db=db,
            customer_id=ticket.customer_id,
            operation="retain",
            result=res,
            summary=(
                f"Retained ticket {ticket.ticket_id} resolution update."
                if res.success
                else f"Ticket update retain skipped: {res.error or res.status}"
            ),
            category="resolution",
            items_affected=1 if res.success else 0,
        )

    return ticket


@router.post("/{ticket_id}/ai-assist")
async def ai_assist_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    ticket = db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return await generate_ticket_ai_assist(db, ticket)
