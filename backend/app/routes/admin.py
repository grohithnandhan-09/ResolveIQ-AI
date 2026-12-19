"""Admin management routes for users, AI/Hindsight config, and system diagnostics."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password, require_roles
from app.database import get_db
from app.models.entities import Conversation, Customer, SystemSetting, Ticket, User
from app.schemas.schemas import AdminConfigUpdate, AdminUserCreate, UserOut, UserRoleUpdate
from app.services.hindsight_service import hindsight_service
from app.services.llm_service import llm_service

router = APIRouter(prefix="/api/admin", tags=["Admin Panel"])


@router.get("/users", response_model=List[UserOut])
async def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user_by_admin(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    """Admin-only endpoint to create admin, support agent, or customer accounts."""
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists.",
        )

    linked_customer_id = None
    if payload.role == "customer":
        count = db.query(Customer).count() + 1001
        linked_customer_id = f"CUST{count}"
        while db.query(Customer).filter(Customer.customer_id == linked_customer_id).first():
            count += 1
            linked_customer_id = f"CUST{count}"
        db.add(
            Customer(
                customer_id=linked_customer_id,
                name=payload.full_name.strip(),
                email=email,
                hindsight_bank_id=hindsight_service.bank_id_for_customer(linked_customer_id),
                is_demo_seeded=False,
            )
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        customer_id=linked_customer_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.id == current_user.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own admin account.",
            )
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove admin privileges from your own account.",
            )

    if payload.role is not None:
        user.role = payload.role
        # Ensure customer accounts always have a linked Customer record
        if payload.role == "customer" and not user.customer_id:
            count = db.query(Customer).count() + 1001
            cid = f"CUST{count}"
            while db.query(Customer).filter(Customer.customer_id == cid).first():
                count += 1
                cid = f"CUST{count}"
            db.add(
                Customer(
                    customer_id=cid,
                    name=user.full_name,
                    email=user.email,
                    hindsight_bank_id=hindsight_service.bank_id_for_customer(cid),
                    is_demo_seeded=False,
                )
            )
            user.customer_id = cid

    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return user


@router.get("/config")
async def get_admin_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    rows = {s.key: s.value for s in db.query(SystemSetting).all()}
    groq_key, groq_model = llm_service.get_credentials()
    hs_url, hs_key = hindsight_service.get_credentials()

    return {
        "groq_configured": bool(groq_key),
        "groq_api_key_masked": f"{groq_key[:6]}...{groq_key[-4:]}" if len(groq_key) > 10 else ("configured" if groq_key else ""),
        "groq_model": rows.get("groq_model", groq_model),
        "temperature": float(rows.get("temperature", "0.4")),
        "memory_budget": rows.get("memory_budget", "mid"),
        "auto_retain_enabled": rows.get("auto_retain_enabled", "true") == "true",
        "system_persona": rows.get(
            "system_persona",
            "You are ResolveIQ AI, an intelligent, empathetic, enterprise customer support agent.",
        ),
        "hindsight_configured": hindsight_service.is_configured(),
        "hindsight_base_url": hs_url,
        "hindsight_api_key_masked": f"{hs_key[:6]}...{hs_key[-4:]}" if len(hs_key) > 10 else ("configured" if hs_key else ""),
        "system_counts": {
            "users": db.query(User).count(),
            "customers": db.query(Customer).count(),
            "tickets": db.query(Ticket).count(),
            "conversations": db.query(Conversation).count(),
        },
    }


@router.patch("/config")
async def update_admin_config(
    payload: AdminConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    updates = {}
    if payload.groq_model is not None:
        updates["groq_model"] = payload.groq_model
        llm_service.set_runtime_config(model=payload.groq_model)
    if payload.temperature is not None:
        updates["temperature"] = str(payload.temperature)
        llm_service.set_runtime_config(temperature=payload.temperature)
    if payload.memory_budget is not None:
        updates["memory_budget"] = payload.memory_budget
    if payload.auto_retain_enabled is not None:
        updates["auto_retain_enabled"] = "true" if payload.auto_retain_enabled else "false"
    if payload.system_persona is not None:
        updates["system_persona"] = payload.system_persona
        llm_service.set_runtime_config(persona=payload.system_persona)

    # Runtime-only credential overrides (never written to DB or exposed back)
    if payload.groq_api_key is not None and payload.groq_api_key.strip():
        llm_service.set_runtime_config(api_key=payload.groq_api_key.strip())
    if payload.hindsight_api_key is not None and payload.hindsight_api_key.strip():
        hindsight_service.set_runtime_credentials(api_key=payload.hindsight_api_key.strip())
    if payload.hindsight_base_url is not None and payload.hindsight_base_url.strip():
        hindsight_service.set_runtime_credentials(base_url=payload.hindsight_base_url.strip())

    for k, v in updates.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(SystemSetting(key=k, value=v))
    db.commit()
    return {"updated": True}


@router.post("/test-connections")
async def test_external_connections(
    current_user: User = Depends(require_roles("admin")),
):
    hs = await hindsight_service.check_health()
    groq = await llm_service.check_health()
    return {
        "hindsight": {
            "status": hs.status,
            "success": hs.success,
            "data": hs.data,
            "error": hs.error,
        },
        "groq": {
            "status": groq.status,
            "success": groq.success,
            "model": groq.model,
            "latency_ms": groq.latency_ms,
            "error": groq.error,
        },
    }
