"""Unit tests for POST /api/v1/ingest/ — queue routing and payload validation.

All RabbitMQ I/O is mocked out (both the lifespan connect/disconnect and the
publish call), so the suite runs fully isolated — no Docker containers needed.
"""

import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from api_gateway.main import app

INGEST_URL = "/api/v1/ingest/"


@pytest.fixture()
def publish_mock():
    """Mock the broker boundary: lifespan hooks and the publish function."""
    with (
        patch("api_gateway.core.rabbitmq.connect", new_callable=AsyncMock),
        patch("api_gateway.core.rabbitmq.disconnect", new_callable=AsyncMock),
        patch(
            "api_gateway.core.rabbitmq.publish_message", new_callable=AsyncMock
        ) as mock,
    ):
        yield mock


@pytest.fixture()
def client(publish_mock):
    """TestClient with the app lifespan running against mocked RabbitMQ."""
    with TestClient(app) as test_client:
        yield test_client


def test_routing_to_competitors_queue(client, publish_mock):
    """source == 'competitors' must be published to competitors_queue."""
    response = client.post(
        INGEST_URL,
        json={"source": "competitors", "idea": "AI CRM for small B2B SaaS"},
    )

    assert response.status_code == 202
    assert response.json() == {"status": "queued"}

    publish_mock.assert_awaited_once()
    queue_name, body = publish_mock.await_args.args
    # Queue names are the external contract with the workers — assert literals.
    assert queue_name == "competitors_queue"

    payload = json.loads(body)
    assert payload == {"source": "competitors", "idea": "AI CRM for small B2B SaaS"}


@pytest.mark.parametrize("source", ["web", "reddit", "anything-else"])
def test_routing_to_default_queue(client, publish_mock, source):
    """Any source other than 'competitors' must go to raw_leads_queue."""
    response = client.post(
        INGEST_URL,
        json={"source": source, "idea": "Uber for dog walking"},
    )

    assert response.status_code == 202
    assert response.json() == {"status": "queued"}

    publish_mock.assert_awaited_once()
    queue_name, body = publish_mock.await_args.args
    assert queue_name == "raw_leads_queue"

    payload = json.loads(body)
    assert payload["source"] == source


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"source": "web"},                     # missing required "idea"
        {"idea": "no source given"},           # missing required "source"
        {"source": "web", "idea": ""},         # idea violates min_length=1
        {"source": "", "idea": "valid idea"},  # source violates min_length=1
        {},                                    # empty object
    ],
)
def test_validation_error(client, publish_mock, bad_payload):
    """Invalid payloads must fail Pydantic validation with 422 and never publish."""
    response = client.post(INGEST_URL, json=bad_payload)

    assert response.status_code == 422
    publish_mock.assert_not_awaited()


def test_broker_unavailable_returns_503(client, publish_mock):
    """If the channel is down (RuntimeError), the API must answer 503, not 500."""
    publish_mock.side_effect = RuntimeError("RabbitMQ channel is not available.")

    response = client.post(
        INGEST_URL,
        json={"source": "web", "idea": "AI CRM"},
    )

    assert response.status_code == 503
