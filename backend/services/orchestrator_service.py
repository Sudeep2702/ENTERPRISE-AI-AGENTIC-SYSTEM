"""Coordinator service that assembles agent outputs into one pipeline response."""

from collections.abc import Mapping
from typing import Any

from backend.agents.demand_forecaster_agent import DemandForecasterAgent
from backend.agents.inventory_optimizer_agent import InventoryOptimizerAgent
from backend.agents.supplier_risk_agent import SupplierRiskAgent


class OrchestratorService:
    """Coordinates multiple agents to produce a combined mock workflow output."""

    def __init__(self) -> None:
        self.demand_forecaster = DemandForecasterAgent()
        self.inventory_optimizer = InventoryOptimizerAgent()
        self.supplier_risk = SupplierRiskAgent()

    async def run_pipeline(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Run the mock end-to-end pipeline and combine agent outputs."""

        forecast_result = await self.demand_forecaster.run(
            {
                "sku_id": payload.get("sku_id", "SKU-1001"),
                "horizon_days": payload.get("horizon_days", 7),
            }
        )
        reorder_result = await self.inventory_optimizer.run(
            {
                "sku_id": payload.get("sku_id", "SKU-1001"),
                "current_stock": payload.get("current_stock", 1500),
            }
        )
        supplier_result = await self.supplier_risk.run(
            {
                "supplier_id": payload.get("supplier_id", "SUP-001"),
            }
        )

        return {
            "sku_id": payload.get("sku_id", "SKU-1001"),
            "supplier_id": payload.get("supplier_id", "SUP-001"),
            "forecast": forecast_result,
            "inventory": reorder_result,
            "supplier_risk": supplier_result,
            "decision": "Mock pipeline recommends reviewing replenishment options before demand pressure escalates.",
        }

    async def get_agent_status(self) -> dict[str, bool]:
        """Return the mock health status of all registered agents."""

        return {
            self.demand_forecaster.name: await self.demand_forecaster.health_check(),
            self.inventory_optimizer.name: await self.inventory_optimizer.health_check(),
            self.supplier_risk.name: await self.supplier_risk.health_check(),
        }
