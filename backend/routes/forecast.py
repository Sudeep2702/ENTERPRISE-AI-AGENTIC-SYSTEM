"""Forecast and orchestration routes for the SENTINEL backend."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.agents.demand_forecaster_agent import DemandForecasterAgent
from backend.agents.inventory_optimizer_agent import InventoryOptimizerAgent
from backend.models.forecast import DemandForecastResponse
from backend.services.orchestrator_service import OrchestratorService

router = APIRouter()
demand_forecaster_agent = DemandForecasterAgent()
inventory_optimizer_agent = InventoryOptimizerAgent()
orchestrator_service = OrchestratorService()


class DemandForecastRequest(BaseModel):
    """Request payload for demand forecasting."""

    sku_id: str
    horizon_days: int = 7


class ReorderRequest(BaseModel):
    """Request payload for mock reorder recommendations."""

    sku_id: str
    current_stock: int


class ReorderResponse(BaseModel):
    """Response payload for inventory reorder recommendations."""

    sku_id: str
    current_stock: int
    recommended_order_qty: int
    priority: str
    lead_time_days: int
    rationale: str
    status: str


class SupplierRiskResponse(BaseModel):
    """Supplier risk payload included in the pipeline response."""

    supplier_id: str
    supplier_name: str
    risk_score: float
    risk_level: str
    factors: list[str]
    recommendation: str
    last_updated: str


class PipelineRequest(BaseModel):
    """Combined request payload for the mock orchestration pipeline."""

    sku_id: str
    supplier_id: str
    horizon_days: int = 7
    current_stock: int


class PipelineResponse(BaseModel):
    """Combined response payload for the mock orchestration pipeline."""

    sku_id: str
    supplier_id: str
    forecast: DemandForecastResponse
    inventory: ReorderResponse
    supplier_risk: SupplierRiskResponse
    decision: str


@router.get(
    "/{sku_id}",
    response_model=DemandForecastResponse,
    summary="Get SKU demand forecast by horizon",
    tags=["Forecast"],
)
async def get_forecast(
    sku_id: str,
    horizon: Literal["7", "30", "90", "all"] = Query(default="all"),
) -> DemandForecastResponse:
    try:
        result = await demand_forecaster_agent.run({"sku_id": sku_id, "horizon": horizon})
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return DemandForecastResponse.model_validate(result)


@router.post("/demand", response_model=DemandForecastResponse, summary="Run demand forecast", tags=["Forecast"])
async def forecast_demand(payload: DemandForecastRequest) -> DemandForecastResponse:
    try:
        result = await demand_forecaster_agent.run(
            {
                "sku_id": payload.sku_id,
                "horizon": str(payload.horizon_days),
            }
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return DemandForecastResponse.model_validate(result)


@router.post("/reorder", response_model=ReorderResponse, summary="Run reorder recommendation", tags=["Forecast"])
async def forecast_reorder(payload: ReorderRequest) -> ReorderResponse:
    result = await inventory_optimizer_agent.run(payload.model_dump())
    return ReorderResponse.model_validate(result)


@router.post("/pipeline", response_model=PipelineResponse, summary="Run full mock pipeline", tags=["Forecast"])
async def run_pipeline(payload: PipelineRequest) -> PipelineResponse:
    result = await orchestrator_service.run_pipeline(payload.model_dump())
    return PipelineResponse.model_validate(result)
