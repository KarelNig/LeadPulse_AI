"""Pydantic schemas for the Lead resource."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class LeadCreate(BaseModel):
    """Validated payload for creating a new Lead (used internally by ai_worker)."""

    target_id: uuid.UUID
    company_name: str = Field(..., min_length=1, max_length=255)
    contact_info: str = Field(..., min_length=1)
    source_url: HttpUrl
    ai_score: int = Field(..., ge=0, le=100)


class LeadResponse(BaseModel):
    """Full representation of a Lead returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target_id: uuid.UUID
    company_name: str
    contact_info: str
    source_url: str
    ai_score: int
    created_at: datetime
