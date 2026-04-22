"""Decision-card response models for the SENTINEL Day 9 orchestrator."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.models.supplier_risk import SupplierRiskReason


class AlternativeAction(BaseModel):
    """One rule-based alternative action presented on a decision card."""

    action_id: str
    title: str
    description: str
    trade_off: str


class FinancialImpact(BaseModel):
    """Plain financial impact fields for a single decision card."""

    estimated_revenue_at_risk: float
    estimated_reorder_cost: float
    currency: str


class OperationalImpact(BaseModel):
    """Operational impact fields that explain why the card matters now."""

    days_until_stockout: int
    affected_sku_count: int
    urgency_tier: str
    supplier_risk_tier: str
    lead_time_days_adjusted: float


class DecisionCard(BaseModel):
    """Final orchestrated decision card shown to downstream consumers."""

    card_id: str
    generated_at: str
    status: str

    sku_id: str
    sku_name: str
    issue: str

    priority_score: float
    confidence_score: float

    recommended_action: str
    recommendation_detail: str

    financial_impact: FinancialImpact
    operational_impact: OperationalImpact

    alternatives: list[AlternativeAction] = Field(default_factory=list, min_length=2, max_length=2)

    demand_trend: str
    supplier_risk_score: float
    top_supplier_reasons: list[SupplierRiskReason] = Field(default_factory=list)
    forecast_confidence: float

    agents_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class OrchestratorResult(BaseModel):
    """Aggregated result from one orchestrator run."""

    run_id: str
    generated_at: str
    total_skus_evaluated: int
    eligible_skus: int
    cards: list[DecisionCard] = Field(default_factory=list)
    skus_with_warnings: int
    cache_hit: bool
