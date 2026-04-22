"""Supplier risk routes for the SENTINEL Day 7 scoring API."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.agents.supplier_risk_agent import SupplierRiskAgent
from backend.models.supplier_risk import SupplierRiskListResponse, SupplierRiskScore

router = APIRouter()
supplier_risk_agent = SupplierRiskAgent()


@router.get(
    "/supplier-risk",
    response_model=SupplierRiskListResponse,
    summary="List supplier risk scores",
    tags=["Supplier Risk"],
)
async def list_supplier_risk_scores(
    tier: Literal["Low", "Guarded", "Elevated", "Critical"] | None = Query(default=None),
) -> SupplierRiskListResponse:
    result = supplier_risk_agent.score_all_suppliers(tier=tier)
    return SupplierRiskListResponse.model_validate(result)


@router.get(
    "/supplier-risk/{supplier_id}",
    response_model=SupplierRiskScore,
    summary="Get supplier risk score details",
    tags=["Supplier Risk"],
)
async def get_supplier_risk_score(supplier_id: str) -> SupplierRiskScore:
    try:
        result = supplier_risk_agent.score_supplier(supplier_id=supplier_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return SupplierRiskScore.model_validate(result)
