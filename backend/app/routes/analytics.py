"""Dashboard analytics and Memory Intelligence insights computed via SQL aggregation."""

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database import get_db
from app.models.entities import (
    Conversation,
    Customer,
    Feedback,
    MemoryActivityLog,
    Message,
    Ticket,
    User,
)
from app.services.hindsight_service import hindsight_service

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Memory Intelligence"])


def _to_utc_date(dt: datetime):
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(timezone.utc).date()


@router.get("/dashboard")
async def get_dashboard_analytics(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    bucket_days = min(days, 14)
    trend_cutoff = now - timedelta(days=bucket_days)

    # SQL-level KPI aggregations (avoid loading full tables into Python memory)
    total_customers = db.query(func.count(Customer.id)).scalar() or 0
    live_customers = (
        db.query(func.count(Customer.id))
        .filter(Customer.is_demo_seeded == False)  # noqa: E712
        .scalar()
        or 0
    )

    total_tickets = db.query(func.count(Ticket.id)).scalar() or 0
    live_tickets = (
        db.query(func.count(Ticket.id))
        .filter(Ticket.is_demo_seeded == False)  # noqa: E712
        .scalar()
        or 0
    )
    resolved_tickets = (
        db.query(func.count(Ticket.id)).filter(Ticket.status == "Resolved").scalar() or 0
    )
    open_tickets = total_tickets - resolved_tickets

    total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
    escalated_conversations = (
        db.query(func.count(Conversation.id))
        .filter(Conversation.escalated_to_human == True)  # noqa: E712
        .scalar()
        or 0
    )

    avg_latency_raw = (
        db.query(func.avg(Message.response_time_ms))
        .filter(
            Message.sender == "ai",
            Message.response_time_ms > 0,
            Message.created_at >= cutoff,
        )
        .scalar()
    )
    avg_response_ms = round(float(avg_latency_raw)) if avg_latency_raw else 0

    feedback_total = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.created_at >= cutoff)
        .scalar()
        or 0
    )
    positive_fb = (
        db.query(func.count(Feedback.id))
        .filter(
            Feedback.created_at >= cutoff,
            Feedback.feedback_type.in_(["helpful", "issue_resolved"]),
        )
        .scalar()
        or 0
    )
    csat_pct = round((positive_fb / feedback_total) * 100, 1) if feedback_total else 0.0

    ai_memory_operations = (
        db.query(func.count(MemoryActivityLog.id))
        .filter(MemoryActivityLog.created_at >= cutoff)
        .scalar()
        or 0
    )
    live_memory_ops = (
        db.query(func.count(MemoryActivityLog.id))
        .filter(
            MemoryActivityLog.created_at >= cutoff,
            MemoryActivityLog.is_demo_seeded == False,  # noqa: E712
            MemoryActivityLog.status == "success",
        )
        .scalar()
        or 0
    )

    # SQL GROUP BY issue category and ticket status
    frequent_rows = (
        db.query(Ticket.issue_category, func.count(Ticket.id))
        .filter(Ticket.created_at >= cutoff)
        .group_by(Ticket.issue_category)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
        .all()
    )
    frequent_issues = [{"category": cat, "count": count} for cat, count in frequent_rows]

    status_rows = (
        db.query(Ticket.status, func.count(Ticket.id))
        .group_by(Ticket.status)
        .all()
    )
    status_map = dict(status_rows)
    ticket_status_breakdown = [
        {"status": s, "count": status_map.get(s, 0)}
        for s in ["Open", "In Progress", "Waiting for Customer", "Resolved"]
    ]

    # Bounded timestamp-only queries for daily trend buckets (last <=14 days)
    ticket_created_rows = (
        db.query(Ticket.created_at)
        .filter(Ticket.created_at >= trend_cutoff)
        .all()
    )
    ticket_resolved_rows = (
        db.query(Ticket.updated_at)
        .filter(Ticket.status == "Resolved", Ticket.updated_at >= trend_cutoff)
        .all()
    )
    mem_created_rows = (
        db.query(MemoryActivityLog.created_at)
        .filter(MemoryActivityLog.created_at >= trend_cutoff)
        .all()
    )

    t_by_day: dict = {}
    for (dt,) in ticket_created_rows:
        d = _to_utc_date(dt)
        t_by_day[d] = t_by_day.get(d, 0) + 1
    r_by_day: dict = {}
    for (dt,) in ticket_resolved_rows:
        d = _to_utc_date(dt)
        r_by_day[d] = r_by_day.get(d, 0) + 1
    m_by_day: dict = {}
    for (dt,) in mem_created_rows:
        d = _to_utc_date(dt)
        m_by_day[d] = m_by_day.get(d, 0) + 1

    trend = []
    for offset in range(bucket_days - 1, -1, -1):
        day = (now - timedelta(days=offset)).date()
        trend.append(
            {
                "date": day.strftime("%b %d"),
                "tickets": t_by_day.get(day, 0),
                "resolved": r_by_day.get(day, 0),
                "memory_ops": m_by_day.get(day, 0),
            }
        )

    # Recent interactions (limit 8)
    conversations = (
        db.query(Conversation)
        .order_by(Conversation.updated_at.desc())
        .limit(8)
        .all()
    )
    recent_interactions = []
    for conv in conversations:
        last_msg = (
            db.query(Message.content)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .first()
        )
        recent_interactions.append(
            {
                "conversation_uid": conv.conversation_uid,
                "customer_id": conv.customer_id,
                "title": conv.title,
                "status": conv.status,
                "escalated": conv.escalated_to_human,
                "is_demo_seeded": conv.is_demo_seeded,
                "last_message": (last_msg[0][:120] if last_msg and last_msg[0] else ""),
                "updated_at": conv.updated_at.isoformat(),
            }
        )

    return {
        "window_days": days,
        "kpis": {
            "total_customers": total_customers,
            "live_customers": live_customers,
            "demo_seeded_customers": total_customers - live_customers,
            "total_conversations": total_conversations,
            "escalated_conversations": escalated_conversations,
            "total_tickets": total_tickets,
            "live_tickets": live_tickets,
            "open_tickets": open_tickets,
            "resolved_tickets": resolved_tickets,
            "avg_response_time_ms": avg_response_ms,
            "csat_percentage": csat_pct,
            "feedback_total": feedback_total,
            "ai_memory_operations": ai_memory_operations,
            "live_successful_memory_ops": live_memory_ops,
        },
        "charts": {
            "activity_trend": trend,
            "frequent_issues": frequent_issues,
            "ticket_status_breakdown": ticket_status_breakdown,
        },
        "recent_interactions": recent_interactions,
        "hindsight_configured": hindsight_service.is_configured(),
    }


@router.get("/insights")
async def get_memory_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    """Memory Intelligence page data calculated via SQL aggregation & live Hindsight counts."""
    total_logged_ops = db.query(func.count(MemoryActivityLog.id)).scalar() or 0
    successful_ops = (
        db.query(func.count(MemoryActivityLog.id))
        .filter(MemoryActivityLog.status == "success")
        .scalar()
        or 0
    )
    failed_ops = (
        db.query(func.count(MemoryActivityLog.id))
        .filter(MemoryActivityLog.status == "failed")
        .scalar()
        or 0
    )
    op_rows = (
        db.query(MemoryActivityLog.operation, func.count(MemoryActivityLog.id))
        .group_by(MemoryActivityLog.operation)
        .all()
    )
    operation_breakdown = [{"operation": op, "count": count} for op, count in op_rows]

    recent_logs = (
        db.query(MemoryActivityLog)
        .order_by(MemoryActivityLog.created_at.desc())
        .limit(20)
        .all()
    )

    pref_customers = (
        db.query(Customer)
        .filter(Customer.preferred_channel != "")
        .order_by(Customer.updated_at.desc())
        .limit(50)
        .all()
    )
    preferences_discovered = [
        {
            "customer_id": c.customer_id,
            "customer_name": c.name,
            "preferred_channel": c.preferred_channel,
            "technical_env": c.technical_env,
        }
        for c in pref_customers
    ]

    issue_rows = (
        db.query(Ticket.issue_category, func.count(Ticket.id))
        .group_by(Ticket.issue_category)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
        .all()
    )
    recurring_issues = [{"category": k, "count": v} for k, v in issue_rows]

    successful_fb = (
        db.query(Feedback)
        .filter(Feedback.feedback_type.in_(["helpful", "issue_resolved"]))
        .order_by(Feedback.created_at.desc())
        .limit(20)
        .all()
    )
    failed_fb = (
        db.query(Feedback)
        .filter(Feedback.feedback_type.in_(["not_helpful", "issue_not_resolved"]))
        .order_by(Feedback.created_at.desc())
        .limit(20)
        .all()
    )

    # Query real Hindsight memory counts for up to 20 most active customers
    hindsight_bank_counts = []
    total_hindsight_records = 0
    hindsight_connected = False
    if hindsight_service.is_configured():
        sample_customers = (
            db.query(Customer)
            .order_by(Customer.updated_at.desc())
            .limit(20)
            .all()
        )
        for cust in sample_customers:
            res = await hindsight_service.list_memories(cust.customer_id, limit=100)
            if res.success:
                hindsight_connected = True
                count = (
                    (res.data or {}).get("total", len(res.raw_items))
                    if isinstance(res.data, dict)
                    else len(res.raw_items)
                )
                total_hindsight_records += count
                hindsight_bank_counts.append(
                    {
                        "customer_id": cust.customer_id,
                        "customer_name": cust.name,
                        "bank_id": cust.hindsight_bank_id,
                        "memory_count": count,
                    }
                )

    return {
        "hindsight_connected": hindsight_connected,
        "hindsight_configured": hindsight_service.is_configured(),
        "total_hindsight_records": total_hindsight_records if hindsight_connected else None,
        "hindsight_bank_counts": hindsight_bank_counts,
        "total_logged_operations": total_logged_ops,
        "successful_operations": successful_ops,
        "failed_operations": failed_ops,
        "operation_breakdown": operation_breakdown,
        "recent_memory_updates": [
            {
                "id": l.id,
                "customer_id": l.customer_id,
                "operation": l.operation,
                "status": l.status,
                "summary": l.summary,
                "category": l.category,
                "created_at": l.created_at.isoformat(),
            }
            for l in recent_logs
        ],
        "recurring_issues": recurring_issues,
        "preferences_discovered": preferences_discovered,
        "successful_resolutions": [
            {
                "customer_id": f.customer_id,
                "type": f.feedback_type,
                "note": f.comment,
                "created_at": f.created_at.isoformat(),
            }
            for f in successful_fb
        ],
        "failed_resolution_patterns": [
            {
                "customer_id": f.customer_id,
                "type": f.feedback_type,
                "note": f.comment,
                "created_at": f.created_at.isoformat(),
            }
            for f in failed_fb
        ],
        "learning_note": (
            "ResolveIQ AI improves future responses through Hindsight persistent memory retention, "
            "TEMPR retrieval, and feedback-aware context injection—never by claiming LLM weight retraining."
        ),
    }
