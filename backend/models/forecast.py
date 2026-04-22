"""Pydantic forecast response models for the SENTINEL demand forecaster."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ForecastPoint(BaseModel):
    """One chart-ready demand forecast point for a future calendar day."""

    date: str
    predicted_units: int
    lower_bound: int
    upper_bound: int


class DemandForecastResponse(BaseModel):
    """Explainable demand forecast envelope returned by the Day 6 forecaster."""

    sku_id: str
    generated_at: str
    average_daily_demand: float
    trend_direction: Literal["rising", "stable", "falling"]
    confidence_score: float = Field(ge=0.0, le=1.0)
    seasonality_applied: bool
    risk_event_adjustment: float
    risk_event_id: str | None = None
    horizon_7: list[ForecastPoint] = Field(default_factory=list)
    horizon_30: list[ForecastPoint] = Field(default_factory=list)
    horizon_90: list[ForecastPoint] = Field(default_factory=list)
    data_warning: str | None = None
