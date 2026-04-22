"""Inventory optimizer routes for the SENTINEL Day 8 API."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.agents.inventory_optimizer_agent import InventoryOptimizerAgent
from backend.models.inventory_optimizer import InventoryOptimizerListResponse, InventoryRecommendation

router = APIRouter()
inventory_optimizer_agent = InventoryOptimizerAgent()


@router.get(
    "/inventory/recommendations",
    response_model=InventoryOptimizerListResponse,
    summary="List inventory recommendations",
    tags=["Inventory Optimizer"],
)
async def list_inventory_recommendations(
    urgency: Literal["Critical", "High", "Medium", "Low", "Overstock"] | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
) -> InventoryOptimizerListResponse:
    result = await inventory_optimizer_agent.recommend_all(urgency=urgency, supplier_id=supplier_id)
    return InventoryOptimizerListResponse.model_validate(result)


@router.get(
    "/inventory/recommendations/{sku_id}",
    response_model=InventoryRecommendation,
    summary="Get inventory recommendation by SKU",
    tags=["Inventory Optimizer"],
)
async def get_inventory_recommendation(sku_id: str) -> InventoryRecommendation:
    try:
        result = await inventory_optimizer_agent.recommend_for_sku(sku_id=sku_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        if str(exc) == "Inventory record not found":
            raise HTTPException(status_code=404, detail="Inventory record not found") from exc
        raise

    return InventoryRecommendation.model_validate(result)
