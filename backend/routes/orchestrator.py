"""Day 9 orchestrator routes for decision-card generation."""

from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from backend.models.decision_card import DecisionCard, OrchestratorResult
from backend.services.orchestrator import OrchestratorService

router = APIRouter()
orchestrator_service = OrchestratorService()


class OrchestrateRequest(BaseModel):
    """Optional body payload for explicit SKU orchestration runs."""

    sku_ids: list[str] | None = None


@router.post(
    "/orchestrate",
    response_model=OrchestratorResult,
    summary="Run a fresh orchestrator pass",
    tags=["Orchestrator"],
)
async def run_orchestrator(
    payload: OrchestrateRequest | None = Body(default=None),
) -> OrchestratorResult:
    try:
        result = await orchestrator_service.run(sku_ids=payload.sku_ids if payload is not None else None)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return OrchestratorResult.model_validate(result)


@router.get(
    "/orchestrate/latest",
    response_model=OrchestratorResult,
    summary="Get the latest cached orchestrator result",
    tags=["Orchestrator"],
)
async def get_latest_orchestrator_result() -> OrchestratorResult:
    cached_result = orchestrator_service.get_cached()
    if cached_result is None:
        raise HTTPException(status_code=404, detail="No orchestrator result cached yet")

    return OrchestratorResult.model_validate(cached_result)


@router.get(
    "/orchestrate/{sku_id}",
    response_model=DecisionCard,
    summary="Run orchestrator for a single SKU",
    tags=["Orchestrator"],
)
async def get_orchestrator_card_for_sku(sku_id: str) -> DecisionCard:
    try:
        decision_card = await orchestrator_service.get_decision_card_for_sku(sku_id=sku_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if decision_card is None:
        raise HTTPException(status_code=404, detail=f"SKU '{sku_id}' is not eligible for a decision card")

    return DecisionCard.model_validate(decision_card)
