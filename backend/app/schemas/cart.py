
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CartItemAdd(BaseModel):
    """Request to add a dish to the active cart."""

    model_config = ConfigDict(extra="forbid")

    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=20)

    @field_validator("dish_id")
    @classmethod
    def clean_dish_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Dish ID cannot be empty.")
        return value


class CartItemUpdate(BaseModel):
    """Request to update an existing cart item's quantity."""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=1, le=20)


class CartItemResponse(BaseModel):
    """A cart item with its calculated line total."""

    id: str
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class CartResponse(BaseModel):
    """Complete active cart representation."""

    id: str
    restaurant_id: str
    restaurant_name: str
    status: Literal["active", "checked_out", "abandoned"]
    version: int
    items: list[CartItemResponse]
    subtotal: Decimal
    created_at: datetime
    updated_at: datetime
