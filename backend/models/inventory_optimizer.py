"""Inventory optimizer response models for the SENTINEL Day 8 API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AlternateSupplier(BaseModel):
    """Backup supplier suggestion when the primary supplier is too risky."""

    supplier_id: str | None = None
    supplier_name: str | None = None
    risk_tier: str | None = None
    note: str | None = None


class InventoryRecommendation(BaseModel):
    """Full optimizer output for one SKU."""

    sku_id: str
    sku_name: str
    category: str
    warehouse_region: str
    generated_at: str

    average_daily_demand: float
    demand_std_dev: float | None = None

    safety_stock_raw: float
    safety_stock_adjusted: float
    safety_stock_method: str
    service_level_z: float

    lead_time_days_raw: int
    lead_time_days_adjusted: float

    reorder_point: float
    reorder_quantity: int
    ordering_cost_used: float
    holding_cost_per_unit: float

    current_inventory: int
    projected_stockout_date: str
    days_until_stockout: int
    stockout_method: str

    urgency_tier: str

    unit_cost: float
    estimated_reorder_cost: float

    primary_supplier_id: str
    primary_supplier_name: str
    primary_supplier_risk_tier: str
    supplier_risk_modifier: float
    alternate_supplier: AlternateSupplier | None = None

    explanation: str
    data_warnings: list[str] = Field(default_factory=list)


class InventoryOptimizerListResponse(BaseModel):
    """List response for inventory optimizer recommendations."""

    recommendations: list[InventoryRecommendation]
    generated_at: str
    total_skus: int
    critical_count: int
    high_count: int
    overstock_count: int
