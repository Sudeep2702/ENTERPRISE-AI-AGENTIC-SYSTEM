"""Pydantic schemas for supplier resources."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SupplierBase(BaseModel):
    """Fields shared by supplier create and update operations."""

    supplier_id: str
    name: str
    region: str
    risk_score: float
    on_time_delivery_pct: float
    lead_time_variance: float
    status: str


class SupplierCreate(SupplierBase):
    """Schema used when creating a new supplier record."""


class SupplierUpdate(BaseModel):
    """Schema used when updating a supplier record."""

    supplier_id: str | None = None
    name: str | None = None
    region: str | None = None
    risk_score: float | None = None
    on_time_delivery_pct: float | None = None
    lead_time_variance: float | None = None
    status: str | None = None


class SupplierResponse(SupplierBase):
    """Schema returned by supplier endpoints."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
