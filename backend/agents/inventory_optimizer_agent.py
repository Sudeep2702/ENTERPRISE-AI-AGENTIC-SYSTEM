"""Deterministic inventory optimization for the SENTINEL Day 8 MVP."""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from backend.agents.base_agent import BaseAgent
from backend.agents.demand_forecaster_agent import DemandForecasterAgent
from backend.agents.supplier_risk_agent import SupplierRiskAgent
from backend.mock_data import load_seed_dataset

SeedRecord = dict[str, Any]


class InventoryOptimizerAgent(BaseAgent):
    """Build SKU reorder recommendations from demand, inventory, and supplier risk."""

    CATEGORY_ORDERING_COST: dict[str, float] = {
        "semiconductor": 250.0,
        "semiconductors": 250.0,
        "raw_material": 120.0,
        "chemicals & compounds": 120.0,
        "finished_goods": 100.0,
        "mechanical assemblies": 100.0,
        "packaging": 80.0,
        "fasteners & hardware": 80.0,
        "default": 150.0,
    }
    SUPPLIER_RISK_MODIFIERS: dict[str, float] = {
        "Low": 1.0,
        "Guarded": 1.1,
        "Elevated": 1.25,
        "Critical": 1.5,
    }
    URGENCY_PRIORITY: dict[str, int] = {
        "Critical": 0,
        "High": 1,
        "Medium": 2,
        "Low": 3,
        "Overstock": 4,
    }

    def __init__(self) -> None:
        super().__init__()
        self.demand_forecaster = DemandForecasterAgent()
        self.supplier_risk = SupplierRiskAgent()

    @property
    def name(self) -> str:
        return "InventoryOptimizerAgent"

    async def run(self, input_data: Mapping[str, Any]) -> dict[str, Any]:
        """Return the legacy reorder response expected by older routes."""

        sku_id = str(input_data.get("sku_id", "SKU-1001"))
        recommendation = await self.recommend_for_sku(
            sku_id=sku_id,
            demand_context=input_data.get("demand_context"),
        )
        self.logger.info("Running inventory optimization for sku_id=%s", sku_id)
        return {
            "sku_id": recommendation["sku_id"],
            "current_stock": recommendation["current_inventory"],
            "recommended_order_qty": recommendation["reorder_quantity"],
            "priority": recommendation["urgency_tier"],
            "lead_time_days": int(round(recommendation["lead_time_days_adjusted"])),
            "rationale": recommendation["explanation"],
            "status": "draft",
        }

    async def recommend_for_sku(
        self,
        sku_id: str,
        demand_context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Build the full Day 8 optimization response for one SKU."""

        dataset = load_seed_dataset()
        return await self._recommend_for_sku_from_dataset(
            dataset=dataset,
            sku_id=sku_id,
            demand_context=demand_context,
        )

    async def recommend_all(
        self,
        urgency: str | None = None,
        supplier_id: str | None = None,
    ) -> dict[str, Any]:
        """Score all SKUs and return a priority-sorted recommendation list."""

        dataset = load_seed_dataset()
        recommendations: list[dict[str, Any]] = []
        for sku in dataset["skus"]:
            recommendation = await self._recommend_for_sku_from_dataset(
                dataset=dataset,
                sku_id=str(sku["sku_id"]),
            )
            recommendations.append(recommendation)

        if urgency:
            recommendations = [item for item in recommendations if item["urgency_tier"] == urgency]
        if supplier_id:
            recommendations = [item for item in recommendations if item["primary_supplier_id"] == supplier_id]

        recommendations.sort(
            key=lambda item: (
                self.URGENCY_PRIORITY.get(str(item["urgency_tier"]), 99),
                int(item["days_until_stockout"]),
            )
        )

        generated_at = str(dataset["metadata"]["generated_at"])
        return {
            "recommendations": recommendations,
            "generated_at": generated_at,
            "total_skus": len(recommendations),
            "critical_count": sum(1 for item in recommendations if item["urgency_tier"] == "Critical"),
            "high_count": sum(1 for item in recommendations if item["urgency_tier"] == "High"),
            "overstock_count": sum(1 for item in recommendations if item["urgency_tier"] == "Overstock"),
        }

    async def _recommend_for_sku_from_dataset(
        self,
        dataset: dict[str, Any],
        sku_id: str,
        demand_context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Build one recommendation while reusing an already loaded dataset."""

        generated_at = datetime.fromisoformat(str(dataset["metadata"]["generated_at"]))
        data_warnings: list[str] = []

        sku = next((item for item in dataset["skus"] if item["sku_id"] == sku_id), None)
        if sku is None:
            raise LookupError(f"SKU '{sku_id}' was not found in the seeded dataset.")

        inventory_record = self._primary_inventory_record(dataset["inventory"], sku)
        if inventory_record is None:
            raise ValueError("Inventory record not found")

        primary_supplier = next(
            (supplier for supplier in dataset["suppliers"] if supplier["supplier_id"] == sku["primary_supplier_id"]),
            None,
        )
        if primary_supplier is None:
            raise LookupError(f"Primary supplier '{sku['primary_supplier_id']}' was not found in the seeded dataset.")

        # Day 8 reuses the Day 6 demand service so average demand and variability
        # come from the exact same seeded history that powers the forecast charts.
        demand_context = self.demand_forecaster.get_demand_context_from_dataset(dataset=dataset, sku_id=sku_id)
        history = demand_context["history"]
        history_values = [int(point["units_sold"]) for point in history[-30:]]

        # The rolling average is the baseline daily pull on inventory over the
        # last 30 days. When history is unavailable, the value safely collapses
        # to 0.0 instead of raising an exception.
        average_daily_demand = round(sum(history_values) / len(history_values), 2) if history_values else 0.0
        if demand_context is not None and demand_context.get("average_daily_demand") is not None:
            # Day 9 passes the forecaster's base demand directly into the
            # optimizer so both agents are aligned on the same demand signal.
            average_daily_demand = round(float(demand_context["average_daily_demand"]), 2)
        demand_std_dev = self._demand_std_dev(history_values)

        lead_time_days_raw = self._lead_time_days(sku=sku, warnings=data_warnings)
        unit_cost = self._unit_cost(sku=sku, warnings=data_warnings)

        # Day 8 also reuses the Day 7 supplier-risk service so the risk tier in
        # the optimizer always matches the Supplier Risk Center.
        supplier_risk = self.supplier_risk.score_supplier_from_dataset(
            dataset=dataset,
            supplier_id=str(primary_supplier["supplier_id"]),
        )
        supplier_risk_modifier = self.SUPPLIER_RISK_MODIFIERS[supplier_risk["risk_tier"]]

        # Critical SKUs target a higher service level, so they use a larger
        # Z-score and therefore hold more protection against stockouts.
        service_level_z = 2.33 if str(sku.get("status")) == "Critical" else 1.65

        # Elevated and Critical suppliers stretch inbound timing. That adjusted
        # lead time is reused in both the safety-stock and reorder-point math so
        # the recommendation reflects the real replenishment window.
        lead_time_days_adjusted = (
            round(lead_time_days_raw * supplier_risk_modifier, 2)
            if supplier_risk["risk_tier"] in {"Elevated", "Critical"}
            else float(lead_time_days_raw)
        )

        safety_stock_raw, safety_stock_method = self._safety_stock(
            history_values=history_values,
            average_daily_demand=average_daily_demand,
            demand_std_dev=demand_std_dev,
            lead_time_days_for_calculation=lead_time_days_adjusted,
            service_level_z=service_level_z,
        )

        # The raw value shows the explainable policy buffer before the explicit
        # supplier-risk inflation step is applied.
        safety_stock_adjusted = round(safety_stock_raw * supplier_risk_modifier, 2)

        # Reorder point is demand expected during lead time plus the risk-aware
        # safety buffer that protects against normal forecast error.
        reorder_point = round((average_daily_demand * lead_time_days_adjusted) + safety_stock_adjusted, 2)

        ordering_cost_used = self._ordering_cost_for_category(str(sku["category"]))

        # Holding cost is modeled as 25% of unit cost per year, which is a
        # common finance-friendly proxy for storage, capital, and shrink risk.
        holding_cost_per_unit = round(unit_cost * 0.25, 2)
        reorder_quantity = self._economic_order_quantity(
            average_daily_demand=average_daily_demand,
            ordering_cost=ordering_cost_used,
            holding_cost_per_unit=holding_cost_per_unit,
        )

        current_inventory = int(inventory_record["current_stock"])
        stockout_projection = await self._stockout_projection(
            current_inventory=current_inventory,
            average_daily_demand=average_daily_demand,
            sku_id=sku_id,
            generated_at=generated_at,
        )

        urgency_tier = self._urgency_tier(
            current_inventory=current_inventory,
            reorder_point=reorder_point,
            days_until_stockout=stockout_projection["days_until_stockout"],
            adjusted_lead_time=lead_time_days_adjusted,
        )

        # Estimated reorder cost is the PO quantity times the current unit cost.
        estimated_reorder_cost = round(reorder_quantity * unit_cost, 2)

        alternate_supplier = self._alternate_supplier(
            dataset=dataset,
            sku=sku,
            primary_supplier_risk_tier=supplier_risk["risk_tier"],
        )
        explanation = self._explanation(
            sku_name=str(sku["product_name"]),
            urgency_tier=urgency_tier,
            days_until_stockout=stockout_projection["days_until_stockout"],
            adjusted_lead_time=lead_time_days_adjusted,
            reorder_quantity=reorder_quantity,
            estimated_reorder_cost=estimated_reorder_cost,
            reorder_point=reorder_point,
            current_inventory=current_inventory,
            alternate_supplier=alternate_supplier,
        )

        if stockout_projection["warning"]:
            data_warnings.append(stockout_projection["warning"])

        return {
            "sku_id": sku_id,
            "sku_name": str(sku["product_name"]),
            "category": str(sku["category"]),
            "warehouse_region": str(inventory_record["warehouse_region"]),
            "generated_at": generated_at.isoformat(),
            "average_daily_demand": average_daily_demand,
            "demand_std_dev": demand_std_dev,
            "safety_stock_raw": round(safety_stock_raw, 2),
            "safety_stock_adjusted": safety_stock_adjusted,
            "safety_stock_method": safety_stock_method,
            "service_level_z": service_level_z,
            "lead_time_days_raw": lead_time_days_raw,
            "lead_time_days_adjusted": lead_time_days_adjusted,
            "reorder_point": reorder_point,
            "reorder_quantity": reorder_quantity,
            "ordering_cost_used": ordering_cost_used,
            "holding_cost_per_unit": holding_cost_per_unit,
            "current_inventory": current_inventory,
            "projected_stockout_date": stockout_projection["projected_stockout_date"],
            "days_until_stockout": stockout_projection["days_until_stockout"],
            "stockout_method": stockout_projection["stockout_method"],
            "urgency_tier": urgency_tier,
            "unit_cost": unit_cost,
            "estimated_reorder_cost": estimated_reorder_cost,
            "primary_supplier_id": str(primary_supplier["supplier_id"]),
            "primary_supplier_name": str(primary_supplier["name"]),
            "primary_supplier_risk_tier": str(supplier_risk["risk_tier"]),
            "supplier_risk_modifier": supplier_risk_modifier,
            "alternate_supplier": alternate_supplier,
            "explanation": explanation,
            "data_warnings": data_warnings,
        }

    def _primary_inventory_record(self, inventory: list[SeedRecord], sku: SeedRecord) -> SeedRecord | None:
        primary_region = str(sku["warehouse_region"])
        sku_records = [item for item in inventory if item["sku_id"] == sku["sku_id"]]
        return next((item for item in sku_records if item["warehouse_region"] == primary_region), None) or (
            sku_records[0] if sku_records else None
        )

    def _lead_time_days(self, sku: SeedRecord, warnings: list[str]) -> int:
        if sku.get("lead_time_days") is None:
            warnings.append("Lead time was missing; defaulted to 14 days.")
            return 14
        return int(sku["lead_time_days"])

    def _unit_cost(self, sku: SeedRecord, warnings: list[str]) -> float:
        if sku.get("unit_cost_usd") is None:
            warnings.append("Unit cost was missing; defaulted to 0.0 USD.")
            return 0.0
        return round(float(sku["unit_cost_usd"]), 2)

    def _demand_std_dev(self, history_values: list[int]) -> float | None:
        if len(history_values) < 2:
            return None
        return round(statistics.pstdev(history_values), 2)

    def _ordering_cost_for_category(self, category: str) -> float:
        normalized_category = category.strip().lower().replace("-", "_").replace(" ", "_")
        return self.CATEGORY_ORDERING_COST.get(
            normalized_category,
            self.CATEGORY_ORDERING_COST["default"],
        )

    def _safety_stock(
        self,
        history_values: list[int],
        average_daily_demand: float,
        demand_std_dev: float | None,
        lead_time_days_for_calculation: float,
        service_level_z: float,
    ) -> tuple[float, str]:
        # Preferred method:
        # safety_stock = Z * sigma_demand * sqrt(lead_time_days)
        # This converts recent day-to-day demand volatility into a protective
        # inventory buffer sized to the replenishment window.
        if len(history_values) >= 7 and demand_std_dev is not None and demand_std_dev > 0:
            safety_stock = service_level_z * demand_std_dev * math.sqrt(max(lead_time_days_for_calculation, 1.0))
            return safety_stock, "statistical"

        # Fallback method:
        # safety_stock = average_daily_demand * lead_time_days * 0.5
        # This keeps roughly half a lead-time of expected demand as a simple
        # safety buffer when variability cannot be measured reliably.
        safety_stock = average_daily_demand * max(lead_time_days_for_calculation, 1.0) * 0.5
        return safety_stock, "simple_fallback"

    def _economic_order_quantity(
        self,
        average_daily_demand: float,
        ordering_cost: float,
        holding_cost_per_unit: float,
    ) -> int:
        # Annual demand turns the daily consumption rate into a one-year view so
        # EOQ can balance ordering frequency against carrying cost.
        annual_demand = max(1.0, average_daily_demand * 365.0)

        # We guard the holding-cost denominator so missing unit costs do not
        # crash the optimizer and instead surface through data warnings.
        denominator = max(holding_cost_per_unit, 0.01)

        # EOQ = sqrt((2 * annual_demand * ordering_cost) / holding_cost_per_unit)
        # This minimizes total inventory cost under the classic replenishment
        # tradeoff: larger orders mean fewer POs, but more carrying cost.
        eoq = math.sqrt((2 * annual_demand * ordering_cost) / denominator)
        return max(1, int(round(eoq)))

    async def _stockout_projection(
        self,
        current_inventory: int,
        average_daily_demand: float,
        sku_id: str,
        generated_at: datetime,
    ) -> dict[str, Any]:
        today = generated_at.date()

        if current_inventory <= 0:
            return {
                "projected_stockout_date": today.isoformat(),
                "days_until_stockout": 0,
                "stockout_method": "already_stocked_out",
                "warning": None,
            }

        forecast_warning: str | None = None
        try:
            forecast = await self.demand_forecaster.run({"sku_id": sku_id, "horizon": "all"})
            forecast_warning = forecast.get("data_warning")
            forecast_series = forecast["horizon_30"] or forecast["horizon_90"]

            # Preferred method:
            # Walk the forecast curve day by day and subtract predicted demand
            # until the cumulative requirement is larger than current inventory.
            remaining_inventory = current_inventory
            for point in forecast_series:
                remaining_inventory -= int(point["predicted_units"])
                if remaining_inventory <= 0:
                    stockout_date = datetime.fromisoformat(str(point["date"])).date()
                    return {
                        "projected_stockout_date": stockout_date.isoformat(),
                        "days_until_stockout": max(0, (stockout_date - today).days),
                        "stockout_method": "forecast_curve",
                        "warning": forecast_warning,
                    }
        except Exception as exc:  # noqa: BLE001
            self.logger.warning("Forecast-based stockout projection failed for %s: %s", sku_id, exc)
            forecast_warning = "Forecast projection was unavailable, so a linear stockout fallback was used."

        if average_daily_demand <= 0:
            return {
                "projected_stockout_date": today.isoformat(),
                "days_until_stockout": 0,
                "stockout_method": "linear_fallback",
                "warning": forecast_warning
                or "Average daily demand was not positive; stockout used a conservative fallback.",
            }

        # Fallback method:
        # days_of_stock = current_inventory / average_daily_demand
        # projected_stockout_date = today + days_of_stock
        days_of_stock = current_inventory / average_daily_demand
        stockout_date = today + timedelta(days=days_of_stock)
        return {
            "projected_stockout_date": stockout_date.isoformat(),
            "days_until_stockout": max(0, math.floor(days_of_stock)),
            "stockout_method": "linear_fallback",
            "warning": forecast_warning,
        }

    def _urgency_tier(
        self,
        current_inventory: int,
        reorder_point: float,
        days_until_stockout: int,
        adjusted_lead_time: float,
    ) -> str:
        if current_inventory > reorder_point * 3:
            return "Overstock"
        if days_until_stockout <= adjusted_lead_time:
            return "Critical"
        if days_until_stockout <= adjusted_lead_time * 1.5:
            return "High"
        if days_until_stockout <= adjusted_lead_time * 2.5:
            return "Medium"
        return "Low"

    def _alternate_supplier(
        self,
        dataset: dict[str, Any],
        sku: SeedRecord,
        primary_supplier_risk_tier: str,
    ) -> dict[str, Any] | None:
        if primary_supplier_risk_tier != "Critical":
            return None

        # The seeded supplier master does not list a SKU-to-supplier matrix, so
        # category specialization is the closest explainable proxy for "can this
        # supplier realistically cover the same kind of part?"
        candidates = [
            supplier
            for supplier in dataset["suppliers"]
            if supplier["supplier_id"] != sku["primary_supplier_id"]
            and supplier["specialization"] == sku["category"]
        ]

        scored_candidates: list[tuple[float, dict[str, Any]]] = []
        for candidate in candidates:
            candidate_score = self.supplier_risk.score_supplier_from_dataset(
                dataset=dataset,
                supplier_id=str(candidate["supplier_id"]),
            )
            if candidate_score["risk_tier"] != "Critical":
                scored_candidates.append((candidate_score["final_score"], candidate_score))

        if not scored_candidates:
            return {
                "supplier_id": None,
                "supplier_name": None,
                "risk_tier": None,
                "note": "No viable alternate supplier found in current supplier master",
            }

        scored_candidates.sort(key=lambda item: item[0])
        best_candidate = scored_candidates[0][1]
        return {
            "supplier_id": best_candidate["supplier_id"],
            "supplier_name": best_candidate["supplier_name"],
            "risk_tier": best_candidate["risk_tier"],
            "note": "Alternate supplier identified from the current supplier master.",
        }

    def _explanation(
        self,
        sku_name: str,
        urgency_tier: str,
        days_until_stockout: int,
        adjusted_lead_time: float,
        reorder_quantity: int,
        estimated_reorder_cost: float,
        reorder_point: float,
        current_inventory: int,
        alternate_supplier: dict[str, Any] | None,
    ) -> str:
        alternate_note = ""
        if alternate_supplier and alternate_supplier.get("supplier_name"):
            alternate_note = (
                f" Alternate supplier option: {alternate_supplier['supplier_name']} "
                f"({alternate_supplier['risk_tier']})."
            )
        elif alternate_supplier and alternate_supplier.get("note"):
            alternate_note = f" {alternate_supplier['note']}."

        if urgency_tier == "Critical":
            return (
                f"SKU {sku_name} is projected to stock out in {days_until_stockout} days, which is within its "
                f"{round(adjusted_lead_time, 1)}-day supplier lead time. An immediate reorder of {reorder_quantity} "
                f"units (est. ${estimated_reorder_cost:,.2f}) is recommended.{alternate_note}"
            )
        if urgency_tier in {"High", "Medium"}:
            return (
                f"Current inventory for {sku_name} will last approximately {days_until_stockout} days against a "
                f"{round(adjusted_lead_time, 1)}-day lead time. Reordering {reorder_quantity} units now will maintain "
                f"a safety buffer and avoid a stockout. Estimated order cost: ${estimated_reorder_cost:,.2f}."
            )
        if urgency_tier == "Low":
            return (
                f"Inventory levels for {sku_name} are healthy with {days_until_stockout} days of coverage. "
                f"No immediate action required - next reorder point is {round(reorder_point, 1)} units."
            )
        return (
            f"SKU {sku_name} appears overstocked at {current_inventory} units against a reorder point of "
            f"{round(reorder_point, 1)}. Consider deferring next purchase order or redistributing stock."
        )
