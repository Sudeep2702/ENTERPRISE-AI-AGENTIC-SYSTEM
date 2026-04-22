"""Supplier routes for the SENTINEL backend."""

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.agents.supplier_risk_agent import SupplierRiskAgent
from backend.mock_data import get_supplier, list_suppliers
from backend.schemas.supplier import SupplierResponse

router = APIRouter()
supplier_risk_agent = SupplierRiskAgent()


class SupplierRiskAssessmentResponse(BaseModel):
    """Response payload for supplier risk assessment endpoints."""

    supplier_id: str
    supplier_name: str
    risk_score: float
    risk_level: str
    factors: list[str]
    recommendation: str
    last_updated: datetime


@router.get("/", response_model=list[SupplierResponse], summary="List suppliers", tags=["Suppliers"])
async def list_supplier_records() -> list[SupplierResponse]:
    return [SupplierResponse.model_validate(item) for item in list_suppliers()]


@router.get(
    "/{supplier_id}",
    response_model=SupplierResponse,
    summary="Get supplier by supplier ID",
    tags=["Suppliers"],
)
async def get_supplier_record(supplier_id: str) -> SupplierResponse:
    supplier = get_supplier(supplier_id)
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    return SupplierResponse.model_validate(supplier)


@router.get(
    "/{supplier_id}/risk",
    response_model=SupplierRiskAssessmentResponse,
    summary="Get supplier risk assessment",
    tags=["Suppliers"],
)
async def get_supplier_risk(supplier_id: str) -> SupplierRiskAssessmentResponse:
    supplier = get_supplier(supplier_id)
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    result = await supplier_risk_agent.run({"supplier_id": supplier_id})
    return SupplierRiskAssessmentResponse.model_validate(result)
