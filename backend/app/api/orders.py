from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.commerce import CancelOrderRequest, PlaceOrderRequest
from app.services.orders import (
    advance_order_status_once,
    cancel_order,
    list_user_orders,
    place_order,
    preview_order,
    track_order,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview")
def create_preview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return preview_order(db, current_user)


@router.post("")
def create_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return place_order(
        db,
        current_user,
        confirmation_id=payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
    )


@router.get("")
def get_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    orders = list_user_orders(db, current_user)
    return {"orders": orders, "count": len(orders)}


@router.get("/{order_id}")
def get_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return track_order(db, current_user, order_id=order_id)


@router.post("/{order_id}/advance")
def advance_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Advance simulated lifecycle one step (PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED)."""
    return advance_order_status_once(db, current_user, order_id)


@router.post("/{order_id}/cancel")
def cancel_user_order(
    order_id: str,
    payload: CancelOrderRequest = CancelOrderRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return cancel_order(db, current_user, order_id=order_id, reason=payload.reason)
