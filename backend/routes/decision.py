"""Day 10 approval workflow routes for decision cards."""

from __future__ import annotations

import re
from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.decision_card import DecisionCard
from backend.schemas.decision_workflow import (
    ActionResponse,
    AuditLogEntryResponse,
    DecisionActionRequest,
    DecisionStatusResponse,
)
from backend.services.decision_workflow_service import DecisionWorkflowService
from backend.services.orchestrator import OrchestratorService

router = APIRouter(prefix="/decision", tags=["Approval Workflow"])
decision_workflow_service = DecisionWorkflowService()
orchestrator_service = OrchestratorService()

CARD_ID_PATTERN = re.compile(r"^CARD-(?P<sku_id>.+)-(?P<stamp>\d{8})$")


def _sku_id_from_card_id(card_id: str) -> str:
    """Parse the stable Day 9 card identifier back to its SKU identifier."""

    match = CARD_ID_PATTERN.match(card_id)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")
    return str(match.group("sku_id"))


async def _fetch_card_payload_or_404(card_id: str) -> dict[str, object]:
    """Fetch a Day 9 decision card from cache first, then on-demand orchestration."""

    cached_result = orchestrator_service.get_cached()
    if cached_result is not None:
        for card in cached_result.cards:
            if card.card_id == card_id:
                return cast(dict[str, object], card.model_dump(mode="json"))

    sku_id = _sku_id_from_card_id(card_id)
    decision_card = await orchestrator_service.get_decision_card_for_sku(sku_id=sku_id)
    if decision_card is None:
        raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")
    if decision_card.card_id != card_id:
        raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")
    return cast(dict[str, object], DecisionCard.model_validate(decision_card).model_dump(mode="json"))


@router.patch(
    "/{card_id}/action",
    response_model=ActionResponse,
    summary="Apply an approval workflow action to a decision card",
)
async def apply_decision_action(
    card_id: str,
    request: DecisionActionRequest,
    db: AsyncSession = Depends(get_db),
) -> ActionResponse:
    card_payload = await _fetch_card_payload_or_404(card_id=card_id)
    return await decision_workflow_service.apply_action(
        card_id=card_id,
        request=request,
        card_payload=card_payload,
        db=db,
    )


@router.get(
    "/{card_id}/status",
    response_model=DecisionStatusResponse,
    summary="Get the current approval workflow status for a decision card",
)
async def get_decision_status(
    card_id: str,
    db: AsyncSession = Depends(get_db),
) -> DecisionStatusResponse:
    return await decision_workflow_service.get_status(card_id=card_id, db=db)


@router.get(
    "/{card_id}/history",
    response_model=list[AuditLogEntryResponse],
    summary="Get the full audit trail for one decision card",
)
async def get_decision_history(
    card_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogEntryResponse]:
    return await decision_workflow_service.get_history(card_id=card_id, db=db)


@router.get(
    "/history",
    response_model=list[AuditLogEntryResponse],
    summary="Get recent approval workflow audit history across all cards",
)
async def get_all_decision_history(
    limit: int = Query(default=200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogEntryResponse]:
    return await decision_workflow_service.get_all_history(db=db, limit=limit)
