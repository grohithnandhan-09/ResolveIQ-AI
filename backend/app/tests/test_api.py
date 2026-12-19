"""Comprehensive backend tests covering Auth, RBAC, Security, Isolation, Public Chat, Hindsight Memory, Escalation, Tickets, and Analytics."""

import os
import tempfile
from datetime import timedelta
from typing import Dict, List
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

# Point tests at an isolated temporary SQLite database
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["GROQ_API_KEY"] = ""
os.environ["HINDSIGHT_API_KEY"] = ""
os.environ["APP_ENV"] = "development"

from app.core.security import create_access_token  # noqa: E402
from app.main import app  # noqa: E402
from app.services.hindsight_service import HindsightOperationResult  # noqa: E402
from app.services.llm_service import LLMResult  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth_header(client: TestClient, email: str, password: str) -> Dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check_and_security_headers(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    # Health includes database status check
    assert res.json()["database"] == "ok"


def test_agent_cannot_delete_customer_conversation(client: TestClient):
    agent_hdr = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    admin_hdr = _auth_header(client, "admin@resolveiq.ai", "Admin@123")
    alex_hdr = _auth_header(client, "alex@customer.demo", "Customer@123")

    # Create a fresh conversation as Alex
    created = client.post(
        "/api/chat/send",
        headers=alex_hdr,
        json={"message": "Testing delete permissions on ORD999."},
    )
    assert created.status_code == 200
    uid = created.json()["conversation_uid"]

    # Agent CANNOT delete customer conversation
    del_agent = client.delete(f"/api/chat/conversations/{uid}", headers=agent_hdr)
    assert del_agent.status_code == 403

    # Admin CAN delete it
    del_admin = client.delete(f"/api/chat/conversations/{uid}", headers=admin_hdr)
    assert del_admin.status_code == 200
    assert del_admin.json()["deleted"] is True


def test_memory_signal_extraction_and_preference_change():
    from app.services.memory_service import extract_customer_signals

    # Natural language preference switch from Phone -> Email
    s1 = extract_customer_signals(
        "Please don't call me anymore, switch from phone to email instead.",
        current_channel="Phone",
    )
    assert s1.new_preferred_channel == "Email"
    assert s1.preference_changed is True
    assert s1.previous_preferred_channel == "Phone"

    # Order ID extraction
    s2 = extract_customer_signals("Can you check ORD101 and #45892?")
    assert "ORD101" in s2.order_ids
    assert "#45892" in s2.order_ids
    assert s2.category == "complaint"

    # Hypothetical question must NOT be flagged as failed troubleshooting
    s3 = extract_customer_signals("What if reinstalling doesn't work?")
    assert s3.is_failed_attempt is False

    # Actual failed attempt IS flagged
    s4 = extract_customer_signals("I already tried reinstalling the app and it didn't work.")
    assert s4.is_failed_attempt is True
    assert s4.category == "failed_resolution"


def test_production_seed_and_jwt_validation():
    from app.config import Settings

    prod_bad_jwt = Settings(APP_ENV="production", JWT_SECRET_KEY="short")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        prod_bad_jwt.validate_production_security()

    prod_weak_seed = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY="a" * 40,
        ALLOW_DEMO_SEED=True,
        SEED_ADMIN_PASSWORD="Admin@123",
        SEED_AGENT_PASSWORD="StrongAgentPassword!1",
        SEED_CUSTOMER_PASSWORD="StrongCustPassword!1",
    )
    with pytest.raises(RuntimeError, match="SEED_ADMIN_PASSWORD"):
        prod_weak_seed.validate_production_security()

    # URL normalization for Render postgres:// URLs
    pg = Settings(DATABASE_URL="postgres://user:pass@host:5432/db")
    assert pg.normalized_database_url == "postgresql+psycopg://user:pass@host:5432/db"


def test_memory_status_endpoint_uses_ttl_cache(client: TestClient):
    admin_hdr = _auth_header(client, "admin@resolveiq.ai", "Admin@123")
    from app.routes import memory as memory_route

    memory_route._status_cache.update({"checked_at": 0.0, "health": None, "config_key": None})
    r1 = client.get("/api/memory/status", headers=admin_hdr)
    assert r1.status_code == 200
    assert r1.json()["cached"] is False

    r2 = client.get("/api/memory/status", headers=admin_hdr)
    assert r2.status_code == 200
    assert r2.json()["cached"] is True

    # Admin can explicitly force refresh
    r3 = client.get("/api/memory/status?refresh=true", headers=admin_hdr)
    assert r3.status_code == 200
    assert r3.json()["cached"] is False


def test_public_chat_never_exposes_raw_provider_errors(client: TestClient):
    with patch(
        "app.routes.chat.llm_service.generate_public_support_reply",
        return_value=LLMResult(
            status="error",
            success=False,
            model="openai/gpt-oss-120b",
            error="Secret provider stack trace or quota detail",
        ),
    ):
        res = client.post(
            "/api/chat/public",
            json={"message": "Hello", "history": []},
        )
        assert res.status_code == 200
        assert res.json()["llm_error"] is None
        assert "Secret provider" not in res.json()["reply"]


def test_public_guest_chat_unauthenticated(client: TestClient):
    res = client.post(
        "/api/chat/public",
        json={"message": "Hello, can you help with a delayed order?", "history": []},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["memory_mode"] == "guest_stateless"
    assert body["llm_status"] == "not_configured"
    assert "reply" in body and len(body["reply"]) > 0


def test_anonymous_blocked_from_protected_endpoints(client: TestClient):
    protected_gets = [
        "/api/auth/me",
        "/api/analytics/dashboard",
        "/api/analytics/insights",
        "/api/admin/users",
        "/api/admin/config",
        "/api/customers",
        "/api/customers/CUST1001",
        "/api/chat/conversations",
        "/api/tickets",
        "/api/memory/CUST1001",
        "/api/demo/scenario",
    ]
    for path in protected_gets:
        r = client.get(path)
        assert r.status_code == 401, f"Expected 401 for anonymous GET {path}, got {r.status_code}"

    # Invalid token rejected
    bad_hdr = {"Authorization": "Bearer not-a-real-jwt"}
    assert client.get("/api/auth/me", headers=bad_hdr).status_code == 401

    # Expired token rejected
    expired = create_access_token(
        {"sub": "agent@resolveiq.ai", "role": "agent"},
        expires_delta=timedelta(minutes=-5),
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_public_registration_forces_customer_role(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Attempted Admin",
            "email": "attacker@example.com",
            "password": "StrongPassword123!",
            "role": "admin",  # MUST be ignored by backend
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["user"]["role"] == "customer"
    assert data["user"]["customer_id"] and data["user"]["customer_id"].startswith("CUST")

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Dup",
            "email": "attacker@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 400

    # Weak password (<8 chars) rejected
    weak = client.post(
        "/api/auth/register",
        json={
            "full_name": "Weak",
            "email": "weak@example.com",
            "password": "short",
        },
    )
    assert weak.status_code == 422

    # Login succeeds & wrong password fails
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "attacker@example.com", "password": "StrongPassword123!"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["user"]["role"] == "customer"

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "attacker@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401


def test_rbac_customer_and_agent_boundaries(client: TestClient):
    customer_hdr = _auth_header(client, "attacker@example.com", "StrongPassword123!")
    agent_hdr = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    admin_hdr = _auth_header(client, "admin@resolveiq.ai", "Admin@123")

    # Customer cannot access dashboard, insights, admin, demo, or another customer (CUST1001)
    for path in [
        "/api/analytics/dashboard",
        "/api/analytics/insights",
        "/api/admin/users",
        "/api/admin/config",
        "/api/demo/scenario",
        "/api/customers/CUST1001",
        "/api/customers/CUST1001/profile",
        "/api/customers/CUST1001/timeline",
        "/api/memory/CUST1001",
    ]:
        r = client.get(path, headers=customer_hdr)
        assert r.status_code == 403, f"Expected 403 for customer GET {path}, got {r.status_code}"

    # Customer cannot access another customer's chat conversation or escalate it
    assert client.get("/api/chat/conversations/DEMO-CONV-CUST1001", headers=customer_hdr).status_code == 403
    assert client.delete("/api/chat/conversations/DEMO-CONV-CUST1001", headers=customer_hdr).status_code == 403
    assert client.post(
        "/api/chat/conversations/DEMO-CONV-CUST1001/escalate",
        headers=customer_hdr,
        json={"reason": "Unauthorized escalation attempt"},
    ).status_code == 403
    assert client.post(
        "/api/chat/send",
        headers=customer_hdr,
        json={"customer_id": "CUST1001", "message": "Spoofing Alex"},
    ).status_code == 403
    assert client.post(
        "/api/demo/reset/CUST1001",
        headers=customer_hdr,
    ).status_code == 403

    # Customer cannot create new customer records
    assert client.post(
        "/api/customers",
        headers=customer_hdr,
        json={"name": "Fake", "email": "fake@example.com"},
    ).status_code == 403

    # Customer cannot send feedback for another customer
    assert client.post(
        "/api/feedback",
        headers=customer_hdr,
        json={"customer_id": "CUST1001", "feedback_type": "not_helpful", "comment": "spoof"},
    ).status_code == 403

    # Customer memory status endpoint does not leak API key details
    status_res = client.get("/api/memory/status", headers=customer_hdr)
    assert status_res.status_code == 200
    assert "base_url" not in status_res.json()
    assert "api_key_masked" not in status_res.json()

    # Agent cannot access admin-only routes or clear customer bank
    assert client.get("/api/admin/users", headers=agent_hdr).status_code == 403
    assert client.get("/api/admin/config", headers=agent_hdr).status_code == 403
    assert client.post("/api/admin/test-connections", headers=agent_hdr).status_code == 403
    assert client.delete("/api/memory/CUST1001/clear", headers=agent_hdr).status_code == 403

    # Admin can access admin panel and provision staff accounts
    assert client.get("/api/admin/users", headers=admin_hdr).status_code == 200
    assert client.get("/api/admin/config", headers=admin_hdr).status_code == 200

    new_agent = client.post(
        "/api/admin/users",
        headers=admin_hdr,
        json={
            "full_name": "Provisioned Agent",
            "email": "prov.agent@resolveiq.ai",
            "password": "AgentPassword123!",
            "role": "agent",
        },
    )
    assert new_agent.status_code == 201, new_agent.text
    prov_id = new_agent.json()["id"]

    # Admin cannot self-deactivate or self-demote
    me_admin = client.get("/api/auth/me", headers=admin_hdr).json()
    assert client.patch(
        f"/api/admin/users/{me_admin['id']}",
        headers=admin_hdr,
        json={"is_active": False},
    ).status_code == 400
    assert client.patch(
        f"/api/admin/users/{me_admin['id']}",
        headers=admin_hdr,
        json={"role": "customer"},
    ).status_code == 400

    # Deactivating a user blocks both login and existing token
    prov_hdr = _auth_header(client, "prov.agent@resolveiq.ai", "AgentPassword123!")
    assert client.patch(
        f"/api/admin/users/{prov_id}",
        headers=admin_hdr,
        json={"is_active": False},
    ).status_code == 200
    assert client.get("/api/auth/me", headers=prov_hdr).status_code == 403
    assert client.post(
        "/api/auth/login",
        json={"email": "prov.agent@resolveiq.ai", "password": "AgentPassword123!"},
    ).status_code == 403


def test_customer_creation_and_bank_isolation(client: TestClient):
    headers = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    c1 = client.post(
        "/api/customers",
        headers=headers,
        json={
            "customer_id": "CUST9001",
            "name": "Maya Patel",
            "email": "maya@example.com",
            "preferred_channel": "Email",
        },
    )
    assert c1.status_code == 201, c1.text
    c2 = client.post(
        "/api/customers",
        headers=headers,
        json={
            "customer_id": "CUST9002",
            "name": "Rohan Verma",
            "email": "rohan@example.com",
            "preferred_channel": "Phone",
        },
    )
    assert c2.status_code == 201, c2.text
    assert c1.json()["hindsight_bank_id"] != c2.json()["hindsight_bank_id"]
    assert "cust9001" in c1.json()["hindsight_bank_id"]
    assert "cust9002" in c2.json()["hindsight_bank_id"]


def test_chat_graceful_handling_when_external_apis_unconfigured(client: TestClient):
    headers = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    res = client.post(
        "/api/chat/send",
        headers=headers,
        json={
            "customer_id": "CUST1001",
            "message": "My order ORD101 is delayed.",
            "use_memory": True,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["hindsight_recall_status"] == "not_configured"
    assert body["llm_status"] == "not_configured"
    assert body["ai_message"]["retained_to_hindsight"] is False
    assert "not_configured" in body["ai_message"]["content"]


def test_hindsight_memory_preference_failed_attempt_and_escalation_flow(client: TestClient):
    agent_hdr = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    alex_hdr = _auth_header(client, "alex@customer.demo", "Customer@123")
    fake_banks: Dict[str, List[Dict[str, str]]] = {}
    captured_failed_attempts: List[List[str]] = []

    async def fake_ensure_bank(customer_id: str, customer_name: str):
        fake_banks.setdefault(customer_id, [])
        return HindsightOperationResult(status="connected", success=True)

    async def fake_retain(customer_id: str, content: str, **kwargs):
        fake_banks.setdefault(customer_id, []).append(
            {
                "id": f"mem-{len(fake_banks[customer_id]) + 1}",
                "type": "experience",
                "text": content,
                "tags": kwargs.get("tags") or [],
            }
        )
        return HindsightOperationResult(status="connected", success=True, data={"success": True})

    async def fake_recall(customer_id: str, query: str, **kwargs):
        items = [
            {
                "id": m["id"],
                "type": m["type"],
                "text": m["text"],
                "tags": m.get("tags", []),
                "scores": {"semantic": 0.91, "bm25": 0.74},
            }
            for m in fake_banks.get(customer_id, [])
        ]
        return HindsightOperationResult(status="connected", success=True, raw_items=items)

    async def fake_reflect(customer_id: str, query: str, **kwargs):
        items = fake_banks.get(customer_id, [])
        return HindsightOperationResult(
            status="connected",
            success=True,
            data={"text": f"Synthesized {len(items)} memories for {customer_id}."},
        )

    async def fake_llm(**kwargs):
        mems = kwargs.get("retrieved_memories", [])
        use_mem = kwargs.get("use_memory", True)
        failed = kwargs.get("failed_attempts") or []
        captured_failed_attempts.append(failed)
        if not use_mem:
            return LLMResult(
                status="connected",
                success=True,
                content="Please share your order ID.",
                model="openai/gpt-oss-120b",
                latency_ms=110,
            )
        joined = " ".join(m["text"] for m in mems)
        return LLMResult(
            status="connected",
            success=True,
            content=f"Welcome back! Context used: {joined[:160]}",
            model="openai/gpt-oss-120b",
            latency_ms=145,
        )

    with (
        patch("app.routes.chat.llm_service.generate_support_reply", side_effect=fake_llm),
        patch("app.routes.demo.llm_service.generate_support_reply", side_effect=fake_llm),
        patch("app.services.memory_service.hindsight_service.ensure_bank", side_effect=fake_ensure_bank),
        patch("app.services.memory_service.hindsight_service.retain", side_effect=fake_retain),
        patch("app.services.memory_service.hindsight_service.recall", side_effect=fake_recall),
        patch("app.services.memory_service.hindsight_service.reflect", side_effect=fake_reflect),
        patch("app.routes.chat.hindsight_service.retain", side_effect=fake_retain),
    ):
        # Step 1: Alex reports ORD101 delay (using own customer token without passing customer_id)
        r1 = client.post(
            "/api/chat/send",
            headers=alex_hdr,
            json={"message": "My order ORD101 has been delayed."},
        )
        assert r1.status_code == 200
        conv_uid = r1.json()["conversation_uid"]
        assert r1.json()["customer_id"] == "CUST1001"
        assert r1.json()["ai_message"]["retained_to_hindsight"] is True

        # Step 2: Preference update & failed troubleshooting detection
        r2 = client.post(
            "/api/chat/send",
            headers=alex_hdr,
            json={
                "conversation_uid": conv_uid,
                "message": "Please contact me through email instead of calling.",
            },
        )
        assert r2.status_code == 200
        assert "Preference applied: Email" in r2.json()["ai_message"]["memory_explanation"]

        r3 = client.post(
            "/api/chat/send",
            headers=alex_hdr,
            json={
                "conversation_uid": conv_uid,
                "message": "I already tried reinstalling the application, but it didn't work.",
            },
        )
        assert r3.status_code == 200

        # Step 3: Follow-up turn receives failed attempt context
        r4 = client.post(
            "/api/chat/send",
            headers=alex_hdr,
            json={"conversation_uid": conv_uid, "message": "What else can I try?"},
        )
        assert r4.status_code == 200
        assert any("reinstall" in a.lower() for a in captured_failed_attempts[-1])

        # Verify customer isolation: CUST9001 sees zero memories from CUST1001
        r_other = client.post(
            "/api/chat/send",
            headers=agent_hdr,
            json={"customer_id": "CUST9001", "message": "Hello"},
        )
        assert r_other.status_code == 200
        assert len(r_other.json()["retrieved_memories"]) == 0

        # Step 4: Escalation creates a real support ticket & honest system message
        esc = client.post(
            f"/api/chat/conversations/{conv_uid}/escalate",
            headers=alex_hdr,
            json={"reason": "Repeated unresolved issue after failed troubleshooting"},
        )
        assert esc.status_code == 200, esc.text
        esc_ticket_id = esc.json()["ticket_id"]
        assert esc_ticket_id.startswith("TKT-")

        conv_after = client.get(f"/api/chat/conversations/{conv_uid}", headers=alex_hdr).json()
        assert conv_after["escalated_to_human"] is True
        assert any("No human agent has replied yet" in m["content"] for m in conv_after["messages"])

        # Step 5: Support agent replies directly to the escalated conversation
        agent_reply = client.post(
            f"/api/chat/conversations/{conv_uid}/agent-reply",
            headers=agent_hdr,
            json={"message": "Hi Alex, I've reviewed your escalated ticket and prioritized your case."},
        )
        assert agent_reply.status_code == 200, agent_reply.text
        assert agent_reply.json()["sender"] == "agent"

        # Step 6: Before vs After Comparison (staff only)
        cmp_res = client.post(
            "/api/demo/compare",
            headers=agent_hdr,
            json={"customer_id": "CUST1001", "message": "Can you update me about my order?"},
        )
        assert cmp_res.status_code == 200
        assert len(cmp_res.json()["before_memory"]["memories_used"]) == 0
        assert len(cmp_res.json()["after_memory"]["memories_used"]) >= 3


def test_ticket_lifecycle_and_dashboard_analytics(client: TestClient):
    headers = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    created = client.post(
        "/api/tickets",
        headers=headers,
        json={
            "customer_id": "CUST1001",
            "issue_category": "Order & Delivery",
            "priority": "Urgent",
            "subject": "Follow-up on ORD101 reroute",
            "description": "Customer needs priority email update.",
        },
    )
    assert created.status_code == 201, created.text
    tid = created.json()["ticket_id"]

    updated = client.patch(
        f"/api/tickets/{tid}",
        headers=headers,
        json={"status": "Resolved", "resolution_notes": "Sent priority tracking note."},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "Resolved"

    dash = client.get("/api/analytics/dashboard?days=30", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_tickets"] >= 1

    insights = client.get("/api/analytics/insights", headers=headers)
    assert insights.status_code == 200
    assert "learning_note" in insights.json()
