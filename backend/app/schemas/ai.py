
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class InterpretationResult(BaseModel):
    """Validated decision returned by the Interpretation Agent."""

    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "tool_call",
        "clarification",
        "direct_response",
    ]

    tool_name: str | None = Field(default=None, min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    message: str | None = None

    @model_validator(mode="after")
    def validate_action_fields(self):
        if self.action == "tool_call":
            if not self.tool_name:
                raise ValueError(
                    "tool_name is required for tool_call."
                )

            if self.message is not None:
                raise ValueError(
                    "message must be null for tool_call."
                )

        else:
            if self.tool_name is not None:
                raise ValueError(
                    "tool_name must be null when no tool is called."
                )

            if self.arguments:
                raise ValueError(
                    "arguments must be empty when no tool is called."
                )

            if not self.message or not self.message.strip():
                raise ValueError(
                    "A message is required for this action."
                )

        return self
