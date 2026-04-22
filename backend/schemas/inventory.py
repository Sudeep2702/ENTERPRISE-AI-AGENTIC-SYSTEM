"""Pydantic schemas for inventory resources."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InventoryBase(BaseModel):
    """Fields shared by inventory create and update operations."""

    sku_id: str
    product_name: str
    category: str
    current_stock: int
    reorder_point: int
    lead_time_days: int
    status: str


class InventoryCreate(InventoryBase):
    """Schema used when creating a new inventory record."""


class InventoryUpdate(BaseModel):
    """Schema used when updating an inventory record."""

    sku_id: str | None = None
    product_name: str | None = None
    category: str | None = None
    current_stock: int | None = None
    reorder_point: int | None = None
    lead_time_days: int | None = None
    status: str | None = None


class InventoryResponse(InventoryBase):
    """Schema returned by inventory endpoints."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
