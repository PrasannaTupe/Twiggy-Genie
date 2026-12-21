
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


OrderStatus = Literal[
    "placed",
    "confirmed",
    "preparing",
    "ready",
    "out_for_delivery",
    "delivered",
    "cancelled",
]


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delivery_address: str | None = Field(default=None, min_length=3, max_length=1000)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)
    idempotency_key: str = Field(min_length=8, max_length=128)

    @field_validator("delivery_address", "idempotency_key")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value

class OrderItemResponse(BaseModel):
    id: UUID
    dish_id: str | None
    dish_name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderResponse(BaseModel):
    id: UUID
    restaurant_id: str
    status: OrderStatus
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    delivery_address: str
    delivery_lat: float | None
    delivery_lng: float | None
    estimated_delivery_minutes: int | None
    payment_method: str
    payment_status: str
    items: list[OrderItemResponse]
    created_at: datetime
    updated_at: datetime
    simulated_confirm_at: datetime | None = None
    simulated_preparing_at: datetime | None = None
    simulated_ready_at: datetime | None = None
    simulated_out_for_delivery_at: datetime | None = None
    simulated_delivered_at: datetime | None = None
    status_history: list[dict] = Field(default_factory=list)
