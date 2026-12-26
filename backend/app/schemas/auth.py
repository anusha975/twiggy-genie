from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import DietType


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="Twiggy User", min_length=1, max_length=120)
    diet: DietType = DietType.VEG
    allergens: list[str] = Field(default_factory=list)
    default_city: str = "Bengaluru"
    budget_inr: int | None = Field(default=None, ge=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    diet: DietType = DietType.VEG
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = Field(default=None, ge=0)


class EvalTokenResponse(BaseModel):
    token: str


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=64)
    line1: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=64)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = True


class AddressResponse(BaseModel):
    id: str
    label: str
    line1: str
    city: str
    lat: float
    lng: float
    is_default: bool


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    diet: DietType | None = None
    allergens: list[str] | None = None
    default_city: str | None = Field(default=None, min_length=2, max_length=64)
    budget_inr: int | None = Field(default=None, ge=0)
    clear_budget: bool = False


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    diet: str
    allergens: list[str]
    default_city: str
    budget_inr: int | None
    is_eval_user: bool
    addresses: list[AddressResponse] = Field(default_factory=list)


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    user: UserResponse
