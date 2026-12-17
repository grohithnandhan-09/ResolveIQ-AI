"""End-to-end backend tests covering Auth, Customers, Chat, Hindsight Memory, Tickets, Feedback, Analytics, and Error Handling."""

import os
import tempfile
from typing import Dict, List
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

# Point tests at an isolated temporary SQLite database
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["GROQ_API_KEY"] = ""
os.environ["HINDSIGHT_API_KEY"] = ""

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


def test_health_check(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_registration_and_login_flow(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Agent",
            "email": "test.agent@resolveiq.ai",
            "password": "Password123!",
            "role": "agent",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["access_token"]
    assert data["user"]["role"] == "agent"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Dup",
            "email": "test.agent@resolveiq.ai",
            "password": "Password123!",
            "role": "agent",
        },
    )
    assert dup.status_code == 400

    # Login succeeds & wrong password fails
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "test.agent@resolveiq.ai", "password": "Password123!"},
    )
    assert ok_login.status_code == 200

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "test.agent@resolveiq.ai", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401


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


def test_hindsight_memory_separation_preference_and_feedback_flow(client: TestClient):
    headers = _auth_header(client, "agent@resolveiq.ai", "Agent@123")
    # Simulate an isolated in-memory Hindsight bank store to test the real orchestration contract
    fake_banks: Dict[str, List[Dict[str, str]]] = {}

    async def fake_ensure_bank(customer_id: str, customer_name: str):
        fake_banks.setdefault(customer_id, [])
        return HindsightOperationResult(status="connected", success=True)

    async def fake_retain(customer_id: str, content: str, **kwargs):
        fake_banks.setdefault(customer_id, []).append(
            {"id": f"mem-{len(fake_banks[customer_id])+1}", "type": "experience", "text": content}
        )
        return HindsightOperationResult(status="connected", success=True, data={"success": True})

    async def fake_recall(customer_id: str, query: str, **kwargs):
        items = [
            {
                "id": m["id"],
                "type": m["type"],
                "text": m["text"],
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
        if not use_mem:
            return LLMResult(status="connected", success=True, content="Please share your order ID.", model="openai/gpt-oss-120b", latency_ms=110)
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
    ):
        # Step 1: Alex reports ORD101 delay
        r1 = client.post(
            "/api/chat/send",
            headers=headers,
            json={"customer_id": "CUST1001", "message": "My order ORD101 has been delayed."},
        )
        assert r1.status_code == 200
        assert r1.json()["ai_message"]["retained_to_hindsight"] is True

        # Step 2: Preference recall
        r2 = client.post(
            "/api/chat/send",
            headers=headers,
            json={
                "customer_id": "CUST1001",
                "message": "Please send important updates through email. I prefer email communication.",
            },
        )
        assert r2.status_code == 200
        assert len(r2.json()["retrieved_memories"]) >= 1

        # Verify customer isolation: CUST9001 does NOT see CUST1001's memories
        r_other = client.post(
            "/api/chat/send",
            headers=headers,
            json={"customer_id": "CUST9001", "message": "Hello"},
        )
        assert r_other.status_code == 200
        assert len(r_other.json()["retrieved_memories"]) == 0

        # Step 3: Feedback retention
        fb = client.post(
            "/api/feedback",
            headers=headers,
            json={
                "customer_id": "CUST1001",
                "feedback_type": "issue_not_resolved",
                "comment": "The previous solution did not help me.",
            },
        )
        assert fb.status_code == 201
        assert fb.json()["retained_in_hindsight"] is True

        # Step 4: Before vs After Comparison
        cmp_res = client.post(
            "/api/demo/compare",
            headers=headers,
            json={"customer_id": "CUST1001", "message": "Can you update me about my order?"},
        )
        assert cmp_res.status_code == 200
        assert len(cmp_res.json()["before_memory"]["memories_used"]) == 0
        assert len(cmp_res.json()["after_memory"]["memories_used"]) >= 2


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
        json={"status": "Resolved", "resolution_notes": "Sent priority tracking via email."},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "Resolved"

    dash = client.get("/api/analytics/dashboard?days=30", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_tickets"] >= 1

    insights = client.get("/api/analytics/insights", headers=headers)
    assert insights.status_code == 200
    assert "learning_note" in insights.json()
