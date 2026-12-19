"""Memory orchestration service bridging Hindsight operations with database audit logs."""

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entities import Customer, Feedback, MemoryActivityLog, Ticket
from app.services.hindsight_service import HindsightOperationResult, hindsight_service


def log_memory_activity(
    db: Session,
    customer_id: str,
    operation: str,
    result: HindsightOperationResult,
    summary: str,
    category: str = "interaction",
    items_affected: int = 0,
    payload_preview: Optional[Dict[str, Any]] = None,
) -> MemoryActivityLog:
    """Persist an honest audit record of a Hindsight memory API operation."""
    status_label = "success" if result.success else (
        "not_configured" if result.status == "not_configured" else "failed"
    )
    entry = MemoryActivityLog(
        customer_id=customer_id,
        bank_id=hindsight_service.bank_id_for_customer(customer_id),
        operation=operation,
        status=status_label,
        summary=summary,
        category=category,
        items_affected=items_affected,
        payload_preview=payload_preview or {},
        error_detail=result.error or "",
        is_demo_seeded=False,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


async def recall_customer_context(
    db: Session,
    customer: Customer,
    query: str,
    budget: str = "mid",
) -> HindsightOperationResult:
    """Retrieve relevant Hindsight memories for a customer and log the activity."""
    res = await hindsight_service.recall(
        customer_id=customer.customer_id,
        query=query,
        budget=budget,
    )
    log_memory_activity(
        db=db,
        customer_id=customer.customer_id,
        operation="recall",
        result=res,
        summary=(
            f"Recalled {len(res.raw_items)} relevant memories for query."
            if res.success
            else f"Recall unavailable: {res.error or res.status}"
        ),
        category="retrieval",
        items_affected=len(res.raw_items),
        payload_preview={
            "query": query[:160],
            "budget": budget,
            "returned_count": len(res.raw_items),
        },
    )
    return res


async def retain_interaction_memory(
    db: Session,
    customer: Customer,
    customer_message: str,
    ai_reply: str,
    category: str = "interaction",
    tags: Optional[List[str]] = None,
    document_id: Optional[str] = None,
) -> HindsightOperationResult:
    """Store a customer interaction in Hindsight so future conversations remember it."""
    # Ensure bank exists on first write (idempotent on Hindsight)
    await hindsight_service.ensure_bank(customer.customer_id, customer.name)

    content = (
        f"Customer {customer.name} ({customer.customer_id}) said: {customer_message}\n"
        f"Support agent responded: {ai_reply}"
    )
    doc_id = document_id or f"msg-{uuid.uuid4().hex[:12]}"
    res = await hindsight_service.retain(
        customer_id=customer.customer_id,
        content=content,
        context=f"Customer support conversation for {customer.name} ({customer.customer_id})",
        document_id=doc_id,
        metadata={"customer_id": customer.customer_id, "category": category},
        tags=tags or ["support_chat", category],
    )
    log_memory_activity(
        db=db,
        customer_id=customer.customer_id,
        operation="retain",
        result=res,
        summary=(
            f"Retained interaction memory ({category}) into Hindsight bank."
            if res.success
            else f"Retain failed/skipped: {res.error or res.status}"
        ),
        category=category,
        items_affected=1 if res.success else 0,
        payload_preview={"document_id": doc_id, "excerpt": customer_message[:180]},
    )
    return res


async def retain_feedback_memory(
    db: Session,
    customer: Customer,
    feedback_type: str,
    comment: str = "",
) -> HindsightOperationResult:
    """Record whether a suggested solution worked or failed in Hindsight."""
    await hindsight_service.ensure_bank(customer.customer_id, customer.name)
    outcome_map = {
        "helpful": "Customer rated the support response as HELPFUL.",
        "not_helpful": "Customer rated the support response as NOT HELPFUL. Previous approach did not satisfy the customer.",
        "issue_resolved": "Customer confirmed the ISSUE WAS RESOLVED by the suggested solution.",
        "issue_not_resolved": "Customer reported the ISSUE WAS NOT RESOLVED and the previous solution failed to help.",
    }
    statement = outcome_map.get(feedback_type, f"Customer submitted feedback: {feedback_type}.")
    if comment.strip():
        statement += f" Customer note: {comment.strip()}"

    doc_id = f"fb-{uuid.uuid4().hex[:12]}"
    res = await hindsight_service.retain(
        customer_id=customer.customer_id,
        content=statement,
        context=f"Resolution feedback for {customer.name} ({customer.customer_id})",
        document_id=doc_id,
        metadata={"customer_id": customer.customer_id, "feedback_type": feedback_type},
        tags=["feedback", feedback_type],
    )
    log_memory_activity(
        db=db,
        customer_id=customer.customer_id,
        operation="retain",
        result=res,
        summary=(
            f"Retained feedback outcome ({feedback_type}) in Hindsight."
            if res.success
            else f"Feedback memory retain skipped: {res.error or res.status}"
        ),
        category="feedback",
        items_affected=1 if res.success else 0,
        payload_preview={"feedback_type": feedback_type, "statement": statement[:180]},
    )
    return res


async def get_smart_customer_context(
    db: Session,
    customer: Customer,
    include_reflection: bool = True,
) -> Dict[str, Any]:
    """Build Smart Customer Context: DB signals (unresolved/repeated issues) + Hindsight reflect."""
    tickets = (
        db.query(Ticket)
        .filter(Ticket.customer_id == customer.customer_id)
        .order_by(Ticket.created_at.desc())
        .all()
    )
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.customer_id == customer.customer_id)
        .order_by(Feedback.created_at.desc())
        .all()
    )

    unresolved_tickets = [t for t in tickets if t.status != "Resolved"]
    category_counts: Dict[str, int] = {}
    for t in tickets:
        category_counts[t.issue_category] = category_counts.get(t.issue_category, 0) + 1
    repeated_categories = [cat for cat, count in category_counts.items() if count >= 2]
    failed_feedbacks = [
        f for f in feedbacks if f.feedback_type in ("not_helpful", "issue_not_resolved")
    ]
    successful_feedbacks = [
        f for f in feedbacks if f.feedback_type in ("helpful", "issue_resolved")
    ]

    reflect_status = "skipped"
    reflect_text = None
    reflect_error = None
    if include_reflection:
        reflect_result = await hindsight_service.reflect(
            customer_id=customer.customer_id,
            query=(
                f"Summarize {customer.name}'s active issues, communication preferences, "
                "technical environment, and which past solutions worked or failed."
            ),
            budget="low",
        )
        reflect_status = reflect_result.status
        reflect_error = reflect_result.error
        if reflect_result.success and isinstance(reflect_result.data, dict):
            reflect_text = reflect_result.data.get("text")
        if reflect_result.status != "not_configured":
            log_memory_activity(
                db=db,
                customer_id=customer.customer_id,
                operation="reflect",
                result=reflect_result,
                summary=(
                    "Synthesized customer context via Hindsight reflect."
                    if reflect_result.success
                    else f"Reflect failed: {reflect_result.error}"
                ),
                category="reflection",
                items_affected=1 if reflect_result.success else 0,
            )

    return {
        "customer_id": customer.customer_id,
        "unresolved_count": len(unresolved_tickets),
        "unresolved_tickets": [
            {"ticket_id": t.ticket_id, "subject": t.subject, "status": t.status, "priority": t.priority}
            for t in unresolved_tickets
        ],
        "repeated_complaint_detected": len(repeated_categories) > 0,
        "repeated_categories": repeated_categories,
        "failed_resolution_count": len(failed_feedbacks),
        "successful_resolution_count": len(successful_feedbacks),
        "hindsight_reflection_status": reflect_status,
        "hindsight_reflection": reflect_text,
        "hindsight_error": reflect_error,
    }


_FAILED_KEYWORDS = (
    "did not help",
    "didn't help",
    "didn't work",
    "did not work",
    "not resolved",
    "still not working",
    "still broken",
    "still failing",
    "already tried",
    "unhelpful",
    "failed to help",
    "not helpful",
    "issue was not resolved",
)


def extract_failed_attempts(
    db: Session,
    customer_id: str,
    retrieved_memories: List[Dict[str, Any]],
) -> List[str]:
    """Identify previously failed troubleshooting attempts from Hindsight memories and DB feedback."""
    attempts: List[str] = []
    seen = set()

    for mem in retrieved_memories:
        text = str(mem.get("text") or "").strip()
        if not text:
            continue
        low = text.lower()
        tags = [str(t).lower() for t in (mem.get("tags") or [])]
        if (
            any(kw in low for kw in _FAILED_KEYWORDS)
            or "failed_resolution" in tags
            or "issue_not_resolved" in tags
            or "not_helpful" in tags
        ):
            short = text[:200]
            if short.lower() not in seen:
                seen.add(short.lower())
                attempts.append(short)

    feedbacks = (
        db.query(Feedback)
        .filter(
            Feedback.customer_id == customer_id,
            Feedback.feedback_type.in_(["not_helpful", "issue_not_resolved"]),
        )
        .order_by(Feedback.created_at.desc())
        .limit(4)
        .all()
    )
    for fb in feedbacks:
        note = (fb.comment or fb.feedback_type.replace("_", " ")).strip()
        if note and note.lower() not in seen:
            seen.add(note.lower())
            attempts.append(note[:200])

    return attempts[:6]


def build_memory_explanation(
    use_memory: bool,
    recall_result: HindsightOperationResult,
    preferred_channel: str = "",
    failed_attempts: Optional[List[str]] = None,
) -> str:
    """Create a transparent explanation of which Hindsight memories shaped the AI response."""
    if not use_memory:
        return "Memory disabled: no Hindsight context was retrieved or injected for this turn."
    if recall_result.status == "not_configured":
        return "Hindsight API key is not configured. No external memories could be retrieved."
    if not recall_result.success:
        return f"Hindsight recall failed ({recall_result.error}); response generated safely without external memory."

    parts: List[str] = []
    if not recall_result.raw_items:
        parts.append("Hindsight recall succeeded with 0 prior memories in this customer's bank.")
    else:
        snippets = [f"[{m.get('type') or 'fact'}] {m.get('text', '')[:110]}" for m in recall_result.raw_items[:4]]
        parts.append(
            f"Retrieved {len(recall_result.raw_items)} Hindsight memories and injected them into Groq context: "
            + " | ".join(snippets)
        )

    if preferred_channel:
        parts.append(f"Preference applied: {preferred_channel}.")
    if failed_attempts:
        parts.append(
            f"Avoided repeating {len(failed_attempts)} previously unsuccessful troubleshooting attempt(s)."
        )
    return " ".join(parts)
