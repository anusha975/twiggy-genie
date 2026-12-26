from __future__ import annotations

from pydantic import BaseModel, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_restaurant: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class SetCartAddressRequest(BaseModel):
    address_id: str = Field(min_length=1)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1)
    high_value_confirmed: bool = False


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default="Cancelled by user", max_length=255)
