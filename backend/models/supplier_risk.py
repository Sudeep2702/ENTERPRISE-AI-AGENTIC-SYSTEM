"""Supplier risk response models for the SENTINEL Day 7 scoring API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SupplierRiskReason(BaseModel):
    """One PM-readable explanation for a supplier's current risk score."""

    factor_name: str
    contribution: float
    description: str


class SupplierRiskScore(BaseModel):
    """Full supplier risk breakdown returned by the Day 7 agent."""

    supplier_id: str
    supplier_name: str
    country: str
    region: str
    final_score: float = Field(ge=0.0, le=100.0)
    risk_tier: str
    top_reasons: list[SupplierRiskReason]
    factor_scores: dict[str, float]
    active_flag_event_id: str | None = None
    generated_at: str
    data_warning: str | None = None


class SupplierRiskListResponse(BaseModel):
    """List payload for the Supplier Risk Center table."""

    suppliers: list[SupplierRiskScore]
    generated_at: str
    total_count: int
    critical_count: int
    elevated_count: int
