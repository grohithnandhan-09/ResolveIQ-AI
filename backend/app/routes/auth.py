"""Authentication and user profile routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models.entities import Customer, User
from app.schemas.schemas import TokenResponse, UserLogin, UserOut, UserRegister
from app.services.hindsight_service import hindsight_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _generate_customer_id(db: Session) -> str:
    count = db.query(Customer).count() + 1001
    candidate = f"CUST{count}"
    while db.query(Customer).filter(Customer.customer_id == candidate).first():
        count += 1
        candidate = f"CUST{count}"
    return candidate


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Public registration endpoint. Always creates a customer account with an isolated memory bank."""
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists.",
        )

    linked_customer_id = _generate_customer_id(db)
    customer = Customer(
        customer_id=linked_customer_id,
        name=payload.full_name.strip(),
        email=email,
        hindsight_bank_id=hindsight_service.bank_id_for_customer(linked_customer_id),
        is_demo_seeded=False,
    )
    db.add(customer)

    # Strictly enforce customer role on public registration (never trust client-supplied role)
    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        role="customer",
        customer_id=linked_customer_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": user.email, "uid": user.id, "role": user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is currently deactivated.",
        )
    token = create_access_token({"sub": user.email, "uid": user.id, "role": user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)
