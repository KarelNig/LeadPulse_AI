"""RESTful endpoints for the Target resource."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from api_gateway.api.dependencies import get_db
from api_gateway.models.domain import TargetORM
from api_gateway.schemas.targets import TargetCreate, TargetResponse

router = APIRouter(prefix="/targets", tags=["Targets"])


@router.post(
    "/",
    response_model=TargetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new lead target",
)
async def create_target(
    payload: TargetCreate,
    db: AsyncSession = Depends(get_db),
) -> TargetResponse:
    """Persist a new lead target and return the created resource."""
    target = TargetORM(
        name=payload.name,
        keywords=payload.keywords,
        is_active=payload.is_active,
    )
    try:
        db.add(target)
        await db.flush()
        await db.refresh(target)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Target with these attributes already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating target.",
        ) from exc

    return TargetResponse.model_validate(target)


@router.get(
    "/",
    response_model=list[TargetResponse],
    status_code=status.HTTP_200_OK,
    summary="List all lead targets",
)
async def list_targets(
    db: AsyncSession = Depends(get_db),
) -> list[TargetResponse]:
    """Return all stored lead targets ordered by creation time (newest first)."""
    try:
        result = await db.execute(
            select(TargetORM).order_by(TargetORM.created_at.desc())
        )
        targets = result.scalars().all()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching targets.",
        ) from exc

    return [TargetResponse.model_validate(t) for t in targets]


@router.get(
    "/{target_id}",
    response_model=TargetResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a single lead target by ID",
)
async def get_target(
    target_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> TargetResponse:
    """Return a single target by its UUID, or 404 if it does not exist."""
    try:
        target = await db.get(TargetORM, target_id)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching target.",
        ) from exc

    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target {target_id} not found.",
        )

    return TargetResponse.model_validate(target)
