"""Read-only endpoints for the Lead resource."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from api_gateway.api.dependencies import get_db
from api_gateway.models.domain import LeadORM

router = APIRouter(tags=["Leads"])


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_name: str
    contact_info: str
    ai_score: int
    summary: str | None = None
    idea: str | None = None
    links: list[str] | None = None
    created_at: datetime


@router.get(
    "/",
    response_model=list[LeadOut],
    status_code=status.HTTP_200_OK,
    summary="Get the 10 most recent leads",
)
async def list_leads(db: AsyncSession = Depends(get_db)) -> list[LeadOut]:
    """Return the 10 most recently created leads, newest first."""
    try:
        result = await db.execute(
            select(LeadORM).order_by(LeadORM.created_at.desc()).limit(10)
        )
        leads = result.scalars().all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching leads.",
        ) from exc

    return [LeadOut.model_validate(lead) for lead in leads]
