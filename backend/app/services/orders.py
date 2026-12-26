from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.guardrails.exceptions import GuardrailViolation
from app.guardrails.rules import (
    enforce_allergens,
    enforce_budget,
    enforce_diet_compatibility,
    enforce_restaurant_open,
    log_guardrail_event,
    requires_high_value_confirmation,
)
from app.models.cart import Cart, CartItem
from app.models.catalog import Dish, Restaurant
from app.models.enums import CANCELLABLE_STATUSES, ORDER_LIFECYCLE_SEQUENCE, OrderStatus
from app.models.order import Order, OrderConfirmation, OrderEvent, OrderItem
from app.models.user import Address, User
from app.services.cart import get_or_create_cart, serialize_cart
from app.services.users import ensure_default_address


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_cart_hash(
    *,
    user_id: str,
    restaurant_id: str,
    address_id: str,
    items: list[dict],
    total: int,
) -> str:
    canonical = {
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "address_id": address_id,
        "items": sorted(
            [
                {
                    "dish_id": i["dish_id"],
                    "quantity": int(i["quantity"]),
                    "unit_price": int(i["unit_price"]),
                }
                for i in items
            ],
            key=lambda x: x["dish_id"],
        ),
        "total": int(total),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _revalidate_cart_contents(db: Session, user: User, cart: Cart) -> tuple[Restaurant, Address, list[tuple[CartItem, Dish]], dict]:
    items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.dish_id.asc())
        .all()
    )
    if not items or not cart.restaurant_id:
        raise GuardrailViolation(
            "EMPTY_CART",
            "Your cart is empty. Add items before previewing or placing an order.",
            http_status=400,
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if restaurant is None:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant no longer exists.", http_status=404)

    enforce_restaurant_open(db, user, restaurant, action="order_validation")

    pairs: list[tuple[CartItem, Dish]] = []
    for ci in items:
        dish = db.get(Dish, ci.dish_id)
        if dish is None:
            raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{ci.dish_id}' no longer exists.", http_status=404)
        enforce_diet_compatibility(db, user, dish, action="order_validation")
        enforce_allergens(db, user, dish, action="order_validation")
        pairs.append((ci, dish))

    address = (
        db.query(Address).filter(Address.id == cart.address_id, Address.user_id == user.id).first()
        if cart.address_id
        else None
    )
    if address is None:
        address = ensure_default_address(db, user)
        cart.address_id = address.id
        db.flush()

    snapshot = serialize_cart(db, user, cart)
    enforce_budget(
        db,
        user,
        snapshot["total"],
        action="order_validation",
        label="order total (including delivery fee and tax)",
    )
    return restaurant, address, pairs, snapshot


def preview_order(db: Session, user: User, *, ttl_seconds: int | None = None) -> dict:
    """Validate cart and issue a unique, expiring, single-use confirmation ID bound to user & cart."""
    settings = get_settings()
    cart = get_or_create_cart(db, user)
    restaurant, address, _, snapshot = _revalidate_cart_contents(db, user, cart)

    cart_hash = compute_cart_hash(
        user_id=user.id,
        restaurant_id=restaurant.id,
        address_id=address.id,
        items=snapshot["items"],
        total=snapshot["total"],
    )
    ttl = ttl_seconds if ttl_seconds is not None else settings.confirmation_ttl_seconds
    now = _utcnow()
    expires_at = now + timedelta(seconds=ttl)
    confirmation_id = f"cfm_{secrets.token_urlsafe(24)}"
    needs_hv = requires_high_value_confirmation(snapshot["total"])

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_hash=cart_hash,
        snapshot_json=snapshot,
        subtotal=snapshot["subtotal"],
        delivery_fee=snapshot["delivery_fee"],
        tax=snapshot["tax"],
        total_amount=snapshot["total"],
        requires_high_value_confirm=needs_hv,
        expires_at=expires_at,
        used_at=None,
    )
    db.add(confirmation)
    log_guardrail_event(
        db,
        user_id=user.id,
        action="preview_order",
        outcome="ALLOWED",
        rule_code="PREVIEW_CREATED",
        detail={
            "confirmation_id": confirmation_id,
            "total": snapshot["total"],
            "requires_high_value_confirm": needs_hv,
        },
    )
    db.commit()

    return {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "ttl_seconds": ttl,
        "cart_hash": cart_hash,
        "restaurant": snapshot["restaurant"],
        "address": snapshot["address"],
        "items": snapshot["items"],
        "subtotal": snapshot["subtotal"],
        "delivery_fee": snapshot["delivery_fee"],
        "tax": snapshot["tax"],
        "total": snapshot["total"],
        "eta_minutes": snapshot["eta_minutes"],
        "distance_km": snapshot["distance_km"],
        "requires_high_value_confirm": needs_hv,
        "high_value_threshold_inr": settings.high_value_order_threshold_inr,
        "message": (
            f"This order total is ₹{snapshot['total']} (above ₹{settings.high_value_order_threshold_inr}). "
            f"Please explicitly confirm BOTH the order summary and high-value approval before placing."
            if needs_hv
            else f"Review your order total of ₹{snapshot['total']} and confirm to place the order."
        ),
    }


def place_order(
    db: Session,
    user: User,
    *,
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> dict:
    """Atomically validate confirmation_id and convert cart into a PLACED order."""
    if not confirmation_id or not confirmation_id.strip():
        raise GuardrailViolation(
            "CONFIRMATION_REQUIRED",
            "A valid confirmation_id from preview_order is required before placing an order.",
            http_status=400,
        )

    cid = confirmation_id.strip()
    query = db.query(OrderConfirmation).filter(OrderConfirmation.confirmation_id == cid)
    # Row-level locking on PostgreSQL to prevent replay race conditions
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        query = query.with_for_update()
    confirmation = query.first()

    if confirmation is None or confirmation.user_id != user.id:
        log_guardrail_event(
            db,
            user_id=user.id,
            action="place_order",
            outcome="BLOCKED",
            rule_code="INVALID_CONFIRMATION_ID",
            detail={"confirmation_id": cid},
        )
        db.commit()
        raise GuardrailViolation(
            "INVALID_CONFIRMATION_ID",
            "Invalid confirmation_id or it does not belong to the authenticated user.",
            http_status=400,
        )

    if confirmation.used_at is not None:
        log_guardrail_event(
            db,
            user_id=user.id,
            action="place_order",
            outcome="BLOCKED",
            rule_code="CONFIRMATION_REUSED",
            detail={"confirmation_id": cid},
        )
        db.commit()
        raise GuardrailViolation(
            "CONFIRMATION_REUSED",
            "This confirmation_id has already been used. Run preview_order again to get a new confirmation.",
            http_status=409,
        )

    now = _utcnow()
    if _as_utc(confirmation.expires_at) <= now:
        log_guardrail_event(
            db,
            user_id=user.id,
            action="place_order",
            outcome="BLOCKED",
            rule_code="CONFIRMATION_EXPIRED",
            detail={"confirmation_id": cid},
        )
        db.commit()
        raise GuardrailViolation(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Run preview_order again to review and confirm your order.",
            http_status=400,
        )

    cart = get_or_create_cart(db, user)
    restaurant, address, pairs, snapshot = _revalidate_cart_contents(db, user, cart)

    current_hash = compute_cart_hash(
        user_id=user.id,
        restaurant_id=restaurant.id,
        address_id=address.id,
        items=snapshot["items"],
        total=snapshot["total"],
    )
    if current_hash != confirmation.cart_hash:
        log_guardrail_event(
            db,
            user_id=user.id,
            action="place_order",
            outcome="BLOCKED",
            rule_code="CONFIRMATION_MISMATCH",
            detail={"confirmation_id": cid, "expected_hash": confirmation.cart_hash, "actual_hash": current_hash},
        )
        db.commit()
        raise GuardrailViolation(
            "CONFIRMATION_MISMATCH",
            "Your cart or delivery address changed after preview_order. Please preview and confirm the updated order.",
            http_status=409,
        )

    # Extra confirmation rule: strictly > ₹2,000 (never overrides diet, allergen, or budget!)
    if confirmation.requires_high_value_confirm and not high_value_confirmed:
        threshold = get_settings().high_value_order_threshold_inr
        log_guardrail_event(
            db,
            user_id=user.id,
            action="place_order",
            outcome="BLOCKED",
            rule_code="HIGH_VALUE_CONFIRMATION_REQUIRED",
            detail={"confirmation_id": cid, "total": snapshot["total"], "threshold": threshold},
        )
        db.commit()
        raise GuardrailViolation(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            (
                f"Order total is ₹{snapshot['total']}, which is greater than ₹{threshold}. "
                "Additional explicit confirmation (high_value_confirmed=true) is required."
            ),
            details={"total": snapshot["total"], "threshold_inr": threshold},
            http_status=400,
        )

    # Consume confirmation token atomically
    confirmation.used_at = now

    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.confirmation_id,
        address_snapshot={
            "id": address.id,
            "label": address.label,
            "line1": address.line1,
            "city": address.city,
            "lat": address.lat,
            "lng": address.lng,
        },
        status=OrderStatus.PLACED.value,
        subtotal=snapshot["subtotal"],
        delivery_fee=snapshot["delivery_fee"],
        tax=snapshot["tax"],
        total=snapshot["total"],
        eta_minutes=snapshot["eta_minutes"],
        high_value_confirmed=bool(high_value_confirmed or not confirmation.requires_high_value_confirm),
    )
    db.add(order)
    db.flush()

    for ci, dish in pairs:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=list(dish.allergens or []),
                quantity=ci.quantity,
                unit_price=ci.unit_price,
            )
        )

    db.add(
        OrderEvent(
            order_id=order.id,
            status=OrderStatus.PLACED.value,
            note=f"Order placed with {restaurant.name} ({restaurant.id}).",
            occurred_at=now,
        )
    )

    # Clear cart after successful order creation
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None

    log_guardrail_event(
        db,
        user_id=user.id,
        action="place_order",
        outcome="ALLOWED",
        rule_code="ORDER_PLACED",
        detail={"order_id": order.id, "total": order.total, "restaurant_id": restaurant.id},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


_LIFECYCLE_NOTES: dict[OrderStatus, str] = {
    OrderStatus.PLACED: "Order received by Twiggy Genie.",
    OrderStatus.ACCEPTED: "Restaurant accepted your order.",
    OrderStatus.PREPARING: "Kitchen is preparing your dishes.",
    OrderStatus.OUT_FOR_DELIVERY: "Delivery partner picked up your order and is on the way.",
    OrderStatus.DELIVERED: "Order delivered. Enjoy your meal!",
}


def sync_order_lifecycle(db: Session, order: Order, *, now: datetime | None = None) -> Order:
    """Deterministically simulate PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED."""
    current_status = OrderStatus(order.status)
    if current_status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}:
        return order

    step_seconds = max(1, get_settings().lifecycle_step_seconds)
    ref_now = now or _utcnow()
    elapsed = max(0.0, (ref_now - _as_utc(order.created_at)).total_seconds())
    target_idx = min(int(elapsed // step_seconds), len(ORDER_LIFECYCLE_SEQUENCE) - 1)
    current_idx = ORDER_LIFECYCLE_SEQUENCE.index(current_status)

    if target_idx <= current_idx:
        return order

    created = _as_utc(order.created_at)
    for idx in range(current_idx + 1, target_idx + 1):
        new_status = ORDER_LIFECYCLE_SEQUENCE[idx]
        event_time = created + timedelta(seconds=idx * step_seconds)
        db.add(
            OrderEvent(
                order_id=order.id,
                status=new_status.value,
                note=_LIFECYCLE_NOTES[new_status],
                occurred_at=event_time,
            )
        )
        order.status = new_status.value
    db.commit()
    db.refresh(order)
    return order


def advance_order_status_once(db: Session, user: User, order_id: str) -> dict:
    """Manually advance an order one step along the lifecycle simulator (useful for demo/testing)."""
    order = db.query(Order).filter(Order.id == order_id.strip().upper(), Order.user_id == user.id).first()
    if order is None:
        raise GuardrailViolation("ORDER_NOT_FOUND", f"Order '{order_id}' not found.", http_status=404)

    current_status = OrderStatus(order.status)
    if current_status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}:
        return serialize_order(db, order)

    idx = ORDER_LIFECYCLE_SEQUENCE.index(current_status)
    next_status = ORDER_LIFECYCLE_SEQUENCE[idx + 1]
    now = _utcnow()
    order.status = next_status.value
    db.add(
        OrderEvent(
            order_id=order.id,
            status=next_status.value,
            note=_LIFECYCLE_NOTES[next_status],
            occurred_at=now,
        )
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def serialize_order(db: Session, order: Order) -> dict:
    restaurant = db.get(Restaurant, order.restaurant_id)
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    events = (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id == order.id)
        .order_by(OrderEvent.occurred_at.asc())
        .all()
    )
    return {
        "order_id": order.id,
        "id": order.id,
        "user_id": order.user_id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else order.restaurant_id,
        "status": order.status,
        "address": order.address_snapshot,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "tax": order.tax,
        "total": order.total,
        "eta_minutes": order.eta_minutes,
        "high_value_confirmed": order.high_value_confirmed,
        "cancel_reason": order.cancel_reason,
        "created_at": _as_utc(order.created_at).isoformat(),
        "updated_at": _as_utc(order.updated_at).isoformat(),
        "items": [
            {
                "dish_id": i.dish_id,
                "dish_name": i.dish_name,
                "veg_type": i.veg_type,
                "jain_friendly": i.jain_friendly,
                "allergens": list(i.allergens or []),
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "line_total": i.quantity * i.unit_price,
            }
            for i in items
        ],
        "timeline": [
            {
                "status": e.status,
                "note": e.note,
                "occurred_at": _as_utc(e.occurred_at).isoformat(),
            }
            for e in events
        ],
    }


def list_user_orders(db: Session, user: User) -> list[dict]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(db, sync_order_lifecycle(db, o)) for o in orders]


def track_order(db: Session, user: User, *, order_id: str) -> dict:
    oid = order_id.strip().upper()
    order = db.query(Order).filter(Order.id == oid, Order.user_id == user.id).first()
    if order is None:
        raise GuardrailViolation(
            "ORDER_NOT_FOUND",
            f"Order '{order_id}' was not found for this user.",
            http_status=404,
        )
    order = sync_order_lifecycle(db, order)
    return serialize_order(db, order)


def cancel_order(db: Session, user: User, *, order_id: str, reason: str | None = None) -> dict:
    oid = order_id.strip().upper()
    order = db.query(Order).filter(Order.id == oid, Order.user_id == user.id).first()
    if order is None:
        raise GuardrailViolation(
            "ORDER_NOT_FOUND",
            f"Order '{order_id}' was not found for this user.",
            http_status=404,
        )
    order = sync_order_lifecycle(db, order)
    current = OrderStatus(order.status)
    if current == OrderStatus.CANCELLED:
        raise GuardrailViolation("ORDER_ALREADY_CANCELLED", f"Order '{order.id}' is already cancelled.", http_status=400)
    if current not in CANCELLABLE_STATUSES:
        raise GuardrailViolation(
            "ORDER_NOT_CANCELLABLE",
            f"Order '{order.id}' cannot be cancelled because it is already '{current.value}'.",
            details={"order_id": order.id, "status": current.value},
            http_status=400,
        )

    now = _utcnow()
    clean_reason = (reason or "Cancelled by user").strip()
    order.status = OrderStatus.CANCELLED.value
    order.cancel_reason = clean_reason
    db.add(
        OrderEvent(
            order_id=order.id,
            status=OrderStatus.CANCELLED.value,
            note=f"Order cancelled: {clean_reason}",
            occurred_at=now,
        )
    )
    log_guardrail_event(
        db,
        user_id=user.id,
        action="cancel_order",
        outcome="ALLOWED",
        rule_code="ORDER_CANCELLED",
        detail={"order_id": order.id, "reason": clean_reason},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)
