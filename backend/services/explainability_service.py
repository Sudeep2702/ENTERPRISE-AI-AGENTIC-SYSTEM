"""Deterministic Day 18 explainability engine for SENTINEL decision cards."""

from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, cast

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.demand_forecaster_agent import DemandForecasterAgent
from backend.agents.inventory_optimizer_agent import InventoryOptimizerAgent
from backend.agents.supplier_risk_agent import SupplierRiskAgent
from backend.models.decision_card import DecisionCard
from backend.models.decision_workflow import AuditLogEntry, DecisionCardStatus
from backend.schemas.explainability import (
    AlternativeAction,
    AssumptionsPanel,
    DataFreshnessPanel,
    DrivingFactor,
    ExplainabilityResponse,
    FlipCondition,
    HistoricalBaseline,
    PMSummary,
)
from backend.services.llm_narrative_service import FALLBACK_NARRATIVE, LLMNarrativeService, _llm_available
from backend.services.orchestrator import OrchestratorService

logger = logging.getLogger(__name__)

CARD_ID_PATTERN = re.compile(r"^CARD-(?P<sku_id>.+)-(?P<stamp>\d{8})$")
OptimizerOutput = Mapping[str, Any]
RiskOutput = Mapping[str, Any]
ForecastOutput = Mapping[str, Any]


class ExplainabilityService:
    """Build a traceable PM explanation from existing seeded agent outputs.

    Isolation guarantee:
    - the service only reads current workflow rows and seeded agent outputs
    - it never mutates upstream decision, optimizer, forecast, or supplier data
    - all derived fields are recalculated deterministically from the current run
    """

    def __init__(self) -> None:
        self.orchestrator = OrchestratorService()
        self.inventory_optimizer = InventoryOptimizerAgent()
        self.supplier_risk = SupplierRiskAgent()
        self.demand_forecaster = DemandForecasterAgent()
        self.llm_narrative = LLMNarrativeService()

    async def explain_card(
        self,
        card_id: str,
        db: AsyncSession,
        include_llm: bool = False,
    ) -> ExplainabilityResponse:
        """Return a full deterministic explanation for one live decision card."""

        card, is_simulated = await self._fetch_card(card_id=card_id)
        if card is None:
            raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")

        dataset = self._load_dataset()
        demand_output = await self.demand_forecaster.run_from_dataset(
            dataset=dataset,
            input_data={"sku_id": card.sku_id, "horizon": "all"},
        )
        optimizer_output = await self.inventory_optimizer._recommend_for_sku_from_dataset(
            dataset=dataset,
            sku_id=card.sku_id,
            demand_context=demand_output,
        )
        risk_output = self.supplier_risk.score_supplier_from_dataset(
            dataset=dataset,
            supplier_id=str(optimizer_output["primary_supplier_id"]),
        )

        status_row = await db.scalar(
            select(DecisionCardStatus).where(DecisionCardStatus.card_id == card.card_id)
        )
        is_actionable = not is_simulated and (status_row is None or status_row.current_state == "pending")

        pm_summary = self.build_pm_summary(
            card=card,
            optimizer_output=optimizer_output,
            risk_output=risk_output,
        )
        explainability = ExplainabilityResponse(
            card_id=card.card_id,
            is_simulated=is_simulated,
            is_actionable=is_actionable,
            pm_summary=pm_summary,
            why_this_recommendation=self.build_driving_factors(
                card=card,
                optimizer_output=optimizer_output,
                risk_output=risk_output,
                forecast_output=demand_output,
            ),
            flip_conditions=self.build_flip_conditions(
                optimizer_output=optimizer_output,
                risk_output=risk_output,
            ),
            assumptions=self.build_assumptions(
                optimizer_output=optimizer_output,
                risk_output=risk_output,
            ),
            alternatives=self.build_alternatives(
                card=card,
                optimizer_output=optimizer_output,
                risk_output=risk_output,
            ),
            historical_baseline=await self.build_historical_baseline(
                card_id=card.card_id,
                sku_id=card.sku_id,
                current_optimizer_output=optimizer_output,
                current_risk_output=risk_output,
                db=db,
            ),
            data_freshness=self.build_data_freshness(
                inventory_ts=self._coerce_datetime(optimizer_output.get("generated_at")),
                supplier_ts=self._coerce_datetime(risk_output.get("generated_at")),
                forecast_ts=self._coerce_datetime(demand_output.get("generated_at")),
                risk_ts=self._coerce_datetime(risk_output.get("generated_at")),
            ),
            generated_at=datetime.now(timezone.utc),
            generation_method="rule_based",
        )

        if include_llm:
            llm_text = await self.llm_narrative.generate_narrative(explainability)
            if llm_text:
                explainability = explainability.model_copy(
                    update={
                        "pm_summary": explainability.pm_summary.model_copy(
                            update={"llm_narrative": llm_text}
                        ),
                        "generation_method": (
                            "rule_based_with_llm"
                            if _llm_available() and llm_text != FALLBACK_NARRATIVE
                            else "rule_based"
                        ),
                    }
                )

        return explainability

    def build_pm_summary(
        self,
        card: DecisionCard,
        optimizer_output: OptimizerOutput,
        risk_output: RiskOutput,
    ) -> PMSummary:
        """Build the short PM-facing summary strip for one card."""

        days_until_stockout = int(optimizer_output.get("days_until_stockout", 0) or 0)
        reorder_quantity = int(optimizer_output.get("reorder_quantity", 0) or 0)
        supplier_name = str(optimizer_output.get("primary_supplier_name") or "primary supplier")
        urgency_label = self._pm_urgency_label(str(card.operational_impact.urgency_tier))
        risk_level = self._pm_risk_level(str(card.operational_impact.urgency_tier))

        if days_until_stockout <= 0:
            verdict = "Reorder immediately to restore stock coverage now."
        else:
            verdict = f"Reorder now to avoid stockout within {days_until_stockout} days."

        return PMSummary(
            verdict=verdict,
            risk_level=risk_level,
            urgency=urgency_label,
            estimated_cost_usd=float(
                optimizer_output.get("estimated_reorder_cost")
                or card.financial_impact.estimated_reorder_cost
            ),
            recommended_action=f"Place reorder of {reorder_quantity} units via {supplier_name}",
            llm_narrative=None,
        )

    def build_driving_factors(
        self,
        card: DecisionCard,
        optimizer_output: OptimizerOutput,
        risk_output: RiskOutput,
        forecast_output: ForecastOutput,
    ) -> list[DrivingFactor]:
        """Rank the top three concrete drivers behind the recommendation."""

        risk_score = float(risk_output.get("final_score") or card.supplier_risk_score or 0.0)
        reorder_point = max(float(optimizer_output.get("reorder_point") or 1.0), 1.0)
        current_stock = float(optimizer_output.get("current_inventory") or 0.0)
        current_stock_gap = min(1.0, max(0.0, 1 - (current_stock / reorder_point)))

        trend_direction = str(forecast_output.get("trend_direction") or card.demand_trend or "stable")
        trend_weight_map: dict[str, float] = {
            "rising": 0.82,
            "stable": 0.34,
            "falling": 0.18,
        }
        trend_weight = trend_weight_map.get(trend_direction, 0.25)

        base_lead_time = max(float(optimizer_output.get("lead_time_days_raw") or 1.0), 1.0)
        effective_lead_time = max(float(optimizer_output.get("lead_time_days_adjusted") or base_lead_time), 1.0)
        extension_days = max(0.0, effective_lead_time - base_lead_time)
        lead_time_extension_weight = min(1.0, extension_days / base_lead_time)

        days_until_stockout = max(float(optimizer_output.get("days_until_stockout") or 0.0), 0.0)
        days_vs_lead_time = min(1.0, max(0.0, 1 - (days_until_stockout / effective_lead_time)))
        average_daily_demand = float(optimizer_output.get("average_daily_demand") or 0.0)

        candidates: list[tuple[float, str, str, Literal["increases_risk", "decreases_risk", "increases_cost", "neutral"]]] = [
            (
                round(risk_score / 100.0, 4),
                "Supplier risk score",
                (
                    f"Supplier risk score {risk_score:.0f} raised adjusted lead time by {extension_days:.1f} days "
                    f"({(lead_time_extension_weight * 100):.0f}% extension)"
                ),
                "increases_risk",
            ),
            (
                round(current_stock_gap, 4),
                "Inventory below reorder point",
                (
                    f"Current inventory {current_stock:.0f} units is already {(current_stock_gap * 100):.0f}% below "
                    f"reorder point of {reorder_point:.0f}"
                ),
                "increases_risk",
            ),
            (
                round(trend_weight, 4),
                "Forecast demand trend",
                (
                    f"Forecast shows {trend_direction} demand at {average_daily_demand:.1f} units/day "
                    "over the next 30 days"
                ),
                "decreases_risk" if trend_direction == "falling" else "increases_risk",
            ),
            (
                round(lead_time_extension_weight, 4),
                "Lead time extension",
                (
                    f"Supplier conditions extended effective lead time from {base_lead_time:.1f} to "
                    f"{effective_lead_time:.1f} days"
                ),
                "increases_risk",
            ),
            (
                round(days_vs_lead_time, 4),
                "Stockout proximity",
                (
                    f"Coverage is only {days_until_stockout:.0f} days against an effective lead time of "
                    f"{effective_lead_time:.1f} days"
                ),
                "increases_risk",
            ),
        ]

        ranked = sorted(candidates, key=lambda item: (-item[0], item[1]))[:3]
        return [
            DrivingFactor(
                rank=index,
                factor=factor,
                contribution_statement=statement,
                impact_direction=direction,
            )
            for index, (_, factor, statement, direction) in enumerate(ranked, start=1)
        ]

    def build_flip_conditions(
        self,
        optimizer_output: OptimizerOutput,
        risk_output: RiskOutput,
    ) -> list[FlipCondition]:
        """Derive concrete thresholds that would plausibly change the action."""

        effective_lead_time = float(optimizer_output.get("lead_time_days_adjusted") or 0.0)
        days_until_stockout = float(optimizer_output.get("days_until_stockout") or 0.0)
        average_daily_demand = float(optimizer_output.get("average_daily_demand") or 0.0)
        reorder_point = max(float(optimizer_output.get("reorder_point") or 1.0), 1.0)
        risk_score = float(risk_output.get("final_score") or 0.0)

        lead_time_threshold = round(max(1.0, days_until_stockout + 1.0), 1)
        demand_threshold = round(max(1.0, reorder_point / max(effective_lead_time, 1.0)), 1)
        supplier_threshold = round(70.0 if risk_score >= 70.0 else max(25.0, risk_score - 10.0), 1)

        return [
            FlipCondition(
                condition_statement=(
                    f"This recommendation would change if lead time drops below {lead_time_threshold} days "
                    f"(currently {effective_lead_time:.1f} days)"
                ),
                threshold_field="lead_time_days",
                threshold_value=lead_time_threshold,
                current_value=round(effective_lead_time, 1),
            ),
            FlipCondition(
                condition_statement=(
                    f"This recommendation would change if daily demand falls below {demand_threshold} units "
                    f"(currently {average_daily_demand:.1f} units)"
                ),
                threshold_field="average_daily_demand",
                threshold_value=demand_threshold,
                current_value=round(average_daily_demand, 1),
            ),
            FlipCondition(
                condition_statement=(
                    f"This recommendation would change if supplier risk score drops below {supplier_threshold} "
                    f"(currently {risk_score:.1f})"
                ),
                threshold_field="supplier_risk_score",
                threshold_value=supplier_threshold,
                current_value=round(risk_score, 1),
            ),
        ]

    def build_assumptions(
        self,
        optimizer_output: OptimizerOutput,
        risk_output: RiskOutput,
    ) -> AssumptionsPanel:
        """Surface the actual optimizer assumptions behind the recommendation."""

        service_level_z = float(optimizer_output.get("service_level_z") or 0.0)
        service_level_pct = self._service_level_pct(service_level_z)
        safety_stock_method = str(optimizer_output.get("safety_stock_method") or "simple_fallback")
        demand_std_dev = optimizer_output.get("demand_std_dev")
        base_lead_time = int(optimizer_output.get("lead_time_days_raw") or 0) or None
        effective_lead_time = int(round(float(optimizer_output.get("lead_time_days_adjusted") or 0.0))) or None
        safety_stock_adjusted = float(optimizer_output.get("safety_stock_adjusted") or 0.0)
        average_daily_demand = float(optimizer_output.get("average_daily_demand") or 0.0)
        risk_multiplier = float(optimizer_output.get("supplier_risk_modifier") or 1.0)
        risk_score = float(risk_output.get("final_score") or 0.0)
        risk_tier = str(risk_output.get("risk_tier") or optimizer_output.get("primary_supplier_risk_tier") or "Unavailable")

        if safety_stock_method == "statistical" and demand_std_dev is not None and effective_lead_time is not None:
            formula = (
                f"Safety stock = Z-score {service_level_z:.3f} × variability {float(demand_std_dev):.1f} × "
                f"√(lead time {effective_lead_time} days) = {safety_stock_adjusted:.0f} units"
            )
            normalized_method: Literal["z_score", "variance_multiplier"] = "z_score"
        else:
            variance_factor = round(max(float(optimizer_output.get("lead_time_days_adjusted") or 1.0), 1.0) * 0.5, 2)
            formula = (
                f"Safety stock = avg demand {average_daily_demand:.1f} × lead time variance {variance_factor:.2f} × 1.0 = "
                f"{safety_stock_adjusted:.0f} units"
            )
            normalized_method = "variance_multiplier"

        lead_time_reason: str | None = None
        if base_lead_time is not None and effective_lead_time is not None and effective_lead_time != base_lead_time:
            lead_time_reason = (
                f"Extended {effective_lead_time - base_lead_time} days - supplier risk tier is {risk_tier}"
            )

        risk_inflation_multiplier = risk_multiplier if risk_multiplier > 1.0 else None
        risk_inflation_reason = (
            f"Supplier risk score {risk_score:.0f} mapped to {risk_tier} tier"
            if risk_inflation_multiplier is not None
            else None
        )

        return AssumptionsPanel(
            service_level_pct=service_level_pct,
            service_level_rationale=(
                "Critical and high-exposure SKUs use the optimizer's current service-level policy."
                if service_level_pct is not None
                else "Unavailable from current run"
            ),
            safety_stock_formula_readable=formula,
            safety_stock_method_used=normalized_method,
            base_lead_time_days=base_lead_time,
            effective_lead_time_days=effective_lead_time,
            lead_time_adjustment_reason=lead_time_reason,
            forecast_method="Weighted moving average with seasonal adjustment",
            forecast_horizon_days=30,
            risk_inflation_multiplier=risk_inflation_multiplier,
            risk_inflation_reason=risk_inflation_reason,
        )

    def build_alternatives(
        self,
        card: DecisionCard,
        optimizer_output: OptimizerOutput,
        risk_output: RiskOutput,
    ) -> list[AlternativeAction]:
        """Return exactly three deterministic alternative actions for the drawer."""

        reorder_quantity = max(int(optimizer_output.get("reorder_quantity") or 0), 1)
        current_cost = float(optimizer_output.get("estimated_reorder_cost") or card.financial_impact.estimated_reorder_cost)
        current_risk_score = float(risk_output.get("final_score") or card.supplier_risk_score or 0.0)
        unit_cost = float(optimizer_output.get("unit_cost") or 0.0)
        alternate_supplier = cast(Mapping[str, Any] | None, optimizer_output.get("alternate_supplier"))
        effective_lead_time = float(optimizer_output.get("lead_time_days_adjusted") or 0.0)
        days_until_stockout = int(optimizer_output.get("days_until_stockout") or 0)
        safe_delay_days = max(0, days_until_stockout - math.ceil(effective_lead_time))

        smaller_quantity = math.ceil(reorder_quantity * 0.7)
        smaller_cost = round(smaller_quantity * unit_cost, 2) if unit_cost else round(current_cost * 0.7, 2)
        alt_smaller = self._alternative_action(
            rank=1,
            action_label=f"Place a smaller reorder of {smaller_quantity} units",
            cost_effect_usd=round(smaller_cost - current_cost, 2),
            risk_effect=0.0,
            tradeoff_statement=(
                f"Cuts immediate spend by ${abs(smaller_cost - current_cost):,.0f}, but leaves coverage tighter if demand stays at current levels."
            ),
        )

        if alternate_supplier and alternate_supplier.get("supplier_name"):
            alt_supplier_tier = str(alternate_supplier.get("risk_tier") or "Guarded")
            tier_delta = self._tier_rank(alt_supplier_tier) - self._tier_rank(str(risk_output.get("risk_tier") or "Guarded"))
            alt_switch = self._alternative_action(
                rank=2,
                action_label=f"Switch to alternate supplier {alternate_supplier['supplier_name']}",
                cost_effect_usd=round(current_cost * 0.08, 2),
                risk_effect=float(tier_delta * 10),
                tradeoff_statement=(
                    f"Reduces supplier exposure by targeting a {alt_supplier_tier} source, but may add qualification or premium onboarding cost."
                ),
            )
        else:
            alt_switch = self._alternative_action(
                rank=2,
                action_label="Expedite the current supplier order",
                cost_effect_usd=round(current_cost * 0.12, 2),
                risk_effect=-5.0,
                tradeoff_statement=(
                    "Cuts near-term stockout risk by shortening inbound time, but raises landed cost through premium freight and expediting fees."
                ),
            )

        alt_defer = self._alternative_action(
            rank=3,
            action_label=f"Defer reorder by {safe_delay_days} day{'s' if safe_delay_days != 1 else ''}",
            cost_effect_usd=0.0,
            risk_effect=float(max(5, math.ceil(effective_lead_time - safe_delay_days))),
            tradeoff_statement=(
                f"Preserves cash outlay today, but raises stockout exposure if the buffer shrinks below the {effective_lead_time:.1f}-day lead time."
            ),
        )

        return [alt_smaller, alt_switch, alt_defer]

    async def build_historical_baseline(
        self,
        card_id: str,
        sku_id: str,
        current_optimizer_output: OptimizerOutput,
        current_risk_output: RiskOutput,
        db: AsyncSession,
    ) -> HistoricalBaseline:
        """Compare current outputs against the latest prior audited card snapshot, if available."""

        current_generated_at = self._coerce_datetime(current_optimizer_output.get("generated_at")) or datetime.now(timezone.utc)
        history_rows = await db.scalars(
            select(AuditLogEntry).where(AuditLogEntry.card_id == card_id).order_by(desc(AuditLogEntry.timestamp), desc(AuditLogEntry.id))
        )

        previous_snapshot: Mapping[str, Any] | None = None
        previous_generated_at: datetime | None = None
        for entry in history_rows.all():
            try:
                payload = cast(Mapping[str, Any], json.loads(entry.card_snapshot))
            except Exception:  # noqa: BLE001
                continue
            if str(payload.get("sku_id")) != sku_id:
                continue
            generated_at = self._coerce_datetime(payload.get("generated_at"))
            if generated_at is None:
                continue
            if generated_at < current_generated_at:
                previous_snapshot = payload
                previous_generated_at = generated_at
                break

        if previous_snapshot is None or previous_generated_at is None:
            return HistoricalBaseline(
                previous_stockout_estimate_days=None,
                current_stockout_estimate_days=int(current_optimizer_output.get("days_until_stockout") or 0),
                previous_reorder_cost_usd=None,
                current_reorder_cost_usd=float(current_optimizer_output.get("estimated_reorder_cost") or 0.0),
                previous_supplier_risk_tier=None,
                current_supplier_risk_tier=str(current_risk_output.get("risk_tier") or "Unavailable from current run"),
                baseline_label="No previous run available",
            )

        previous_operational = cast(Mapping[str, Any], previous_snapshot.get("operational_impact") or {})
        previous_financial = cast(Mapping[str, Any], previous_snapshot.get("financial_impact") or {})
        return HistoricalBaseline(
            previous_stockout_estimate_days=self._coerce_int(previous_operational.get("days_until_stockout")),
            current_stockout_estimate_days=int(current_optimizer_output.get("days_until_stockout") or 0),
            previous_reorder_cost_usd=self._coerce_float(previous_financial.get("estimated_reorder_cost")),
            current_reorder_cost_usd=float(current_optimizer_output.get("estimated_reorder_cost") or 0.0),
            previous_supplier_risk_tier=cast(str | None, previous_operational.get("supplier_risk_tier")),
            current_supplier_risk_tier=str(current_risk_output.get("risk_tier") or "Unavailable from current run"),
            baseline_label=f"vs. last run {self._humanize_timedelta(current_generated_at - previous_generated_at)} ago",
        )

    def build_data_freshness(
        self,
        inventory_ts: datetime | None,
        supplier_ts: datetime | None,
        forecast_ts: datetime | None,
        risk_ts: datetime | None,
    ) -> DataFreshnessPanel:
        """Classify freshness from timestamp recency without hiding missing values."""

        timestamps = [inventory_ts, supplier_ts, forecast_ts, risk_ts]
        if any(timestamp is None for timestamp in timestamps):
            label: Literal["Fresh", "Stale", "Unavailable"] = "Unavailable"
        else:
            now = datetime.now(timezone.utc)
            stale_found = any(
                now - cast(datetime, timestamp) > timedelta(hours=24)
                for timestamp in timestamps
            )
            label = "Stale" if stale_found else "Fresh"

        return DataFreshnessPanel(
            inventory_last_updated=inventory_ts,
            supplier_last_updated=supplier_ts,
            forecast_last_run=forecast_ts,
            risk_score_last_computed=risk_ts,
            overall_freshness_label=label,
        )

    async def _fetch_card(self, card_id: str) -> tuple[DecisionCard | None, bool]:
        """Resolve a live card first, with a safe placeholder for future simulated-card support."""

        live_card = await self._fetch_live_card_or_none(card_id)
        if live_card is not None:
            return live_card, False

        simulated_card = await self._fetch_simulated_card_or_none(card_id)
        if simulated_card is not None:
            return simulated_card, True

        return None, False

    async def _fetch_live_card_or_none(self, card_id: str) -> DecisionCard | None:
        """Load a live Day 9 card from cache first, then from on-demand orchestration."""

        cached_result = self.orchestrator.get_cached()
        if cached_result is not None:
            for card in cached_result.cards:
                if card.card_id == card_id:
                    return DecisionCard.model_validate(card)

        sku_id = self._sku_id_from_card_id(card_id)
        if sku_id is None:
            return None

        decision_card = await self.orchestrator.get_decision_card_for_sku(sku_id=sku_id)
        if decision_card is None or decision_card.card_id != card_id:
            return None
        return DecisionCard.model_validate(decision_card)

    async def _fetch_simulated_card_or_none(self, card_id: str) -> DecisionCard | None:
        """Resolve a simulation-compatible alias without requiring a Day 17 store.

        The current repo snapshot does not yet include the persisted Day 17
        simulation backend. To keep the explainability contract future-ready
        without inventing database state, we support ``SIMCARD-{live_card_id}``
        aliases and explain them as read-only simulated cards.
        """

        if not card_id.startswith("SIMCARD-"):
            return None

        source_card_id = card_id.removeprefix("SIMCARD-")
        live_card = await self._fetch_live_card_or_none(source_card_id)
        if live_card is None:
            return None

        return live_card.model_copy(update={"card_id": card_id, "status": "pending"})

    def _load_dataset(self) -> dict[str, Any]:
        """Load the seeded dataset lazily so every explanation uses current repo truth."""

        from backend.mock_data import load_seed_dataset

        return load_seed_dataset()

    def _sku_id_from_card_id(self, card_id: str) -> str | None:
        """Parse the stable Day 9 card identifier back to its SKU identifier."""

        match = CARD_ID_PATTERN.match(card_id)
        if match is None:
            return None
        return str(match.group("sku_id"))

    def _pm_urgency_label(self, urgency_tier: str) -> Literal["Immediate", "Soon", "Planned", "OK"]:
        """Map current urgency tier into a PM-readable urgency label."""

        mapping: dict[str, Literal["Immediate", "Soon", "Planned", "OK"]] = {
            "Critical": "Immediate",
            "High": "Soon",
            "Medium": "Planned",
            "Low": "OK",
            "Overstock": "OK",
        }
        return mapping.get(urgency_tier, "Planned")

    def _pm_risk_level(self, urgency_tier: str) -> Literal["Low", "Medium", "High", "Critical"]:
        """Map current urgency tier into a PM-facing risk level."""

        mapping: dict[str, Literal["Low", "Medium", "High", "Critical"]] = {
            "Critical": "Critical",
            "High": "High",
            "Medium": "Medium",
            "Low": "Low",
            "Overstock": "Low",
        }
        return mapping.get(urgency_tier, "Medium")

    def _service_level_pct(self, z_score: float) -> float | None:
        """Approximate service level percentage from the optimizer's Z-score."""

        if z_score <= 0:
            return None
        if z_score >= 2.3:
            return 99.0
        if z_score >= 1.64:
            return 95.0
        if z_score >= 1.28:
            return 90.0
        return 85.0

    def _tier_rank(self, tier: str) -> int:
        """Return an ordered risk-tier rank for deterministic comparisons."""

        ordering = {"Critical": 3, "Elevated": 2, "Guarded": 1, "Low": 0}
        return ordering.get(tier, 1)

    def _alternative_action(
        self,
        rank: int,
        action_label: str,
        cost_effect_usd: float,
        risk_effect: float,
        tradeoff_statement: str,
    ) -> AlternativeAction:
        """Build one deterministic alternative row with its visual label."""

        if cost_effect_usd < 0 and risk_effect >= 0:
            visual_label: Literal["Lower cost", "Lower risk", "Balanced"] = "Lower cost"
        elif risk_effect < 0 and cost_effect_usd >= 0:
            visual_label = "Lower risk"
        else:
            visual_label = "Balanced"

        return AlternativeAction(
            rank=rank,
            action_label=action_label,
            cost_effect_usd=round(cost_effect_usd, 2),
            risk_effect=round(risk_effect, 2),
            visual_label=visual_label,
            tradeoff_statement=tradeoff_statement,
        )

    def _coerce_datetime(self, value: object) -> datetime | None:
        """Normalize strings and datetimes into timezone-aware UTC values."""

        if value is None:
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value)
            except ValueError:
                return None
            return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
        return None

    def _coerce_float(self, value: object) -> float | None:
        """Best-effort float coercion for optional JSON snapshot values."""

        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _coerce_int(self, value: object) -> int | None:
        """Best-effort integer coercion for optional JSON snapshot values."""

        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _humanize_timedelta(self, value: timedelta) -> str:
        """Render a compact human-readable delta for the baseline label."""

        total_seconds = max(int(value.total_seconds()), 0)
        hours = total_seconds // 3600
        if hours < 1:
            minutes = max(total_seconds // 60, 1)
            return f"{minutes} minute{'s' if minutes != 1 else ''}"
        if hours < 24:
            return f"{hours} hour{'s' if hours != 1 else ''}"
        days = max(hours // 24, 1)
        return f"{days} day{'s' if days != 1 else ''}"
