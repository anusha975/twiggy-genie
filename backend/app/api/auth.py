from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.security import create_access_token, verify_password
from app.database import get_db
from app.models.user import Address, User
from app.schemas.auth import AddressResponse, AuthResponse, LoginRequest, RegisterRequest, UserResponse
from app.services.users import create_user_account

router = APIRouter(prefix="/api/auth", tags=["auth"])


def serialize_user(db: Session, user: User) -> UserResponse:
    addrs = db.query(Address).filter(Address.user_id == user.id).order_by(Address.is_default.desc()).all()
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        diet=user.diet,
        allergens=list(user.allergens or []),
        default_city=user.default_city,
        budget_inr=user.budget_inr,
        is_eval_user=user.is_eval_user,
        addresses=[
            AddressResponse(
                id=a.id,
                label=a.label,
                line1=a.line1,
                city=a.city,
                lat=a.lat,
                lng=a.lng,
                is_default=a.is_default,
            )
            for a in addrs
        ],
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user = create_user_account(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        diet=payload.diet.value,
        allergens=payload.allergens,
        default_city=payload.default_city,
        budget_inr=payload.budget_inr,
    )
    token = create_access_token(user.id, extra_claims={"diet": user.diet, "city": user.default_city})
    return AuthResponse(token=token, user=serialize_user(db, user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user.id, extra_claims={"diet": user.diet, "city": user.default_city})
    return AuthResponse(token=token, user=serialize_user(db, user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    return serialize_user(db, current_user)
