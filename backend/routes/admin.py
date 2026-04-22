"""Administrative routes for generating and resetting the Day 5 dataset."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.mock_data import reset_backend_data, seed_backend_data

router = APIRouter()


class SeedRequest(BaseModel):
    """Request payload for triggering a new dataset generation."""

    seed: int = Field(default=42, ge=1, le=99999)


class AdminActionResponse(BaseModel):
    """Response payload for seed and reset actions."""

    status: str
    details: dict[str, Any]


@router.post("/seed", response_model=AdminActionResponse, summary="Generate and persist the Day 5 dataset", tags=["Admin"])
async def seed_data(payload: SeedRequest) -> AdminActionResponse:
    result = await seed_backend_data(seed=payload.seed)
    return AdminActionResponse(status="seeded", details=result)


@router.post("/reset", response_model=AdminActionResponse, summary="Reset the seeded Day 5 dataset", tags=["Admin"])
async def reset_data() -> AdminActionResponse:
    result = await reset_backend_data()
    return AdminActionResponse(status="reset", details=result)
