"""ai_worker_competitors entry point — RabbitMQ consumer that analyses competitors."""

import asyncio
import json
import logging
import sys
import uuid
from datetime import UTC, datetime

import aio_pika
import aio_pika.abc
from sqlalchemy import text

from ai_worker_competitors.core.config import settings
from ai_worker_competitors.database.db import AsyncSessionFactory, close_mongo, get_mongo_db
from ai_worker_competitors.services.llm import analyze_competitors

# asyncpg requires SelectorEventLoop on Windows (same quirk as alembic/env.py)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ai_worker_competitors")

COMPETITORS_QUEUE = "competitors_queue"


async def _resolve_target_id(session) -> uuid.UUID | None:
    """Return the id of any active target, or None when none exists yet."""
    result = await session.execute(
        text("SELECT id FROM targets WHERE is_active = true LIMIT 1")
    )
    row = result.first()
    return row[0] if row else None


async def _save_lead_to_postgres(
    ai_result: dict,
    source: str,
    idea: str,
    target_id: uuid.UUID,
) -> uuid.UUID:
    """Insert one row into the leads table and return the new lead id."""
    lead_id = uuid.uuid4()
    async with AsyncSessionFactory() as session:
        await session.execute(
            text(
                """
                INSERT INTO leads (id, target_id, company_name, contact_info, source_url,
                                   ai_score, summary, idea, links)
                VALUES (:id, :target_id, :company_name, :contact_info, :source_url,
                        :ai_score, :summary, :idea, :links)
                """
            ),
            {
                "id": lead_id,
                "target_id": target_id,
                "company_name": ai_result.get("company_name", idea),
                "contact_info": ai_result.get("contact_info", ""),
                "source_url": source,
                "ai_score": int(ai_result.get("sentiment_score", 0)),
                "summary": ai_result.get("summary") or None,
                "idea": idea,
                "links": json.dumps(ai_result.get("links") or []),
            },
        )
        await session.commit()
    return lead_id


async def _save_log_to_mongo(
    source: str,
    idea: str,
    ai_result: dict,
    lead_id: uuid.UUID | None,
) -> None:
    """Append one document to the lead_logs collection."""
    db = get_mongo_db()
    await db["lead_logs"].insert_one(
        {
            "source": source,
            "idea": idea,
            "ai_result": ai_result,
            "lead_id": str(lead_id) if lead_id else None,
            "created_at": datetime.now(UTC),
        }
    )


async def process_message(message: aio_pika.abc.AbstractIncomingMessage) -> None:
    """Handle one incoming RabbitMQ message end-to-end.

    Error policy:
      - Bad JSON           → nack, no requeue  (poison pill, can't recover)
      - No active target   → nack, no requeue  (operator must create a target first)
      - Transient DB/net   → nack, requeue=True (broker will retry)
      - Success            → ack
    """
    try:
        payload: dict = json.loads(message.body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.error("Unparseable message body — discarding. Error: %s", exc)
        await message.nack(requeue=False)
        return

    source: str = payload.get("source", "unknown")
    idea: str = payload.get("idea", "")

    try:
        ai_result = await analyze_competitors(idea)

        async with AsyncSessionFactory() as session:
            target_id = await _resolve_target_id(session)

        if target_id is None:
            logger.warning(
                "No active targets in DB — cannot insert lead. "
                "Create at least one target via POST /api/v1/targets/ and retry."
            )
            await message.nack(requeue=False)
            return

        lead_id = await _save_lead_to_postgres(ai_result, source, idea, target_id)
        logger.info("Lead %s saved to Postgres (target=%s).", lead_id, target_id)

        await _save_log_to_mongo(source, idea, ai_result, lead_id)
        logger.info("Log for lead %s saved to MongoDB.", lead_id)

        await message.ack()
        logger.info("Message acked — processing complete.")

    except Exception as exc:
        logger.exception("Transient error while processing message: %s", exc)
        await message.nack(requeue=True)


async def main() -> None:
    logger.info("ai_worker_competitors starting up…")

    connection: aio_pika.abc.AbstractRobustConnection = (
        await aio_pika.connect_robust(
            settings.rabbitmq_url,
            reconnect_interval=5,
        )
    )

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)

        queue = await channel.declare_queue(COMPETITORS_QUEUE, durable=True)
        logger.info("Listening on queue '%s'…", COMPETITORS_QUEUE)

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                await process_message(message)

    await close_mongo()
    logger.info("ai_worker_competitors shut down cleanly.")


if __name__ == "__main__":
    asyncio.run(main())
