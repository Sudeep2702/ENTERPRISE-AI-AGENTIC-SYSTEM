"""Rule-based Day 9 orchestrator for SENTINEL decision cards."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from backend.agents.demand_forecaster_agent import DemandForecasterAgent
from backend.agents.inventory_optimizer_agent import InventoryOptimizerAgent
from backend.agents.supplier_risk_agent import SupplierRiskAgent
from backend.mock_data import load_seed_dataset
from backend.models.decision_card import (
    AlternativeAction,
    DecisionCard,
    FinancialImpact,
    OperationalImpact,
    OrchestratorResult,
)
from backend.models.supplier_risk import SupplierRiskReason

_CACHE: dict[str, OrchestratorResult] = {}


class OrchestratorService:
    """Combine agent outputs into prioritized decision cards.

    The Day 9 orchestrator does not invent any new scoring model. Instead, it
    consumes the existing Day 6, Day 7, and Day 8 agent outputs, converts them
    into normalized signals, and then applies deterministic business rules that
    a PM can trace from input to final recommendation.
    """

    DEMAND_SIGNAL_MAP: dict[str, int] = {"rising": 80, "stable": 40, "falling": 20}
    INVENTORY_SIGNAL_MAP: dict[str, int] = {
        "Critical": 100,
        "High": 75,
        "Medium": 45,
        "Low": 15,
        "Overstock": 5,
    }
    SUPPLIER_SIGNAL_MAP: dict[str, int] = {
        "Critical": 100,
        "Elevated": 72,
        "Guarded": 42,
        "Low": 15,
    }
    PRIORITY_THRESHOLD: float = 40.0
    MAX_CARDS: int = 5

    def __init__(self) -> None:
        self.demand_forecaster = DemandForecasterAgent()
        self.inventory_optimizer = InventoryOptimizerAgent()
        self.supplier_risk = SupplierRiskAgent()

    async def run(self, sku_ids: list[str] | None = None) -> OrchestratorResult:
        """Run a fresh orchestrator pass and update the in-memory cache."""

        result = await self._run_internal(sku_ids=sku_ids, update_cache=True)
        return result

    def get_cached(self) -> OrchestratorResult | None:
        """Return the most recent cached orchestrator result, if one exists."""

        cached_result = _CACHE.get("latest")
        if cached_result is None:
            return None

        # We return a copy so callers cannot mutate the cached object in place.
        return cached_result.model_copy(update={"cache_hit": True}, deep=True)

    def invalidate_cache(self) -> None:
        """Clear the in-memory orchestrator cache."""

        _CACHE.clear()

    async def get_decision_card_for_sku(self, sku_id: str) -> DecisionCard | None:
        """Run the pipeline for one SKU without updating global cache."""

        result = await self._run_internal(sku_ids=[sku_id], update_cache=False)
        if not result.cards:
            return None
        return result.cards[0]

    async def _run_internal(
        self,
        sku_ids: list[str] | None,
        update_cache: bool,
    ) -> OrchestratorResult:
        """Evaluate one orchestrator workload from start to finish."""

        dataset = load_seed_dataset()
        generated_at = datetime.fromisoformat(str(dataset["metadata"]["generated_at"])).isoformat()
        run_id = self._run_id(generated_at=generated_at)
        sku_records = self._target_skus(dataset=dataset, sku_ids=sku_ids)

        evaluated_skus: list[dict[str, Any]] = []
        for sku in sku_records:
            evaluated_skus.append(await self._evaluate_sku(dataset=dataset, sku=sku))

        eligible_skus = [item for item in evaluated_skus if item["priority_score"] >= self.PRIORITY_THRESHOLD]
        eligible_skus.sort(
            key=lambda item: (
                item["priority_score"],
                item["confidence_score"],
                -item["inventory_context"].get("days_until_stockout", 9_999) if item["inventory_context"] else -9_999,
            ),
            reverse=True,
        )

        cards = [item["decision_card"] for item in eligible_skus[: self.MAX_CARDS] if item["decision_card"] is not None]
        result = OrchestratorResult(
            run_id=run_id,
            generated_at=generated_at,
            total_skus_evaluated=len(sku_records),
            eligible_skus=len(eligible_skus),
            cards=cards,
            skus_with_warnings=sum(1 for item in evaluated_skus if item["warnings"]),
            cache_hit=False,
        )

        if update_cache:
            _CACHE["latest"] = result.model_copy(deep=True)

        return result

    async def _evaluate_sku(self, dataset: dict[str, Any], sku: dict[str, Any]) -> dict[str, Any]:
        """Run demand, inventory, and supplier risk in smart sequence for one SKU."""

        sku_id = str(sku["sku_id"])
        generated_at = datetime.fromisoformat(str(dataset["metadata"]["generated_at"])).isoformat()
        warnings: list[str] = []
        agent_data_warnings: list[str] = []
        agents_used: list[str] = []

        demand_context: dict[str, Any] | None = None
        inventory_context: dict[str, Any] | None = None
        risk_context: dict[str, Any] | None = None

        demand_partial = False
        inventory_partial = False
        risk_partial = False

        try:
            demand_result = await self.demand_forecaster.run_from_dataset(
                dataset=dataset,
                input_data={"sku_id": sku_id, "horizon": "all"},
            )
            demand_context = {
                "average_daily_demand": float(demand_result["average_daily_demand"]),
                "trend_direction": str(demand_result["trend_direction"]),
                "confidence_score": float(demand_result["confidence_score"]),
                "risk_event_adjustment": float(demand_result["risk_event_adjustment"]),
            }
            agents_used.append(self.demand_forecaster.name)

            # Any Day 6 data warning means the demand signal exists, but it is
            # only partially complete and should reduce orchestrator confidence.
            if demand_result.get("data_warning"):
                demand_partial = True
                warning = str(demand_result["data_warning"])
                warnings.append(f"Demand forecaster warning for {sku_id}: {warning}")
                agent_data_warnings.append(warning)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Demand forecaster failed for {sku_id}: {exc}")

        try:
            inventory_result = await self.inventory_optimizer._recommend_for_sku_from_dataset(
                dataset=dataset,
                sku_id=sku_id,
                demand_context=demand_context,
            )
            inventory_context = inventory_result
            agents_used.append(self.inventory_optimizer.name)

            if inventory_result.get("data_warnings"):
                inventory_partial = True
                for warning in inventory_result["data_warnings"]:
                    warnings.append(f"Inventory optimizer warning for {sku_id}: {warning}")
                    agent_data_warnings.append(str(warning))
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Inventory optimizer failed for {sku_id}: {exc}")

        primary_supplier_id = (
            str(inventory_context["primary_supplier_id"])
            if inventory_context is not None
            else str(sku["primary_supplier_id"])
        )

        try:
            risk_result = self.supplier_risk.score_supplier_from_dataset(
                dataset=dataset,
                supplier_id=primary_supplier_id,
            )
            risk_context = risk_result
            agents_used.append(self.supplier_risk.name)

            if risk_result.get("data_warning"):
                risk_partial = True
                warning = str(risk_result["data_warning"])
                warnings.append(f"Supplier risk warning for {sku_id}: {warning}")
                agent_data_warnings.append(warning)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Supplier risk failed for {sku_id}: {exc}")

        demand_signal = self._demand_signal(demand_context=demand_context)
        inventory_signal = self._inventory_signal(inventory_context=inventory_context)
        supplier_signal = self._supplier_signal(risk_context=risk_context)

        # Weighted priority score:
        # inventory drives half the score because stockout timing is the most
        # direct operational risk, supplier risk contributes 30%, and demand
        # trend contributes 20% as an early pressure indicator.
        priority_score = round(
            (inventory_signal * 0.50) + (supplier_signal * 0.30) + (demand_signal * 0.20),
            1,
        )

        confidence_score = self._confidence_score(
            demand_signal=demand_signal,
            inventory_signal=inventory_signal,
            supplier_signal=supplier_signal,
            demand_partial=demand_partial or demand_context is None,
            inventory_partial=inventory_partial or inventory_context is None,
            risk_partial=risk_partial or risk_context is None,
            data_warning_count=len(agent_data_warnings),
        )

        decision_card = None
        if priority_score >= self.PRIORITY_THRESHOLD:
            decision_card = self._build_decision_card(
                dataset=dataset,
                sku=sku,
                generated_at=generated_at,
                priority_score=priority_score,
                confidence_score=confidence_score,
                demand_context=demand_context,
                inventory_context=inventory_context,
                risk_context=risk_context,
                agents_used=agents_used,
                warnings=warnings,
            )

        return {
            "sku_id": sku_id,
            "priority_score": priority_score,
            "confidence_score": confidence_score,
            "decision_card": decision_card,
            "warnings": warnings,
            "inventory_context": inventory_context or {},
        }

    def _target_skus(self, dataset: dict[str, Any], sku_ids: list[str] | None) -> list[dict[str, Any]]:
        """Return the specific SKU records requested for this run."""

        all_skus = {str(sku["sku_id"]): sku for sku in dataset["skus"]}
        if sku_ids is None:
            return list(all_skus.values())

        missing_skus = [sku_id for sku_id in sku_ids if sku_id not in all_skus]
        if missing_skus:
            raise LookupError(f"SKU '{missing_skus[0]}' was not found in the seeded dataset.")

        return [all_skus[sku_id] for sku_id in sku_ids]

    def _run_id(self, generated_at: str) -> str:
        """Build a deterministic run identifier from the seeded timestamp."""

        timestamp = datetime.fromisoformat(generated_at)
        return f"RUN-{timestamp.strftime('%Y%m%d-%H%M%S')}"

    def _card_id(self, sku_id: str, generated_at: str) -> str:
        """Build a deterministic decision-card identifier."""

        timestamp = datetime.fromisoformat(generated_at)
        return f"CARD-{sku_id}-{timestamp.strftime('%Y%m%d')}"

    def _demand_signal(self, demand_context: dict[str, Any] | None) -> int:
        """Normalize the Day 6 demand trend into a 0-100 signal."""

        if demand_context is None:
            return 50
        return self.DEMAND_SIGNAL_MAP.get(str(demand_context["trend_direction"]), 50)

    def _inventory_signal(self, inventory_context: dict[str, Any] | None) -> int:
        """Normalize the Day 8 urgency tier into a 0-100 signal."""

        if inventory_context is None:
            return 50
        return self.INVENTORY_SIGNAL_MAP.get(str(inventory_context["urgency_tier"]), 50)

    def _supplier_signal(self, risk_context: dict[str, Any] | None) -> int:
        """Normalize the Day 7 supplier risk tier into a 0-100 signal."""

        if risk_context is None:
            return 50
        return self.SUPPLIER_SIGNAL_MAP.get(str(risk_context["risk_tier"]), 50)

    def _confidence_score(
        self,
        demand_signal: int,
        inventory_signal: int,
        supplier_signal: int,
        demand_partial: bool,
        inventory_partial: bool,
        risk_partial: bool,
        data_warning_count: int,
    ) -> float:
        """Calculate rule-based confidence from completeness and signal agreement."""

        confidence = 1.0

        # Availability penalties reflect how central each agent is to the final
        # card. Inventory has the largest penalty because it drives urgency and
        # recommended action most directly.
        if demand_partial:
            confidence -= 0.20
        if inventory_partial:
            confidence -= 0.25
        if risk_partial:
            confidence -= 0.15

        signals = [demand_signal, inventory_signal, supplier_signal]
        all_high = all(signal >= 70 for signal in signals)
        all_low = all(signal <= 30 for signal in signals)
        has_high = any(signal >= 70 for signal in signals)
        has_low = any(signal <= 30 for signal in signals)

        # Agreement bonus:
        # if all signals independently point high risk or all point low risk,
        # we trust the card slightly more because the evidence is aligned.
        if all_high or all_low:
            confidence += 0.05
        # Conflict penalty:
        # a mix of strong high and strong low signals means the signals disagree,
        # so the orchestrator should present the card with less confidence.
        elif has_high and has_low:
            confidence -= 0.08

        # Each explicit upstream data warning slightly reduces confidence, even
        # if the agent still returned a usable result.
        confidence -= data_warning_count * 0.03
        return round(min(0.95, max(0.10, confidence)), 2)

    def _build_decision_card(
        self,
        dataset: dict[str, Any],
        sku: dict[str, Any],
        generated_at: str,
        priority_score: float,
        confidence_score: float,
        demand_context: dict[str, Any] | None,
        inventory_context: dict[str, Any] | None,
        risk_context: dict[str, Any] | None,
        agents_used: list[str],
        warnings: list[str],
    ) -> DecisionCard:
        """Build one decision card from the combined agent contexts."""

        sku_name = str(sku["product_name"])
        supplier_name = self._supplier_name(
            dataset=dataset,
            inventory_context=inventory_context,
            risk_context=risk_context,
            sku=sku,
        )

        urgency_tier = str(inventory_context["urgency_tier"]) if inventory_context is not None else "Unknown"
        supplier_risk_tier = str(risk_context["risk_tier"]) if risk_context is not None else "Unknown"
        days_until_stockout = int(inventory_context["days_until_stockout"]) if inventory_context is not None else 0
        reorder_quantity = int(inventory_context["reorder_quantity"]) if inventory_context is not None else 0
        lead_time_days_adjusted = (
            float(inventory_context["lead_time_days_adjusted"]) if inventory_context is not None else float(sku["lead_time_days"])
        )
        average_daily_demand = (
            float(demand_context["average_daily_demand"])
            if demand_context is not None
            else float(inventory_context["average_daily_demand"]) if inventory_context is not None else 0.0
        )
        unit_cost = float(inventory_context["unit_cost"]) if inventory_context is not None else float(sku.get("unit_cost_usd") or 0.0)
        estimated_reorder_cost = float(inventory_context["estimated_reorder_cost"]) if inventory_context is not None else 0.0

        issue = self._issue_string(
            sku_name=sku_name,
            supplier_name=supplier_name,
            urgency_tier=urgency_tier,
            supplier_risk_tier=supplier_risk_tier,
            days_until_stockout=days_until_stockout,
            lead_time_days_adjusted=lead_time_days_adjusted,
            reorder_quantity=reorder_quantity,
            demand_trend=str(demand_context["trend_direction"]) if demand_context is not None else "stable",
        )

        recommended_action = self._recommended_action(
            urgency_tier=urgency_tier,
            supplier_risk_tier=supplier_risk_tier,
            inventory_context=inventory_context,
        )

        financial_impact = FinancialImpact(
            estimated_revenue_at_risk=round(
                self._estimated_revenue_at_risk(
                    average_daily_demand=average_daily_demand,
                    unit_cost=unit_cost,
                    days_until_stockout=days_until_stockout,
                    lead_time_days_adjusted=lead_time_days_adjusted,
                ),
                2,
            ),
            estimated_reorder_cost=round(estimated_reorder_cost, 2),
            currency="USD",
        )

        operational_impact = OperationalImpact(
            days_until_stockout=days_until_stockout,
            affected_sku_count=1,
            urgency_tier=urgency_tier,
            supplier_risk_tier=supplier_risk_tier,
            lead_time_days_adjusted=round(lead_time_days_adjusted, 2),
        )

        alternatives = self._alternatives(
            demand_context=demand_context,
            inventory_context=inventory_context,
            risk_context=risk_context,
        )

        return DecisionCard(
            card_id=self._card_id(sku_id=str(sku["sku_id"]), generated_at=generated_at),
            generated_at=generated_at,
            status="pending",
            sku_id=str(sku["sku_id"]),
            sku_name=sku_name,
            issue=issue,
            priority_score=priority_score,
            confidence_score=confidence_score,
            recommended_action=recommended_action,
            recommendation_detail=(
                str(inventory_context["explanation"])
                if inventory_context is not None
                else "Inventory optimizer context was unavailable; review upstream warnings before acting."
            ),
            financial_impact=financial_impact,
            operational_impact=operational_impact,
            alternatives=alternatives,
            demand_trend=str(demand_context["trend_direction"]) if demand_context is not None else "unknown",
            supplier_risk_score=round(float(risk_context["final_score"]), 1) if risk_context is not None else 0.0,
            top_supplier_reasons=[
                SupplierRiskReason.model_validate(reason) for reason in (risk_context["top_reasons"] if risk_context is not None else [])
            ],
            forecast_confidence=round(float(demand_context["confidence_score"]), 2) if demand_context is not None else 0.0,
            agents_used=agents_used,
            warnings=warnings,
        )

    def _supplier_name(
        self,
        dataset: dict[str, Any],
        inventory_context: dict[str, Any] | None,
        risk_context: dict[str, Any] | None,
        sku: dict[str, Any],
    ) -> str:
        """Resolve the most reliable supplier name available for the issue text."""

        if risk_context is not None:
            return str(risk_context["supplier_name"])
        if inventory_context is not None:
            return str(inventory_context["primary_supplier_name"])

        supplier = next(
            (item for item in dataset["suppliers"] if str(item["supplier_id"]) == str(sku["primary_supplier_id"])),
            None,
        )
        return str(supplier["name"]) if supplier is not None else "Unknown Supplier"

    def _issue_string(
        self,
        sku_name: str,
        supplier_name: str,
        urgency_tier: str,
        supplier_risk_tier: str,
        days_until_stockout: int,
        lead_time_days_adjusted: float,
        reorder_quantity: int,
        demand_trend: str,
    ) -> str:
        """Generate a deterministic plain-English issue summary."""

        if urgency_tier == "Critical" and supplier_risk_tier == "Critical":
            return (
                f"{sku_name} faces imminent stockout in {days_until_stockout} days while primary supplier "
                f"{supplier_name} is rated Critical risk. Immediate intervention required."
            )
        if urgency_tier == "Critical":
            return (
                f"{sku_name} is projected to stock out in {days_until_stockout} days, within its "
                f"{round(lead_time_days_adjusted, 1)}-day replenishment window. Urgent reorder recommended."
            )
        if urgency_tier == "High" and demand_trend == "rising":
            return (
                f"Rising demand for {sku_name} is accelerating inventory depletion. Stock will last "
                f"{days_until_stockout} days - reorder soon to avoid a High-urgency shortage."
            )
        if urgency_tier == "Medium":
            return (
                f"{sku_name} inventory is tightening with {days_until_stockout} days of coverage remaining. "
                f"A reorder of {reorder_quantity} units is advised within the next 2 weeks."
            )
        return (
            f"{sku_name} has been flagged by the supply chain risk engine. "
            f"Review recommended action and alternatives below."
        )

    def _recommended_action(
        self,
        urgency_tier: str,
        supplier_risk_tier: str,
        inventory_context: dict[str, Any] | None,
    ) -> str:
        """Generate the short imperative headline for the card."""

        alternate_supplier = inventory_context.get("alternate_supplier") if inventory_context is not None else None
        if urgency_tier == "Critical" and supplier_risk_tier == "Critical" and alternate_supplier:
            return "Switch Supplier and Reorder"
        if urgency_tier == "Critical":
            return "Reorder Now"
        if urgency_tier == "High":
            return "Reorder Soon"
        if urgency_tier == "Medium":
            return "Plan Reorder"
        return "Review and Monitor"

    def _estimated_revenue_at_risk(
        self,
        average_daily_demand: float,
        unit_cost: float,
        days_until_stockout: int,
        lead_time_days_adjusted: float,
    ) -> float:
        """Estimate revenue exposure from the near-term stockout window.

        The rule only counts revenue at risk when the stockout is projected to
        happen before replenishment can realistically arrive. Otherwise the
        estimated exposure is set to 0.0 for this v1 decision card.
        """

        if days_until_stockout <= lead_time_days_adjusted:
            return average_daily_demand * unit_cost * days_until_stockout
        return 0.0

    def _alternatives(
        self,
        demand_context: dict[str, Any] | None,
        inventory_context: dict[str, Any] | None,
        risk_context: dict[str, Any] | None,
    ) -> list[AlternativeAction]:
        """Select exactly two alternatives from the Day 9 rule-based pool."""

        urgency_tier = str(inventory_context["urgency_tier"]) if inventory_context is not None else "Unknown"
        demand_trend = str(demand_context["trend_direction"]) if demand_context is not None else "unknown"
        supplier_risk_tier = str(risk_context["risk_tier"]) if risk_context is not None else "Unknown"
        alternate_supplier = inventory_context.get("alternate_supplier") if inventory_context is not None else None

        scored_options: list[tuple[int, str, dict[str, str]]] = []

        # The seed data does not yet have a purchase-order master, so the
        # "no active PO flag" condition is treated as true whenever urgency is
        # already high enough to justify an expedite discussion.
        if urgency_tier in {"Critical", "High"}:
            scored_options.append(
                (
                    100 if urgency_tier == "Critical" else 80,
                    "ALT_EXPEDITE",
                    {
                        "title": "Expedite Existing Order",
                        "description": "Contact supplier to expedite any in-transit shipments and reduce lead time where possible.",
                        "trade_off": "Reduces stockout risk but may incur premium freight costs.",
                    },
                )
            )

        if (
            supplier_risk_tier == "Critical"
            and alternate_supplier
            and alternate_supplier.get("supplier_name")
        ):
            scored_options.append(
                (
                    95,
                    "ALT_ALTERNATE_SUPPLIER",
                    {
                        "title": "Switch to Alternate Supplier",
                        "description": (
                            f"Route reorder to {alternate_supplier['supplier_name']} "
                            f"(risk tier: {alternate_supplier['risk_tier']}) to bypass primary supplier risk."
                        ),
                        "trade_off": "Mitigates supplier risk but may require qualification steps.",
                    },
                )
            )

        if demand_trend == "rising":
            scored_options.append(
                (
                    70,
                    "ALT_REDUCE_DEMAND",
                    {
                        "title": "Defer Non-Critical Orders",
                        "description": (
                            "Temporarily restrict allocation of this SKU to non-critical production runs "
                            "to extend coverage window."
                        ),
                        "trade_off": "Extends runway by an estimated 20% but may delay fulfilment.",
                    },
                )
            )

        if (
            inventory_context is not None
            and float(inventory_context["supplier_risk_modifier"]) > 1.0
            and float(inventory_context["safety_stock_adjusted"]) > float(inventory_context["safety_stock_raw"])
        ):
            scored_options.append(
                (
                    60,
                    "ALT_SAFETY_STOCK_REVIEW",
                    {
                        "title": "Increase Safety Stock Target",
                        "description": (
                            "Revise safety stock policy for this SKU upward to absorb supplier variability "
                            "more reliably going forward."
                        ),
                        "trade_off": "Reduces future risk but increases holding cost.",
                    },
                )
            )

        if urgency_tier in {"Medium", "Low"}:
            scored_options.append(
                (
                    40,
                    "ALT_MONITOR",
                    {
                        "title": "Monitor and Reassess",
                        "description": "No immediate action required. Set a 7-day review trigger if conditions worsen.",
                        "trade_off": "Low effort but leaves limited response window if risk escalates.",
                    },
                )
            )

        scored_options.sort(key=lambda item: (-item[0], item[1]))
        unique_options: list[dict[str, str]] = []
        used_codes: set[str] = set()

        for _, code, option in scored_options:
            if code in used_codes:
                continue
            used_codes.add(code)
            unique_options.append(option)
            if len(unique_options) == 2:
                break

        # The Day 9 spec requires exactly two alternatives. If the SKU does not
        # trigger enough explicit alternatives, we pad the list with monitoring.
        while len(unique_options) < 2:
            unique_options.append(
                {
                    "title": "Monitor and Reassess",
                    "description": "No immediate action required. Set a 7-day review trigger if conditions worsen.",
                    "trade_off": "Low effort but leaves limited response window if risk escalates.",
                }
            )

        return [
            AlternativeAction(action_id=f"alt_{index}", **option)
            for index, option in enumerate(unique_options[:2], start=1)
        ]
