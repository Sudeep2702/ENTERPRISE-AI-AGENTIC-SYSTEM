"""Schemas for Day 18 explainability responses."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DrivingFactor(BaseModel):
    """One ranked factor that materially drove the recommendation."""

    rank: int
    factor: str
    contribution_statement: str
    impact_direction: Literal["increases_risk", "decreases_risk", "increases_cost", "neutral"]


class FlipCondition(BaseModel):
    """A concrete threshold that would materially change the recommendation."""

    condition_statement: str
    threshold_field: str
    threshold_value: float
    current_value: float


class AssumptionsPanel(BaseModel):
    """Deterministic calculation assumptions surfaced to PMs."""

    service_level_pct: float | None
    service_level_rationale: str
    safety_stock_formula_readable: str | None
    safety_stock_method_used: Literal["z_score", "variance_multiplier"]
    base_lead_time_days: int | None
    effective_lead_time_days: int | None
    lead_time_adjustment_reason: str | None
    forecast_method: str
    forecast_horizon_days: int
    risk_inflation_multiplier: float | None
    risk_inflation_reason: str | None


class DataFreshnessPanel(BaseModel):
    """Freshness and timestamp visibility for every core input domain."""

    inventory_last_updated: datetime | None
    supplier_last_updated: datetime | None
    forecast_last_run: datetime | None
    risk_score_last_computed: datetime | None
    overall_freshness_label: Literal["Fresh", "Stale", "Unavailable"]


class HistoricalBaseline(BaseModel):
    """Comparison against the most relevant previous decision snapshot, if available."""

    previous_stockout_estimate_days: int | None
    current_stockout_estimate_days: int
    previous_reorder_cost_usd: float | None
    current_reorder_cost_usd: float
    previous_supplier_risk_tier: str | None
    current_supplier_risk_tier: str
    baseline_label: str


class AlternativeAction(BaseModel):
    """One ranked alternative to the recommended action."""

    rank: int
    action_label: str
    cost_effect_usd: float
    risk_effect: float
    visual_label: Literal["Lower cost", "Lower risk", "Balanced"]
    tradeoff_statement: str


class PMSummary(BaseModel):
    """Short PM-facing summary block for the explanation drawer."""

    verdict: str
    risk_level: Literal["Low", "Medium", "High", "Critical"]
    urgency: Literal["Immediate", "Soon", "Planned", "OK"]
    estimated_cost_usd: float
    recommended_action: str
    llm_narrative: str | None


class ExplainabilityResponse(BaseModel):
    """Full explainability payload for one live decision card."""

    card_id: str
    is_simulated: bool
    is_actionable: bool
    pm_summary: PMSummary
    why_this_recommendation: list[DrivingFactor]
    flip_conditions: list[FlipCondition]
    assumptions: AssumptionsPanel
    alternatives: list[AlternativeAction]
    historical_baseline: HistoricalBaseline
    data_freshness: DataFreshnessPanel
    generated_at: datetime
    generation_method: Literal["rule_based", "rule_based_with_llm"]
