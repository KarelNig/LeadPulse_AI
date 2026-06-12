"""RabbitMQ connection manager for api_gateway (Producer side)."""

import logging

import aio_pika
import aio_pika.abc

from api_gateway.core.config import settings

logger = logging.getLogger(__name__)

# Queue that the AI worker (idea validation) consumes from.
RAW_LEADS_QUEUE = "raw_leads_queue"

# Queue that the competitor-analysis worker consumes from.
COMPETITORS_QUEUE = "competitors_queue"

# Module-level singletons — managed exclusively through connect() / disconnect().
_connection: aio_pika.abc.AbstractRobustConnection | None = None
_channel: aio_pika.abc.AbstractRobustChannel | None = None


async def connect() -> None:
    """Open a robust connection and channel to RabbitMQ.

    Uses aio_pika.connect_robust() so the driver transparently re-establishes
    the TCP connection after a broker restart or transient network failure.
    The queue is declared here so the first publish never races against a
    missing queue.

    Intended to be called once from the FastAPI lifespan startup hook.
    """
    global _connection, _channel

    _connection = await aio_pika.connect_robust(
        settings.rabbitmq_url,
        # Surface reconnection attempts so ops can observe them in logs.
        reconnect_interval=5,
    )
    _channel = await _connection.channel()

    # Durable so the queues survive a broker restart.
    await _channel.declare_queue(RAW_LEADS_QUEUE, durable=True)
    await _channel.declare_queue(COMPETITORS_QUEUE, durable=True)

    logger.info(
        "RabbitMQ connected. Queues '%s' and '%s' are ready.",
        RAW_LEADS_QUEUE,
        COMPETITORS_QUEUE,
    )


async def disconnect() -> None:
    """Gracefully close the channel and connection.

    Intended to be called once from the FastAPI lifespan shutdown hook.
    Safe to call even if connect() was never successfully awaited.
    """
    global _connection, _channel

    if _channel is not None and not _channel.is_closed:
        await _channel.close()
    _channel = None

    if _connection is not None and not _connection.is_closed:
        await _connection.close()
    _connection = None

    logger.info("RabbitMQ connection closed.")


async def publish_message(queue_name: str, body: bytes) -> None:
    """Publish a persistent message to *queue_name* via the default exchange.

    The default exchange routes messages to the queue whose name equals the
    routing key — so this is a straightforward point-to-point delivery.

    Args:
        queue_name: Routing key / destination queue name.
        body:       Raw bytes to publish (typically UTF-8 encoded JSON).

    Raises:
        RuntimeError: If the channel is not open (broker not yet connected or
                      the connection was lost and not yet recovered).
    """
    if _channel is None or _channel.is_closed:
        raise RuntimeError(
            "RabbitMQ channel is not available. "
            "The broker may be restarting — retry in a moment."
        )

    await _channel.default_exchange.publish(
        aio_pika.Message(
            body=body,
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key=queue_name,
    )
    logger.debug("Published %d bytes to queue '%s'.", len(body), queue_name)
