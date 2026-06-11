"""Pydantic schemas for the Target resource."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TargetCreate(BaseModel):
    """Validated payload for creating a new Target."""

    name: str = Field(..., min_length=1, max_length=255, examples=["TechStartups Berlin"])
    keywords: list[str] = Field(
        default_factory=list,
        examples=[["AI startup", "SaaS", "seed funding"]],
    )
    is_active: bool = Field(default=True)


class TargetUpdate(BaseModel):
    """Partial payload for updating an existing Target.

    All fields are optional — only provided fields will be changed.
    """

    name: str | None = Field(default=None, min_length=1, max_length=255)
    keywords: list[str] | None = Field(default=None)
    is_active: bool | None = Field(default=None)


class TargetResponse(BaseModel):
    """Full representation of a Target returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    keywords: list[str]
    is_active: bool
    created_at: datetime
