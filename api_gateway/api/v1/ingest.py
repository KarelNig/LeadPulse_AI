"""Ingest endpoint — accepts raw lead data and queues it for AI processing."""

from fastapi import APIRouter, HTTPException, status

from api_gateway.core import rabbitmq
from api_gateway.core.rabbitmq import RAW_LEADS_QUEUE
from api_gateway.schemas.ingest import RawLeadData

router = APIRouter(prefix="/ingest", tags=["Ingest"])


@router.post(
    "/",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue raw lead data for AI processing",
    response_description="Acknowledgement that the message was accepted.",
)
async def ingest_raw_lead(payload: RawLeadData) -> dict[str, str]:
    """Accept raw lead data, serialise it to JSON and push it onto the
    RabbitMQ queue consumed by the AI worker.

    Returns HTTP 202 Accepted so the caller knows the message was queued but
    not yet processed.  Returns HTTP 503 if the broker is temporarily
    unreachable.
    """
    message_body: bytes = payload.model_dump_json().encode("utf-8")

    try:
        await rabbitmq.publish_message(RAW_LEADS_QUEUE, message_body)
    except RuntimeError as exc:
        # Channel not ready — broker is restarting or not yet connected.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to queue the message. Please try again.",
        ) from exc

    return {"status": "queued"}
