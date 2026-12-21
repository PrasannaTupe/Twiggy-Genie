
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserProfileUpdate(BaseModel):
    """Fields a user can update in their profile."""

    model_config = ConfigDict(extra="forbid")

    dietary_preferences: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)

    city: str | None = None

    budget_min: float | None = Field(default=None, ge=0)
    budget_max: float | None = Field(default=None, ge=0)

    delivery_address: str | None = None
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    additional_preferences: dict[str, Any] = Field(default_factory=dict)

    @field_validator("dietary_preferences", "allergens")
    @classmethod
    def clean_string_lists(cls, values):
        if values is None:
            return values

        cleaned = [item.strip() for item in values]

        if any(not item for item in cleaned):
            raise ValueError("Preference and allergen entries cannot be empty.")

        return cleaned

    @field_validator("city", "delivery_address")
    @classmethod
    def clean_optional_strings(cls, value):
        return value.strip() if value is not None else value
