"""Ticket management helpers and AI-assisted ticket resolution."""

import uuid
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.models.entities import Customer, Ticket
from app.services.llm_service import llm_service
from app.services.memory_service import extract_failed_attempts, recall_customer_context


def generate_ticket_id(db: Session) -> str:
    count = db.query(Ticket).count() + 101
    candidate = f"TKT-{count}"
    while db.query(Ticket).filter(Ticket.ticket_id == candidate).first():
        candidate = f"TKT-{uuid.uuid4().hex[:5].upper()}"
    return candidate


async def generate_ticket_ai_assist(db: Session, ticket: Ticket) -> Dict[str, Any]:
    """Use Hindsight customer memories + Groq to recommend a resolution for a ticket."""
    customer = db.query(Customer).filter(Customer.customer_id == ticket.customer_id).first()
    if not customer:
        return {"success": False, "error": "Associated customer record not found."}

    query = f"{ticket.issue_category}: {ticket.subject}. {ticket.description}"
    recall_res = await recall_customer_context(db=db, customer=customer, query=query, budget="mid")

    profile = {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "preferred_channel": customer.preferred_channel,
        "plan_tier": customer.plan_tier,
        "technical_env": customer.technical_env,
        "simulated_orders": customer.simulated_orders or [],
    }
    failed_attempts = extract_failed_attempts(db, customer.customer_id, recall_res.raw_items)
    prompt = (
        f"Assist a human support agent with ticket {ticket.ticket_id} "
        f"(Category: {ticket.issue_category}, Priority: {ticket.priority}, Status: {ticket.status}).\n"
        f"Subject: {ticket.subject}\nDescription: {ticket.description}\n\n"
        "Provide: (1) Relevant customer history & preferences to keep in mind, "
        "(2) Concrete next resolution step (avoiding any past failed solution), and "
        "(3) A ready-to-send empathetic draft reply."
    )
    llm_res = await llm_service.generate_support_reply(
        customer_profile=profile,
        user_message=prompt,
        conversation_history=[],
        retrieved_memories=recall_res.raw_items,
        use_memory=True,
        failed_attempts=failed_attempts,
    )
    return {
        "success": llm_res.success,
        "recommendation": llm_res.content,
        "llm_status": llm_res.status,
        "llm_error": llm_res.error,
        "hindsight_status": recall_res.status,
        "hindsight_error": recall_res.error,
        "retrieved_memories": recall_res.raw_items,
    }
