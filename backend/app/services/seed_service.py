"""Deterministic realistic demo data seeding for ResolveIQ AI.

All seeded records are tagged `is_demo_seeded=True` so the dashboard and insights
pages clearly distinguish seeded demo metrics from live production interactions.
"""

import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import hash_password
from app.models.entities import (
    Conversation,
    Customer,
    Feedback,
    Message,
    SystemSetting,
    Ticket,
    User,
)
from app.services.hindsight_service import hindsight_service

logger = logging.getLogger("resolveiq.seed")

_DEV_FALLBACK_ADMIN = "Admin@123"
_DEV_FALLBACK_AGENT = "Agent@123"
_DEV_FALLBACK_CUSTOMER = "Customer@123"


def seed_database(db: Session) -> None:
    """Populate initial demo users, customers (including CUST1001), tickets, and timelines.

    In production (`APP_ENV=production`), user/demo seeding is skipped unless
    `ALLOW_DEMO_SEED=true` AND strong non-default `SEED_*_PASSWORD` env vars are set.
    System settings defaults are always ensured non-destructively.
    """
    settings = get_settings()

    # Always ensure non-secret system settings exist (idempotent)
    defaults = {
        "groq_model": settings.GROQ_MODEL or "openai/gpt-oss-120b",
        "temperature": "0.4",
        "memory_budget": "mid",
        "auto_retain_enabled": "true",
        "system_persona": "You are ResolveIQ AI, an intelligent, empathetic, enterprise customer support agent.",
    }
    created_setting = False
    for k, v in defaults.items():
        if not db.query(SystemSetting).filter(SystemSetting.key == k).first():
            db.add(SystemSetting(key=k, value=v))
            created_setting = True
    if created_setting:
        db.commit()

    if db.query(User).count() > 0:
        return

    if settings.is_production and not settings.ALLOW_DEMO_SEED:
        logger.info(
            "Skipping demo user seeding in production (ALLOW_DEMO_SEED is false). "
            "Set ALLOW_DEMO_SEED=true and strong SEED_*_PASSWORD vars to seed an empty production DB."
        )
        return

    if settings.is_production:
        admin_pw = settings.SEED_ADMIN_PASSWORD
        agent_pw = settings.SEED_AGENT_PASSWORD
        customer_pw = settings.SEED_CUSTOMER_PASSWORD
        if not (admin_pw and agent_pw and customer_pw):
            logger.warning("Skipping production seed: SEED_*_PASSWORD variables are missing.")
            return
    else:
        admin_pw = settings.SEED_ADMIN_PASSWORD or _DEV_FALLBACK_ADMIN
        agent_pw = settings.SEED_AGENT_PASSWORD or _DEV_FALLBACK_AGENT
        customer_pw = settings.SEED_CUSTOMER_PASSWORD or _DEV_FALLBACK_CUSTOMER

    now = datetime.now(timezone.utc)

    # 1. Demo Users (Admin, Support Agent, Customer)
    users = [
        User(
            full_name="Priya Nair",
            email="admin@resolveiq.ai",
            hashed_password=hash_password(admin_pw),
            role="admin",
            is_active=True,
        ),
        User(
            full_name="Marcus Vance",
            email="agent@resolveiq.ai",
            hashed_password=hash_password(agent_pw),
            role="agent",
            is_active=True,
        ),
        User(
            full_name="Alex Johnson",
            email="alex@customer.demo",
            hashed_password=hash_password(customer_pw),
            role="customer",
            customer_id="CUST1001",
            is_active=True,
        ),
    ]
    db.add_all(users)

    # 2. Realistic Demo Customers (CUST1001 is the signature judge demonstration customer)
    customers_data = [
        {
            "customer_id": "CUST1001",
            "name": "Alex Johnson",
            "email": "alex.johnson@example.com",
            "phone": "+1-555-0194",
            "company": "Northstar Retail",
            "plan_tier": "Enterprise",
            "preferred_channel": "Email",
            "technical_env": "Chrome 131 on macOS Sequoia, Mobile App iOS 18",
            "simulated_orders": [
                {
                    "order_id": "ORD101",
                    "item": "ResolveIQ Hardware Gateway Pro",
                    "status": "Delayed at Regional Hub (Simulated)",
                    "carrier": "Simulated Express Logistics",
                    "estimated_delivery": "Pending priority reroute (24-48 hrs)",
                    "amount": "$299.00",
                    "notes": "Simulated demo order for Hack With Hyderabad 4.0 memory walkthrough.",
                }
            ],
        },
        {
            "customer_id": "CUST1002",
            "name": "Sophia Chen",
            "email": "sophia.chen@finscale.io",
            "phone": "+1-555-0142",
            "company": "FinScale Technologies",
            "plan_tier": "Enterprise",
            "preferred_channel": "Slack / Email",
            "technical_env": "REST API v2, Node.js 22, Webhook consumer",
            "simulated_orders": [
                {
                    "order_id": "ORD204",
                    "item": "Enterprise Webhook Add-on License",
                    "status": "Active (Simulated)",
                    "carrier": "Digital Provisioning",
                    "estimated_delivery": "Instant",
                    "amount": "$499.00",
                    "notes": "Simulated subscription item.",
                }
            ],
        },
        {
            "customer_id": "CUST1003",
            "name": "Arjun Mehta",
            "email": "arjun.mehta@cloudpulse.in",
            "phone": "+91-98201-44210",
            "company": "CloudPulse India",
            "plan_tier": "Pro",
            "preferred_channel": "WhatsApp / Email",
            "technical_env": "Windows 11, Edge Browser, SSO SAML 2.0",
            "simulated_orders": [
                {
                    "order_id": "ORD309",
                    "item": "Annual Pro Seat Pack (15 seats)",
                    "status": "Invoice Pending Verification (Simulated)",
                    "carrier": "Digital Billing",
                    "estimated_delivery": "Upon confirmation",
                    "amount": "$1,180.00",
                    "notes": "Simulated billing order.",
                }
            ],
        },
        {
            "customer_id": "CUST1004",
            "name": "Elena Rodriguez",
            "email": "elena@brightcart.co",
            "phone": "+1-555-0188",
            "company": "BrightCart Commerce",
            "plan_tier": "Growth",
            "preferred_channel": "Email",
            "technical_env": "Shopify Integration, Safari 18",
            "simulated_orders": [],
        },
        {
            "customer_id": "CUST1005",
            "name": "David Kim",
            "email": "dkim@quantumlaboratory.org",
            "phone": "+1-555-0167",
            "company": "Quantum Lab Systems",
            "plan_tier": "Enterprise",
            "preferred_channel": "Phone",
            "technical_env": "Linux Ubuntu 24.04, Python SDK",
            "simulated_orders": [],
        },
    ]

    for idx, c in enumerate(customers_data):
        db.add(
            Customer(
                customer_id=c["customer_id"],
                name=c["name"],
                email=c["email"],
                phone=c["phone"],
                company=c["company"],
                plan_tier=c["plan_tier"],
                preferred_channel=c["preferred_channel"],
                technical_env=c["technical_env"],
                simulated_orders=c["simulated_orders"],
                hindsight_bank_id=hindsight_service.bank_id_for_customer(c["customer_id"]),
                is_demo_seeded=True,
                created_at=now - timedelta(days=14 - idx * 2),
                updated_at=now - timedelta(days=1),
            )
        )

    # 3. Demo Tickets
    tickets_data = [
        ("TKT-1001", "CUST1001", "Alex Johnson", "Order & Delivery", "High", "In Progress",
         "Order ORD101 shipment delayed past original ETA",
         "Customer reported order ORD101 has not arrived and previous automated tracking refresh did not help.",
         "Marcus Vance", "Flagged for priority carrier reroute and email-only status notifications.", 4),
        ("TKT-1002", "CUST1002", "Sophia Chen", "API & Webhooks", "Urgent", "Open",
         "Webhook signature verification intermittent 401",
         "Production Node.js 22 consumer sees occasional HMAC mismatch during key rotation.",
         "Priya Nair", "", 3),
        ("TKT-1003", "CUST1002", "Sophia Chen", "API & Webhooks", "Medium", "Resolved",
         "Rate limit burst header clarification",
         "Requested X-RateLimit-Reset documentation for enterprise webhook retries.",
         "Marcus Vance", "Shared updated retry backoff snippet; customer confirmed resolved.", 9),
        ("TKT-1004", "CUST1003", "Arjun Mehta", "Billing & Payments", "High", "Waiting for Customer",
         "Duplicate GST invoice charge on annual renewal",
         "Customer noticed two pending holds on ORD309 during SAML SSO seat upgrade.",
         "Marcus Vance", "Issued simulated credit memo pending bank settlement confirmation.", 5),
        ("TKT-1005", "CUST1003", "Arjun Mehta", "Authentication & SSO", "Medium", "Open",
         "SAML 2.0 assertion clock skew on Windows 11 Edge",
         "Repeated login redirect loop for 3 agents after IdP certificate update.",
         "Priya Nair", "", 2),
        ("TKT-1006", "CUST1004", "Elena Rodriguez", "Integrations", "Low", "Resolved",
         "Shopify order sync delay over 15 minutes",
         "Requested faster polling interval for flash sale events.",
         "Marcus Vance", "Enabled real-time webhook bridge; customer rated helpful.", 11),
        ("TKT-1007", "CUST1005", "David Kim", "SDK & Technical", "Medium", "Resolved",
         "Python SDK timeout on large batch exports",
         "Default 30s timeout triggered on Ubuntu 24.04 batch export job.",
         "Priya Nair", "Recommended timeout=120s and streaming pagination; confirmed working.", 7),
    ]

    for tid, cid, cname, cat, prio, status, subj, desc, agent, notes, days_ago in tickets_data:
        db.add(
            Ticket(
                ticket_id=tid,
                customer_id=cid,
                customer_name=cname,
                issue_category=cat,
                priority=prio,
                status=status,
                subject=subj,
                description=desc,
                assigned_agent=agent,
                resolution_notes=notes,
                is_demo_seeded=True,
                created_at=now - timedelta(days=days_ago),
                updated_at=now - timedelta(days=max(0, days_ago - 1)),
            )
        )

    # 4. Seeded Multi-Day Timeline Conversation for CUST1001 & CUST1002
    conv1 = Conversation(
        conversation_uid="DEMO-CONV-CUST1001",
        customer_id="CUST1001",
        title="Order ORD101 Delay & Communication Preference (Demo Seeded)",
        status="active",
        is_demo_seeded=True,
        created_at=now - timedelta(days=4),
        updated_at=now - timedelta(days=1),
    )
    db.add(conv1)
    db.flush()

    seeded_msgs = [
        ("customer", "My order ORD101 has been delayed. I have already contacted support about this issue.",
         [], "Day 1 initial report seeded for timeline illustration.", 4),
        ("ai", "I'm sorry to hear about the delay with order ORD101, Alex. I've recorded your concern and checked our simulated order status—it is currently held at the regional hub. Let's get this moving for you.",
         [{"id": "demo-seed-1", "type": "experience", "text": "Day 1: Customer reported order ORD101 delayed; previously contacted support."}],
         "Demo seeded Day 1 interaction.", 4),
        ("customer", "Please send important updates through email. I prefer email communication.",
         [{"id": "demo-seed-2", "type": "world", "text": "Order ORD101 was reported delayed by Alex Johnson."}],
         "Demo seeded Day 2 preference capture.", 2),
        ("ai", "Noted, Alex—I will make sure all important updates regarding ORD101 are sent directly to your email address (alex.johnson@example.com).",
         [{"id": "demo-seed-3", "type": "observation", "text": "Customer prefers email communication for important updates."}],
         "Demo seeded Day 2 confirmation.", 2),
    ]
    for sender, content, mems, expl, days_ago in seeded_msgs:
        db.add(
            Message(
                conversation_id=conv1.id,
                sender=sender,
                content=content,
                retrieved_memories=mems,
                memory_explanation=expl,
                hindsight_status="demo_seeded",
                retained_to_hindsight=False,
                response_time_ms=420 if sender == "ai" else 0,
                model_used="demo-seeded" if sender == "ai" else "",
                created_at=now - timedelta(days=days_ago),
            )
        )

    # 5. Seeded Feedback
    db.add_all(
        [
            Feedback(
                customer_id="CUST1001",
                conversation_id=conv1.id,
                feedback_type="issue_not_resolved",
                comment="Standard tracking link refresh did not resolve the ORD101 delay.",
                retained_in_hindsight=False,
                hindsight_status="demo_seeded",
                is_demo_seeded=True,
                created_at=now - timedelta(days=1),
            ),
            Feedback(
                customer_id="CUST1002",
                feedback_type="issue_resolved",
                comment="Retry backoff snippet resolved our rate limit burst issue.",
                retained_in_hindsight=False,
                hindsight_status="demo_seeded",
                is_demo_seeded=True,
                created_at=now - timedelta(days=6),
            ),
            Feedback(
                customer_id="CUST1004",
                feedback_type="helpful",
                comment="Quick Shopify webhook fix!",
                retained_in_hindsight=False,
                hindsight_status="demo_seeded",
                is_demo_seeded=True,
                created_at=now - timedelta(days=5),
            ),
        ]
    )

    db.commit()
