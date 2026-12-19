"""Dashboard analytics and Memory Intelligence insights computed strictly from real DB & Hindsight data."""

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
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
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    customers = db.query(Customer).all()
    tickets = db.query(Ticket).filter(Ticket.created_at >= cutoff).all()
    all_tickets = db.query(Ticket).all()
    messages = db.query(Message).filter(Message.sender == "ai", Message.created_at >= cutoff).all()
    feedbacks = db.query(Feedback).filter(Feedback.created_at >= cutoff).all()
    memory_logs = db.query(MemoryActivityLog).filter(MemoryActivityLog.created_at >= cutoff).all()
    conversations = db.query(Conversation).order_by(Conversation.updated_at.desc()).limit(8).all()

    open_tickets = [t for t in all_tickets if t.status != "Resolved"]
    resolved_tickets = [t for t in all_tickets if t.status == "Resolved"]

    latencies = [m.response_time_ms for m in messages if m.response_time_ms > 0]
    avg_response_ms = round(sum(latencies) / len(latencies)) if latencies else 0

    positive_fb = [f for f in feedbacks if f.feedback_type in ("helpful", "issue_resolved")]
    csat_pct = round((len(positive_fb) / len(feedbacks)) * 100, 1) if feedbacks else 0.0

    # Issue frequency
    issue_counts = {}
    for t in tickets:
        issue_counts[t.issue_category] = issue_counts.get(t.issue_category, 0) + 1
    frequent_issues = [
        {"category": k, "count": v}
        for k, v in sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # Daily ticket & memory trend over last 7/14/30 buckets
    bucket_days = min(days, 14)
    trend = []
    for offset in range(bucket_days - 1, -1, -1):
        day = (datetime.now(timezone.utc) - timedelta(days=offset)).date()
        day_str = day.strftime("%b %d")
        t_count = sum(1 for t in all_tickets if _to_utc_date(t.created_at) == day)
        r_count = sum(1 for t in resolved_tickets if _to_utc_date(t.updated_at) == day)
        m_count = sum(1 for m in memory_logs if _to_utc_date(m.created_at) == day)
        trend.append(
            {
                "date": day_str,
                "tickets": t_count,
                "resolved": r_count,
                "memory_ops": m_count,
            }
        )

    live_customers = sum(1 for c in customers if not c.is_demo_seeded)
    live_tickets = sum(1 for t in all_tickets if not t.is_demo_seeded)
    live_memory_ops = sum(1 for m in memory_logs if not m.is_demo_seeded and m.status == "success")

    recent_interactions = []
    for conv in conversations:
        last_msg = conv.messages[-1] if conv.messages else None
        recent_interactions.append(
            {
                "conversation_uid": conv.conversation_uid,
                "customer_id": conv.customer_id,
                "title": conv.title,
                "status": conv.status,
                "escalated": conv.escalated_to_human,
                "is_demo_seeded": conv.is_demo_seeded,
                "last_message": last_msg.content[:120] if last_msg else "",
                "updated_at": conv.updated_at.isoformat(),
            }
        )

    return {
        "window_days": days,
        "kpis": {
            "total_customers": len(customers),
            "live_customers": live_customers,
            "demo_seeded_customers": len(customers) - live_customers,
            "total_tickets": len(all_tickets),
            "live_tickets": live_tickets,
            "open_tickets": len(open_tickets),
            "resolved_tickets": len(resolved_tickets),
            "avg_response_time_ms": avg_response_ms,
            "csat_percentage": csat_pct,
            "feedback_total": len(feedbacks),
            "ai_memory_operations": len(memory_logs),
            "live_successful_memory_ops": live_memory_ops,
        },
        "charts": {
            "activity_trend": trend,
            "frequent_issues": frequent_issues,
            "ticket_status_breakdown": [
                {"status": s, "count": sum(1 for t in all_tickets if t.status == s)}
                for s in ["Open", "In Progress", "Waiting for Customer", "Resolved"]
            ],
        },
        "recent_interactions": recent_interactions,
        "hindsight_configured": hindsight_service.is_configured(),
    }


@router.get("/insights")
async def get_memory_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    """Memory Intelligence page data calculated strictly from real application & Hindsight records."""
    customers = db.query(Customer).all()
    logs = db.query(MemoryActivityLog).order_by(MemoryActivityLog.created_at.desc()).all()
    tickets = db.query(Ticket).all()
    feedbacks = db.query(Feedback).all()

    # Query real Hindsight memory counts for each customer if Hindsight is configured
    hindsight_bank_counts = []
    total_hindsight_records = 0
    hindsight_connected = False
    if hindsight_service.is_configured():
        for cust in customers:
            res = await hindsight_service.list_memories(cust.customer_id, limit=100)
            if res.success:
                hindsight_connected = True
                count = (res.data or {}).get("total", len(res.raw_items)) if isinstance(res.data, dict) else len(res.raw_items)
                total_hindsight_records += count
                hindsight_bank_counts.append(
                    {
                        "customer_id": cust.customer_id,
                        "customer_name": cust.name,
                        "bank_id": cust.hindsight_bank_id,
                        "memory_count": count,
                    }
                )

    preferences_discovered = [
        {
            "customer_id": c.customer_id,
            "customer_name": c.name,
            "preferred_channel": c.preferred_channel,
            "technical_env": c.technical_env,
        }
        for c in customers
        if c.preferred_channel
    ]

    issue_map = {}
    for t in tickets:
        issue_map[t.issue_category] = issue_map.get(t.issue_category, 0) + 1
    recurring_issues = [
        {"category": k, "count": v}
        for k, v in sorted(issue_map.items(), key=lambda x: x[1], reverse=True)
    ]

    successful_resolutions = [
        {
            "customer_id": f.customer_id,
            "type": f.feedback_type,
            "note": f.comment,
            "created_at": f.created_at.isoformat(),
        }
        for f in feedbacks
        if f.feedback_type in ("helpful", "issue_resolved")
    ]
    failed_patterns = [
        {
            "customer_id": f.customer_id,
            "type": f.feedback_type,
            "note": f.comment,
            "created_at": f.created_at.isoformat(),
        }
        for f in feedbacks
        if f.feedback_type in ("not_helpful", "issue_not_resolved")
    ]

    op_breakdown = {}
    for log in logs:
        op_breakdown[log.operation] = op_breakdown.get(log.operation, 0) + 1

    return {
        "hindsight_connected": hindsight_connected,
        "hindsight_configured": hindsight_service.is_configured(),
        "total_hindsight_records": total_hindsight_records if hindsight_connected else None,
        "hindsight_bank_counts": hindsight_bank_counts,
        "total_logged_operations": len(logs),
        "successful_operations": sum(1 for l in logs if l.status == "success"),
        "failed_operations": sum(1 for l in logs if l.status == "failed"),
        "operation_breakdown": [
            {"operation": k, "count": v} for k, v in op_breakdown.items()
        ],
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
            for l in logs[:20]
        ],
        "recurring_issues": recurring_issues,
        "preferences_discovered": preferences_discovered,
        "successful_resolutions": successful_resolutions,
        "failed_resolution_patterns": failed_patterns,
        "learning_note": (
            "ResolveIQ AI improves future responses through Hindsight persistent memory retention, "
            "TEMPR retrieval, and feedback-aware context injection—never by claiming LLM weight retraining."
        ),
    }
