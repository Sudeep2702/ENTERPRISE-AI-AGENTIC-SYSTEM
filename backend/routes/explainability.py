"""Day 18 explainability routes for decision cards."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.schemas.explainability import AlternativeAction, AssumptionsPanel, ExplainabilityResponse
from backend.services.explainability_service import ExplainabilityService

router = APIRouter(prefix="/explain", tags=["Explainability"])
explainability_service = ExplainabilityService()


@router.get(
    "/{card_id}",
    response_model=ExplainabilityResponse,
    summary="Explain one live decision card",
)
async def explain_card(
    card_id: str,
    include_llm: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> ExplainabilityResponse:
    return await explainability_service.explain_card(
        card_id=card_id,
        db=db,
        include_llm=include_llm,
    )


@router.get(
    "/{card_id}/assumptions",
    response_model=AssumptionsPanel,
    summary="Get only the assumptions panel for one decision card",
)
async def explain_assumptions(
    card_id: str,
    db: AsyncSession = Depends(get_db),
) -> AssumptionsPanel:
    response = await explainability_service.explain_card(card_id=card_id, db=db, include_llm=False)
    return response.assumptions


@router.get(
    "/{card_id}/alternatives",
    response_model=list[AlternativeAction],
    summary="Get only the ranked alternatives for one decision card",
)
async def explain_alternatives(
    card_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[AlternativeAction]:
    response = await explainability_service.explain_card(card_id=card_id, db=db, include_llm=False)
    return response.alternatives
