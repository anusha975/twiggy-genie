from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.commerce import AddToCartRequest, SetCartAddressRequest, UpdateCartItemRequest
from app.services.cart import (
    add_item_to_cart,
    clear_cart,
    remove_cart_item,
    serialize_cart,
    set_cart_address,
    update_cart_item_quantity,
)

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("")
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return serialize_cart(db, current_user)


@router.post("/items")
def add_item(
    payload: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return add_item_to_cart(
        db,
        current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        replace_restaurant=payload.replace_restaurant,
    )


@router.patch("/items/{dish_id}")
def update_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return update_cart_item_quantity(db, current_user, dish_id=dish_id, quantity=payload.quantity)


@router.delete("/items/{dish_id}")
def delete_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return remove_cart_item(db, current_user, dish_id=dish_id)


@router.delete("")
def empty_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return clear_cart(db, current_user)


@router.put("/address")
def change_address(
    payload: SetCartAddressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return set_cart_address(db, current_user, address_id=payload.address_id)
