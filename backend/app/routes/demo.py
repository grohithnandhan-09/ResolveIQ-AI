"""Judge Demonstration routes: 5-step Alex Johnson (CUST1001) scenario & Before/After Memory Comparison."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database import get_db
from app.models.entities import Conversation, Customer, User
from app.schemas.schemas import CompareMemoryRequest, DemoStepRequest
from app.services.hindsight_service import hindsight_service
from app.services.llm_service import llm_service
from app.services.memory_service import (
    build_memory_explanation,
    extract_failed_attempts,
    log_memory_activity,
    recall_customer_context,
    retain_feedback_memory,
    retain_interaction_memory,
)

router = APIRouter(prefix="/api/demo", tags=["Memory Demonstration"])

DEMO_SCENARIO_STEPS = [
    {
        "step": 1,
        "day": "Day 1",
        "title": "Initial Complaint (ORD101 Delay)",
        "customer_message": "My order ORD101 has been delayed. I have already contacted support about this issue.",
        "expected_memory_effect": "Hindsight retains the ORD101 delay complaint and prior support contact into CUST1001's memory bank.",
        "is_feedback_step": False,
    },
    {
        "step": 2,
        "day": "Day 2",
        "title": "Follow-Up Without Repeating Order ID",
        "customer_message": "I still haven't received my order.",
        "expected_memory_effect": "Hindsight recalls ORD101 without asking Alex to repeat the order ID.",
        "is_feedback_step": False,
    },
    {
        "step": 3,
        "day": "Day 3",
        "title": "Communication Preference Captured",
        "customer_message": "Please send important updates through email. I prefer email communication.",
        "expected_memory_effect": "Hindsight retains Alex's preference for email communication.",
        "is_feedback_step": False,
    },
    {
        "step": 4,
        "day": "Day 4",
        "title": "Unsuccessful Resolution Recorded",
        "customer_message": "The previous solution did not help me.",
        "expected_memory_effect": "Hindsight records that the previous resolution was unsuccessful so the AI does not repeat it.",
        "is_feedback_step": True,
    },
    {
        "step": 5,
        "day": "Day 5",
        "title": "Personalized Final Resolution",
        "customer_message": "Can you update me about my order?",
        "expected_memory_effect": "Hindsight retrieves ORD101 complaint + email preference + failed solution history for a personalized response.",
        "is_feedback_step": False,
    },
]


@router.get("/scenario")
async def get_demo_scenario(current_user: User = Depends(require_roles("admin", "agent"))):
    return {
        "customer_id": "CUST1001",
        "customer_name": "Alex Johnson",
        "order_id": "ORD101",
        "steps": DEMO_SCENARIO_STEPS,
        "hindsight_configured": hindsight_service.is_configured(),
        "groq_configured": llm_service.is_configured(),
    }


@router.post("/run-step")
async def run_demo_step(
    payload: DemoStepRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    step_def = next((s for s in DEMO_SCENARIO_STEPS if s["step"] == payload.step_number), None)
    if not step_def:
        raise HTTPException(status_code=400, detail="Step number must be between 1 and 5.")

    cid = payload.customer_id.upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer '{cid}' not found.")

    msg_text = step_def["customer_message"]

    # Recall existing memories before generating response
    recall_res = await recall_customer_context(db=db, customer=customer, query=msg_text, budget="mid")

    profile = {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "plan_tier": customer.plan_tier,
        "preferred_channel": customer.preferred_channel,
        "technical_env": customer.technical_env,
        "simulated_orders": customer.simulated_orders or [],
    }

    failed_attempts = extract_failed_attempts(db, customer.customer_id, recall_res.raw_items)
    llm_res = await llm_service.generate_support_reply(
        customer_profile=profile,
        user_message=msg_text,
        conversation_history=[],
        retrieved_memories=recall_res.raw_items,
        use_memory=True,
        failed_attempts=failed_attempts,
    )

    ai_reply = (
        llm_res.content
        if llm_res.success
        else f"[Groq Unavailable — {llm_res.status}] {llm_res.error}"
    )

    retain_status = "skipped"
    retained_ok = False
    if llm_res.success:
        if step_def["is_feedback_step"]:
            fb_res = await retain_feedback_memory(
                db=db,
                customer=customer,
                feedback_type="issue_not_resolved",
                comment="Customer stated during follow-up: The previous solution did not help me.",
            )
            retain_status = fb_res.status
            retained_ok = fb_res.success
        else:
            if payload.step_number == 3:
                customer.preferred_channel = "Email"
                db.commit()
            ret_res = await retain_interaction_memory(
                db=db,
                customer=customer,
                customer_message=msg_text,
                ai_reply=ai_reply,
                category=f"demo_step_{payload.step_number}",
                tags=["demo_cust1001", f"step_{payload.step_number}"],
            )
            retain_status = ret_res.status
            retained_ok = ret_res.success

    return {
        "step": step_def,
        "customer_id": cid,
        "customer_message": msg_text,
        "ai_reply": ai_reply,
        "llm_status": llm_res.status,
        "llm_error": llm_res.error,
        "hindsight_recall_status": recall_res.status,
        "hindsight_retain_status": retain_status,
        "retained_to_hindsight": retained_ok,
        "hindsight_error": recall_res.error,
        "retrieved_memories": recall_res.raw_items,
        "memory_explanation": build_memory_explanation(
            True,
            recall_res,
            preferred_channel=customer.preferred_channel,
            failed_attempts=failed_attempts,
        ),
    }


@router.post("/compare")
async def compare_before_and_after_memory(
    payload: CompareMemoryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    """Side-by-side BEFORE MEMORY (stateless) vs AFTER MEMORY (Hindsight-powered) comparison."""
    cid = payload.customer_id.upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    profile = {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "plan_tier": customer.plan_tier,
        "preferred_channel": customer.preferred_channel,
        "technical_env": customer.technical_env,
        "simulated_orders": customer.simulated_orders or [],
    }

    # 1. BEFORE MEMORY (stateless chatbot, zero memory)
    before_llm = await llm_service.generate_support_reply(
        customer_profile=profile,
        user_message=payload.message,
        conversation_history=[],
        retrieved_memories=[],
        use_memory=False,
    )

    # 2. AFTER MEMORY (live Hindsight recall + context-aware Groq completion)
    recall_res = await recall_customer_context(db=db, customer=customer, query=payload.message, budget="mid")
    failed_attempts = extract_failed_attempts(db, customer.customer_id, recall_res.raw_items)
    after_llm = await llm_service.generate_support_reply(
        customer_profile=profile,
        user_message=payload.message,
        conversation_history=[],
        retrieved_memories=recall_res.raw_items,
        use_memory=True,
        failed_attempts=failed_attempts,
    )

    return {
        "customer_id": cid,
        "customer_name": customer.name,
        "query": payload.message,
        "before_memory": {
            "reply": before_llm.content if before_llm.success else f"[Groq Unavailable — {before_llm.status}] {before_llm.error}",
            "status": before_llm.status,
            "error": before_llm.error,
            "latency_ms": before_llm.latency_ms,
            "memories_used": [],
        },
        "after_memory": {
            "reply": after_llm.content if after_llm.success else f"[Groq Unavailable — {after_llm.status}] {after_llm.error}",
            "status": after_llm.status,
            "error": after_llm.error,
            "latency_ms": after_llm.latency_ms,
            "hindsight_status": recall_res.status,
            "hindsight_error": recall_res.error,
            "memories_used": recall_res.raw_items,
            "memory_explanation": build_memory_explanation(
            True,
            recall_res,
            preferred_channel=customer.preferred_channel,
            failed_attempts=failed_attempts,
        ),
        },
    }


@router.post("/reset/{customer_id}")
async def reset_demo_customer_memory(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "agent")),
):
    """Clear live Hindsight memories & non-seeded conversations for a clean demo reset."""
    cid = customer_id.upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    res = await hindsight_service.clear_customer_memories(cid)
    if hindsight_service.is_configured():
        log_memory_activity(
            db=db,
            customer_id=cid,
            operation="clear_bank",
            result=res,
            summary="Demo reset: cleared Hindsight memory bank." if res.success else f"Demo reset failed: {res.error}",
            category="demo_reset",
            items_affected=1 if res.success else 0,
        )

    # Also remove non-seeded test conversations for this customer via ORM cascade
    convs_to_delete = (
        db.query(Conversation)
        .filter(
            Conversation.customer_id == cid,
            Conversation.is_demo_seeded == False,  # noqa: E712
        )
        .all()
    )
    for c in convs_to_delete:
        db.delete(c)
    db.commit()

    return {
        "reset": True,
        "customer_id": cid,
        "hindsight_status": res.status,
        "hindsight_cleared": res.success,
        "hindsight_error": res.error,
    }
