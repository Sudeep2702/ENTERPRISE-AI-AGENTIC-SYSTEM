"""Inventory routes for the SENTINEL backend."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status

from backend.mock_data import get_inventory_item, list_inventory_items
from backend.schemas.inventory import InventoryCreate, InventoryResponse, InventoryUpdate

router = APIRouter()


@router.get("/", response_model=list[InventoryResponse], summary="List inventory items", tags=["Inventory"])
async def list_inventory() -> list[InventoryResponse]:
    return [InventoryResponse.model_validate(item) for item in list_inventory_items()]


@router.get("/{sku_id}", response_model=InventoryResponse, summary="Get inventory item by SKU", tags=["Inventory"])
async def get_inventory(sku_id: str) -> InventoryResponse:
    inventory_item = get_inventory_item(sku_id)
    if inventory_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")
    return InventoryResponse.model_validate(inventory_item)


@router.post(
    "/",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create inventory item",
    tags=["Inventory"],
)
async def create_inventory(payload: InventoryCreate) -> InventoryResponse:
    created_at = datetime.now(timezone.utc)
    created_payload = InventoryResponse(
        id=999,
        created_at=created_at,
        updated_at=created_at,
        **payload.model_dump(),
    )
    return created_payload


@router.put("/{sku_id}", response_model=InventoryResponse, summary="Update inventory item", tags=["Inventory"])
async def update_inventory(sku_id: str, payload: InventoryUpdate) -> InventoryResponse:
    existing_item = get_inventory_item(sku_id)
    if existing_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    updated_payload = {**existing_item, **payload.model_dump(exclude_unset=True, exclude_none=True)}
    updated_payload["updated_at"] = datetime.now(timezone.utc)
    return InventoryResponse.model_validate(updated_payload)
