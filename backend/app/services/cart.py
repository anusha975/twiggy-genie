from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.config import get_settings
from app.guardrails.exceptions import GuardrailViolation
from app.guardrails.rules import (
    enforce_allergens,
    enforce_budget,
    enforce_diet_compatibility,
    enforce_restaurant_open,
    requires_high_value_confirmation,
)
from app.models.cart import Cart, CartItem
from app.models.catalog import Dish, Restaurant
from app.models.user import Address, User
from app.services.eta import calculate_eta_minutes
from app.services.users import ensure_default_address


def compute_totals(subtotal: int) -> tuple[int, int, int]:
    """Return (delivery_fee, tax, total) for a given subtotal in INR."""
    settings = get_settings()
    if subtotal <= 0:
        return 0, 0, 0
    delivery_fee = settings.delivery_fee_inr
    tax = int(math.floor(subtotal * settings.tax_rate + 0.5))
    total = subtotal + delivery_fee + tax
    return delivery_fee, tax, total


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if cart is None:
        addr = ensure_default_address(db, user)
        cart = Cart(user_id=user.id, address_id=addr.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    elif cart.address_id is None:
        addr = ensure_default_address(db, user)
        cart.address_id = addr.id
        db.commit()
        db.refresh(cart)
    return cart


def serialize_cart(db: Session, user: User, cart: Cart | None = None) -> dict:
    if cart is None:
        cart = get_or_create_cart(db, user)
    items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.created_at.asc())
        .all()
    )
    restaurant = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    address = db.get(Address, cart.address_id) if cart.address_id else ensure_default_address(db, user)

    item_dicts: list[dict] = []
    subtotal = 0
    max_prep = 0
    for ci in items:
        dish = db.get(Dish, ci.dish_id)
        if dish is None:
            continue
        line_total = ci.unit_price * ci.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        item_dicts.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": dish.restaurant_id,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": list(dish.allergens or []),
                "quantity": ci.quantity,
                "unit_price": ci.unit_price,
                "line_total": line_total,
                "prep_minutes": dish.prep_minutes,
            }
        )

    delivery_fee, tax, total = compute_totals(subtotal)
    distance_km = 0.0
    travel_min = 0
    eta_min = 0
    if restaurant is not None and address is not None and item_dicts:
        distance_km, travel_min, eta_min = calculate_eta_minutes(
            restaurant.lat, restaurant.lng, address.lat, address.lng, max_prep
        )

    return {
        "cart_id": cart.id,
        "user_id": user.id,
        "restaurant": (
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "is_open": restaurant.is_open,
            }
            if restaurant
            else None
        ),
        "address": (
            {
                "id": address.id,
                "label": address.label,
                "line1": address.line1,
                "city": address.city,
                "lat": address.lat,
                "lng": address.lng,
            }
            if address
            else None
        ),
        "items": item_dicts,
        "item_count": sum(i["quantity"] for i in item_dicts),
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "tax": tax,
        "total": total,
        "distance_km": distance_km,
        "travel_minutes": travel_min,
        "eta_minutes": eta_min,
        "budget_inr": user.budget_inr,
        "within_budget": (user.budget_inr is None or total <= user.budget_inr),
        "requires_high_value_confirm": requires_high_value_confirmation(total),
    }


def add_item_to_cart(
    db: Session,
    user: User,
    *,
    dish_id: str,
    quantity: int = 1,
    replace_restaurant: bool = False,
) -> dict:
    if quantity <= 0:
        raise GuardrailViolation(
            "INVALID_QUANTITY",
            "Quantity must be at least 1.",
            details={"quantity": quantity},
            http_status=422,
        )
    if quantity > 50:
        raise GuardrailViolation(
            "QUANTITY_LIMIT_EXCEEDED",
            "Quantity per line item cannot exceed 50.",
            details={"quantity": quantity},
            http_status=422,
        )

    did = dish_id.strip().upper()
    dish = db.get(Dish, did)
    if dish is None:
        raise GuardrailViolation(
            "DISH_NOT_FOUND",
            f"Dish '{dish_id}' was not found.",
            http_status=404,
        )

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant is None:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant for dish not found.", http_status=404)

    # Hard backend guardrails (NEVER bypassed by prompt or agent)
    enforce_restaurant_open(db, user, restaurant, action="add_to_cart")
    enforce_diet_compatibility(db, user, dish, action="add_to_cart")
    enforce_allergens(db, user, dish, action="add_to_cart")

    cart = get_or_create_cart(db, user)
    existing_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()

    if cart.restaurant_id and cart.restaurant_id != restaurant.id and existing_items:
        if not replace_restaurant:
            other = db.get(Restaurant, cart.restaurant_id)
            raise GuardrailViolation(
                "DIFFERENT_RESTAURANT",
                (
                    f"Your cart already has items from '{other.name if other else cart.restaurant_id}'. "
                    f"Clear your cart or pass replace_restaurant=true to switch to '{restaurant.name}'."
                ),
                details={
                    "current_restaurant_id": cart.restaurant_id,
                    "requested_restaurant_id": restaurant.id,
                },
                http_status=409,
            )
        for old in existing_items:
            db.delete(old)
        existing_items = []
        db.flush()

    # Check projected COMPLETE order total (subtotal + delivery fee + tax) against user budget
    projected_subtotal = sum(ci.unit_price * ci.quantity for ci in existing_items) + (dish.price * quantity)
    _, _, projected_total = compute_totals(projected_subtotal)
    enforce_budget(
        db,
        user,
        projected_total,
        action="add_to_cart",
        label="order total (including delivery fee and tax)",
    )

    cart.restaurant_id = restaurant.id
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        .first()
    )
    if item is None:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
        )
    else:
        item.quantity += quantity
        item.unit_price = dish.price

    db.commit()
    db.refresh(cart)
    return serialize_cart(db, user, cart)


def update_cart_item_quantity(db: Session, user: User, *, dish_id: str, quantity: int) -> dict:
    cart = get_or_create_cart(db, user)
    did = dish_id.strip().upper()
    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == did).first()
    if item is None:
        raise GuardrailViolation("ITEM_NOT_IN_CART", f"Dish '{dish_id}' is not in your cart.", http_status=404)

    if quantity <= 0:
        db.delete(item)
        db.flush()
        remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
        if remaining == 0:
            cart.restaurant_id = None
        db.commit()
        return serialize_cart(db, user, cart)

    if quantity > 50:
        raise GuardrailViolation("QUANTITY_LIMIT_EXCEEDED", "Quantity cannot exceed 50.", http_status=422)

    other_subtotal = sum(
        ci.unit_price * ci.quantity
        for ci in db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.id != item.id).all()
    )
    projected_subtotal = other_subtotal + item.unit_price * quantity
    _, _, projected_total = compute_totals(projected_subtotal)
    enforce_budget(
        db,
        user,
        projected_total,
        action="update_cart_item",
        label="order total (including delivery fee and tax)",
    )
    item.quantity = quantity
    db.commit()
    return serialize_cart(db, user, cart)


def remove_cart_item(db: Session, user: User, *, dish_id: str) -> dict:
    return update_cart_item_quantity(db, user, dish_id=dish_id, quantity=0)


def clear_cart(db: Session, user: User) -> dict:
    cart = get_or_create_cart(db, user)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    db.commit()
    return serialize_cart(db, user, cart)


def set_cart_address(db: Session, user: User, *, address_id: str) -> dict:
    address = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
    if address is None:
        raise GuardrailViolation("ADDRESS_NOT_FOUND", "Delivery address not found for user.", http_status=404)
    cart = get_or_create_cart(db, user)
    cart.address_id = address.id
    db.commit()
    return serialize_cart(db, user, cart)
