"""Pydantic schemas for the ingest pipeline."""

from pydantic import BaseModel, Field


class RawLeadData(BaseModel):
    """Payload for validating a business idea via Reddit sentiment analysis.

    Attributes:
        source: Identifier of the data origin (e.g. "reddit", "web").
        idea:   Business idea to search for and analyse on Reddit.
    """

    source: str = Field(
        ...,
        min_length=1,
        max_length=64,
        examples=["reddit"],
    )
    idea: str = Field(
        ...,
        min_length=1,
        examples=["AI-powered CRM for small B2B SaaS companies"],
    )
