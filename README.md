# LeadPulse AI 

**Production-grade, event-driven platform for business idea validation and B2B competitor analysis.**

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3.x-FF6600?logo=rabbitmq&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-6.0-47A248?logo=mongodb&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-Pytest-0A9EDC?logo=pytest&logoColor=white)

LeadPulse AI takes a raw business idea, mines real-world signals (Reddit discussions, competitor landscapes) via web search, runs them through Google Gemini, and turns the result into structured, scored leads — all asynchronously, without ever blocking the API caller.

---

## Architecture Overview

The system is built around the **Asynchronous Request-Reply** pattern. The API Gateway never performs heavy AI work inline: it validates the payload, publishes a message to RabbitMQ, and immediately responds with `202 Accepted`. Dedicated workers consume the queues, perform the LLM analysis, and persist the results. The frontend then polls the read endpoint (`GET /api/v1/leads/`) to display completed analyses.

### Content-Based Routing

The Gateway inspects the `source` field of each ingest request and routes the message to the appropriate queue via the default exchange (routing key = queue name):

| `source` value | Destination queue | Consumer | Purpose |
|---|---|---|---|
| `competitors` | `competitors_queue` | `ai_worker_competitors` | B2B competitor research (top-3 competitors, pricing, weaknesses) |
| anything else (`web`, `reddit`, …) | `raw_leads_queue` | `ai_worker` | Idea validation via Reddit sentiment analysis |

```mermaid
flowchart LR
    FE[Next.js Frontend] -->|POST /api/v1/ingest/| GW[FastAPI Gateway]
    GW -->|202 Accepted| FE
    GW -->|source == competitors| CQ[(competitors_queue)]
    GW -->|any other source| RQ[(raw_leads_queue)]
    CQ --> WC[Competitor Worker]
    RQ --> WV[Validation Worker]
    WC & WV -->|DuckDuckGo search + Gemini| AI{{AI Layer}}
    WC & WV -->|business entities| PG[(PostgreSQL)]
    WC & WV -->|raw LLM logs| MG[(MongoDB)]
    FE -->|GET /api/v1/leads/| GW
    GW --> PG
```

### Message Reliability

- Queues are declared **durable**; messages are published with **persistent** delivery mode.
- Workers use `prefetch_count=1` and an explicit ack/nack policy:
  - **Poison pill** (unparseable JSON) → `nack(requeue=False)` — discarded, never loops.
  - **Transient failure** (DB/network) → `nack(requeue=True)` — broker retries.
  - **Success** → `ack`.
- If the broker channel is unavailable, the Gateway returns **503 Service Unavailable** instead of a misleading 500.

---

## Tech Stack

### Frontend
| Technology | Role |
|---|---|
| **Next.js 16** (App Router) + React 19 | SPA with a config-driven, two-mode UI |
| **TypeScript 5** | Type safety |
| **Tailwind CSS 4** | Styling |

### Backend
| Technology | Role |
|---|---|
| **FastAPI** + Uvicorn | Async API Gateway (`/api/v1/ingest`, `/api/v1/leads`, `/api/v1/targets`) |
| **SQLAlchemy 2 (asyncio)** + asyncpg | Async PostgreSQL access |
| **Alembic** | Schema migrations |
| **Pydantic / pydantic-settings** | Payload validation & typed configuration |

### Message Broker
| Technology | Role |
|---|---|
| **RabbitMQ 3** (management plugin) | Durable work queues, content-based routing |
| **aio-pika** | Async AMQP client (robust connections, auto-reconnect) |

### Databases — Polyglot Persistence
| Store | What lives there | Why |
|---|---|---|
| **PostgreSQL 15** | Business entities: `targets`, `leads` (scores, summaries, links) | Relational integrity, indexed analytical queries, Grafana dashboards |
| **MongoDB 6** (Motor) | `lead_logs` — full raw LLM responses per processed message | Schema-flexible audit trail of every AI interaction |

### AI Layer
| Technology | Role |
|---|---|
| **Google Gemini API** | Sentiment scoring & competitive analysis (strict-JSON prompting) |
| **DuckDuckGo Search** | Real-world context: Reddit discussions / competitor & pricing pages |
| **LangSmith** | LLM tracing & observability (`@traceable` on every analysis call) |

### Observability
| Technology | Role |
|---|---|
| **Grafana** | Dashboards over PostgreSQL lead data (auto-provisioned) |

---

## Key Features

### Graceful Degradation

The AI pipeline never hard-fails on external flakiness:

- **LLM model cascade** — on a `429 ResourceExhausted` rate limit, the worker transparently falls through an ordered list of Gemini models (`gemini-2.5-flash` → `gemini-3.1-flash-lite` → `gemini-3.5-flash`) until one succeeds.
- **Fallback search context** — if DuckDuckGo search fails, the worker substitutes a synthetic-but-plausible context block so the LLM analysis can still complete instead of crashing the message.
- **Safe defaults** — malformed LLM JSON or unexpected errors degrade to a well-formed default result (score `0`, found links preserved) rather than raising.
- **Mock mode** — set `USE_MOCK_LLM=True` to develop the full pipeline offline with instant hardcoded fixtures (no API key, no network).

### Config-Driven UI

The frontend's two modes — **Market Validation** and **Competitor Research** — are not duplicated components. A single declarative `MODES` config object defines each mode's label, icon, ingest `source`, headings, placeholders, CTAs, and empty-state hints. Adding a third analysis mode is a config entry plus a new worker — zero UI rewiring.

### Fully Async, End to End

Every I/O boundary is non-blocking: FastAPI + asyncpg + Motor + aio-pika + `generate_content_async`. The only sync dependency (DuckDuckGo client) is offloaded to a thread executor.

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.12+
- Node.js 18+

### 1. Spin up the infrastructure

PostgreSQL, MongoDB, RabbitMQ and Grafana run in containers:

```bash
docker-compose up -d
```

| Service | URL / Port |
|---|---|
| PostgreSQL | `localhost:5434` |
| MongoDB | `localhost:27017` |
| RabbitMQ (AMQP) | `localhost:5672` |
| RabbitMQ Management UI | http://localhost:15672 |
| Grafana | http://localhost:3000 (admin / admin) |

### 2. Configure the environment

Create a `.env` file in the project root. **`GEMINI_API_KEY` is required** for live LLM analysis (get one at [Google AI Studio](https://aistudio.google.com/)):

```dotenv
POSTGRES_USER=leadpulse
POSTGRES_PASSWORD=leadpulse_secret
POSTGRES_DB=leadpulse
DATABASE_URL=postgresql+asyncpg://leadpulse:leadpulse_secret@localhost:5434/leadpulse

MONGO_USER=leadpulse
MONGO_PASSWORD=leadpulse_secret
MONGO_DB=leadpulse
MONGO_URL=mongodb://leadpulse:leadpulse_secret@localhost:27017/leadpulse?authSource=admin

RABBITMQ_USER=leadpulse
RABBITMQ_PASSWORD=leadpulse_secret
RABBITMQ_VHOST=leadpulse
RABBITMQ_URL=amqp://leadpulse:leadpulse_secret@localhost:5672/leadpulse

# Required for live analysis. Set USE_MOCK_LLM=True to run without it.
GEMINI_API_KEY=your_gemini_api_key_here
USE_MOCK_LLM=False

# Optional: LangSmith tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=LeadPulse_AI
```

### 3. Install dependencies & run migrations

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
```

### 4. Start the API Gateway

```bash
uvicorn api_gateway.main:app --reload --port 8000
```

Interactive API docs: http://localhost:8000/docs

> **Note:** leads require at least one active target. Create one first:
> `POST http://localhost:8000/api/v1/targets/`

### 5. Start the workers

Run each in its own terminal:

```bash
# Idea validation worker (consumes raw_leads_queue)
python -m ai_worker.main

# Competitor analysis worker (consumes competitors_queue)
python -m ai_worker_competitors.main
```

### 6. Start the frontend

```bash
cd frontend
npm install
npm run dev -- -p 3001   # port 3000 is taken by Grafana
```

Open http://localhost:3001 and submit your first idea. 🎉

---

## Testing

The project is covered by **Pytest** with full **AMQP mocking** — the RabbitMQ boundary (lifespan connect/disconnect and `publish_message`) is patched with `AsyncMock`, so the suite runs completely isolated, with **no Docker containers required**:

```bash
pytest
```

The suite verifies:

- ✅ **Content-based routing** — `source: "competitors"` lands in `competitors_queue`; every other source lands in `raw_leads_queue` (queue names asserted as literals, since they are the external contract with the workers).
- ✅ **Payload validation** — missing/empty `idea` or `source` is rejected with `422` and **never published**.
- ✅ **Broker failure handling** — a dead channel yields `503 Service Unavailable`, not a generic `500`.

---

## Project Structure

```
LeadPulse_AI/
├── api_gateway/             # FastAPI gateway: ingest, leads, targets endpoints
│   ├── api/v1/              # Versioned routers
│   ├── core/                # Config + RabbitMQ publisher (queue declarations)
│   ├── database/            # Async Postgres & Mongo connections
│   ├── models/              # SQLAlchemy ORM models
│   └── schemas/             # Pydantic request/response schemas
├── ai_worker/               # Idea-validation worker (raw_leads_queue)
│   └── services/llm.py      # DuckDuckGo Reddit search + Gemini cascade
├── ai_worker_competitors/   # Competitor-analysis worker (competitors_queue)
├── alembic/                 # Database migrations
├── frontend/                # Next.js 16 app (config-driven two-mode UI)
├── grafana/                 # Auto-provisioned dashboards & datasources
├── scripts/                 # Seeding (10k leads) & index benchmarks
├── tests/                   # Pytest suite (mocked AMQP)
└── docker-compose.yml       # Postgres, Mongo, RabbitMQ, Grafana
```

---

## License

This project is provided as-is for demonstration and internal use.
