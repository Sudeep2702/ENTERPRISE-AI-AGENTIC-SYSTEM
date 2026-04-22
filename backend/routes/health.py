"""Health routes for the SENTINEL backend."""

from __future__ import annotations

import logging

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from backend.config import settings
from backend.database import engine

logger = logging.getLogger(__name__)
router = APIRouter()


class HealthResponse(BaseModel):
    """Response payload for backend health checks."""

    status: str
    version: str
    environment: str
    database: str
    llm_narrative: str


class PingResponse(BaseModel):
    """Response payload for a simple ping check."""

    pong: bool


async def _database_status() -> str:
    """Safely report database connectivity without ever raising a 500."""

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return "connected"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Health check database probe failed: %s", exc)
        return "unavailable"


def _llm_status() -> str:
    """Report whether the optional LLM narrative layer is configured."""

    return "enabled" if (settings.ANTHROPIC_API_KEY or settings.CLAUDE_API_KEY) else "disabled"


@router.get("", response_model=HealthResponse, summary="Get backend health status", tags=["Health"])
async def get_health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=settings.APP_VERSION,
        environment="development" if settings.debug_enabled else "production",
        database=await _database_status(),
        llm_narrative=_llm_status(),
    )


@router.get("/ping", response_model=PingResponse, summary="Ping the backend service", tags=["Health"])
async def ping() -> PingResponse:
    return PingResponse(pong=True)
