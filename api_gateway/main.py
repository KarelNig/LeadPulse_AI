"""FastAPI application entry point for api_gateway."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api_gateway.api.v1.ingest import router as ingest_router
from api_gateway.api.v1.leads import router as leads_router
from api_gateway.api.v1.targets import router as targets_router
from api_gateway.core import rabbitmq
from api_gateway.core.config import settings
from api_gateway.database.mongo import close_mongo_connection, get_mongo_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown lifecycle for the application.

    Startup order:
      1. Warm up the MongoDB Motor client.
      2. Connect to RabbitMQ and declare queues.

    Shutdown order (reverse):
      1. Close the RabbitMQ channel and connection.
      2. Close the Motor client.
    """
    get_mongo_client()
    await rabbitmq.connect()
    yield
    await rabbitmq.disconnect()
    await close_mongo_connection()


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(targets_router, prefix="/api/v1")
app.include_router(ingest_router, prefix="/api/v1")
app.include_router(leads_router, prefix="/api/v1/leads")


@app.get(
    "/health",
    tags=["System"],
    status_code=200,
    summary="Liveness probe",
)
async def health_check() -> JSONResponse:
    """Return the current service status.

    Used by Docker / Kubernetes health checks to confirm the process is alive.
    """
    return JSONResponse({"status": "ok", "service": settings.app_title})


if __name__ == "__main__":
    uvicorn.run(
        "api_gateway.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
