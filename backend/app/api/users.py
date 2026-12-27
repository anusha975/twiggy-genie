from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.auth import serialize_user
from app.auth.deps import get_current_user
from app.database import get_db
from app.guardrails.rules import normalize_allergens
from app.models.audit import GuardrailAuditLog
from app.models.user import Address, User
from app.schemas.auth import AddressCreateRequest, AddressResponse, ProfileUpdateRequest, UserResponse
from app.services.users import default_coords_for_city

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/profile", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    return serialize_user(db, current_user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.diet is not None:
        current_user.diet = payload.diet.value
    if payload.allergens is not None:
        current_user.allergens = normalize_allergens(payload.allergens)
    if payload.default_city is not None:
        current_user.default_city = payload.default_city.strip()
    if payload.clear_budget:
        current_user.budget_inr = None
    elif payload.budget_inr is not None:
        current_user.budget_inr = payload.budget_inr
    db.commit()
    db.refresh(current_user)
    return serialize_user(db, current_user)


@router.get("/addresses", response_model=list[AddressResponse])
def list_addresses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AddressResponse]:
    addrs = db.query(Address).filter(Address.user_id == current_user.id).order_by(Address.is_default.desc()).all()
    return [
        AddressResponse(
            id=a.id, label=a.label, line1=a.line1, city=a.city, lat=a.lat, lng=a.lng, is_default=a.is_default
        )
        for a in addrs
    ]


@router.post("/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    if payload.lat is not None and payload.lng is not None:
        lat, lng = payload.lat, payload.lng
    else:
        lat, lng = default_coords_for_city(payload.city)

    if payload.is_default:
        db.query(Address).filter(Address.user_id == current_user.id).update({"is_default": False})

    addr = Address(
        user_id=current_user.id,
        label=payload.label.strip(),
        line1=payload.line1.strip(),
        city=payload.city.strip(),
        lat=lat,
        lng=lng,
        is_default=payload.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return AddressResponse(
        id=addr.id,
        label=addr.label,
        line1=addr.line1,
        city=addr.city,
        lat=addr.lat,
        lng=addr.lng,
        is_default=addr.is_default,
    )


@router.delete("/addresses/{address_id}")
def delete_address(
    address_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == current_user.id).first()
    if addr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found.")
    db.delete(addr)
    db.commit()
    return {"deleted": True, "id": address_id}


@router.get("/safety-log")
def get_safety_log(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return the authenticated user's own recent guardrail audit events (read-only)."""
    rows = (
        db.query(GuardrailAuditLog)
        .filter(GuardrailAuditLog.user_id == current_user.id)
        .order_by(GuardrailAuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "events": [
            {
                "id": r.id,
                "action": r.action,
                "outcome": r.outcome,
                "rule_code": r.rule_code,
                "detail": dict(r.detail_json or {}),
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in rows
        ],
        "count": len(rows),
    }
