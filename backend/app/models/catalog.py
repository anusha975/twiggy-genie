from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Restaurant(Base):
    """Restaurant catalog seeded verbatim from data/twiggy_genie_v1/restaurants.json."""

    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # e.g. R001
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    open_hours: Mapped[str] = mapped_column(String(32), nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    dishes: Mapped[list[Dish]] = relationship(
        "Dish", back_populates="restaurant", cascade="all, delete-orphan"
    )


class Dish(Base):
    """Dish catalog seeded verbatim from data/twiggy_genie_v1/dishes.json."""

    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # e.g. D0001
    restaurant_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    veg_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # veg|egg|nonveg
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)  # 0..5
    allergens: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    price: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # INR
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, index=True)

    restaurant: Mapped[Restaurant] = relationship("Restaurant", back_populates="dishes")
