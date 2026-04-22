"""Deterministic weighted-moving-average demand forecasting for SENTINEL."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any, Literal

from backend.agents.base_agent import BaseAgent
from backend.mock_data import load_seed_dataset

DemandHistoryPoint = dict[str, int | float | str]
SeedRecord = dict[str, Any]
ForecastHorizon = Literal["7", "30", "90", "all"]


class DemandForecasterAgent(BaseAgent):
    """Forecast future SKU demand from seeded operational activity.

    This v1 agent intentionally uses readable arithmetic instead of a heavy
    statistical library. The goal is to make each planning step explainable to
    product and operations stakeholders during the MVP phase.
    """

    SEASONALITY: dict[int, float] = {
        1: 0.85,
        2: 0.88,
        3: 0.94,
        4: 1.0,
        5: 1.03,
        6: 1.05,
        7: 1.01,
        8: 0.98,
        9: 1.04,
        10: 1.11,
        11: 1.2,
        12: 1.35,
    }
    WEEKDAY_MULTIPLIER: dict[int, float] = {
        0: 1.02,
        1: 1.0,
        2: 1.01,
        3: 0.99,
        4: 1.05,
        5: 0.93,
        6: 0.9,
    }
    CONFIDENCE_BASE: dict[int, float] = {7: 0.85, 30: 0.72, 90: 0.58}
    BAND_BY_HORIZON: dict[int, float] = {7: 0.10, 30: 0.18, 90: 0.28}

    @property
    def name(self) -> str:
        return "DemandForecasterAgent"

    async def run(self, input_data: Mapping[str, Any]) -> dict[str, Any]:
        """Return a deterministic forecast envelope for one SKU.

        Inputs:
        - sku_id: target SKU
        - horizon or horizon_days: 7, 30, 90, or all
        """

        dataset = load_seed_dataset()
        return await self.run_from_dataset(dataset=dataset, input_data=input_data)

    async def run_from_dataset(
        self,
        dataset: dict[str, Any],
        input_data: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Run the Day 6 forecasting logic against an already loaded dataset.

        The orchestrator evaluates many SKUs in one pass, so reusing a single
        dataset load keeps the workflow deterministic and avoids repeated file
        reads without changing the underlying forecasting rules.
        """

        sku_id = str(input_data.get("sku_id", "SKU-1001"))
        requested_horizon = self._parse_horizon(input_data)
        demand_context = self.get_demand_context_from_dataset(dataset=dataset, sku_id=sku_id)
        supplier_id = demand_context["supplier_id"]
        generated_at = demand_context["generated_at"]
        history = demand_context["history"]

        # We compare the two most recent 7-day windows so the trend label reflects
        # whether demand is heating up, flattening out, or easing off right now.
        recent_window = [int(point["units_sold"]) for point in history[-7:]]
        prior_window = [int(point["units_sold"]) for point in history[-14:-7]]
        recent_wma = self._weighted_moving_average(recent_window)
        prior_wma = self._weighted_moving_average(prior_window)
        base_daily_demand = self._weighted_moving_average(
            [int(point["units_sold"]) for point in history[-14:]]
        )
        trend_direction = self._determine_trend(recent_wma=recent_wma, prior_wma=prior_wma)

        risk_multiplier, risk_event_id = self._active_risk_adjustment(
            sku_id=sku_id,
            supplier_id=supplier_id,
            risk_events=dataset["risk_events"],
        )

        full_horizons = {
            7: self._build_horizon(
                base_daily_demand=base_daily_demand,
                start_date=generated_at.date(),
                horizon_days=7,
                band_width=self.BAND_BY_HORIZON[7],
                risk_multiplier=risk_multiplier,
            ),
            30: self._build_horizon(
                base_daily_demand=base_daily_demand,
                start_date=generated_at.date(),
                horizon_days=30,
                band_width=self.BAND_BY_HORIZON[30],
                risk_multiplier=risk_multiplier,
            ),
            90: self._build_horizon(
                base_daily_demand=base_daily_demand,
                start_date=generated_at.date(),
                horizon_days=90,
                band_width=self.BAND_BY_HORIZON[90],
                risk_multiplier=risk_multiplier,
            ),
        }

        horizons_for_response = self._select_horizons(
            requested_horizon=requested_horizon,
            full_horizons=full_horizons,
        )

        data_warning: str | None = None
        confidence_score = self._confidence_for_horizon(
            requested_horizon=requested_horizon,
            risk_multiplier=risk_multiplier,
        )
        if len(history) < 7:
            data_warning = "Fewer than 7 days of demand history were available; forecast confidence was reduced."
            confidence_score = 0.40

        self.logger.info(
            "Generated forecast for sku_id=%s requested_horizon=%s trend=%s risk_multiplier=%.2f",
            sku_id,
            requested_horizon,
            trend_direction,
            risk_multiplier,
        )

        return {
            "sku_id": sku_id,
            "generated_at": generated_at.isoformat(),
            # This is the Day 9 demand context that downstream services, such as
            # the orchestrator and inventory optimizer, can reuse directly.
            "average_daily_demand": round(base_daily_demand, 2),
            "trend_direction": trend_direction,
            "confidence_score": round(confidence_score, 2),
            "seasonality_applied": True,
            "risk_event_adjustment": round(risk_multiplier, 2),
            "risk_event_id": risk_event_id,
            "horizon_7": horizons_for_response[7],
            "horizon_30": horizons_for_response[30],
            "horizon_90": horizons_for_response[90],
            "data_warning": data_warning,
        }

    def get_demand_context(self, sku_id: str) -> dict[str, Any]:
        """Return seeded demand context so other agents can reuse Day 6 logic."""

        dataset = load_seed_dataset()
        return self.get_demand_context_from_dataset(dataset=dataset, sku_id=sku_id)

    def get_demand_context_from_dataset(self, dataset: dict[str, Any], sku_id: str) -> dict[str, Any]:
        """Build one reusable demand context object from an already loaded dataset."""

        sku = next((item for item in dataset["skus"] if item["sku_id"] == sku_id), None)
        if sku is None:
            raise LookupError(f"SKU '{sku_id}' was not found in the seeded dataset.")

        supplier_id = str(sku["primary_supplier_id"])
        generated_at = datetime.fromisoformat(str(dataset["metadata"]["generated_at"]))
        history = self._build_historical_demand(
            sku=sku,
            supplier_id=supplier_id,
            inventory_records=[item for item in dataset["inventory"] if item["sku_id"] == sku_id],
            shipments=[item for item in dataset["shipments"] if item["sku_id"] == sku_id],
            risk_events=dataset["risk_events"],
            generated_at=generated_at,
        )

        return {
            "dataset": dataset,
            "sku": sku,
            "supplier_id": supplier_id,
            "generated_at": generated_at,
            "history": history,
        }

    def _parse_horizon(self, input_data: Mapping[str, Any]) -> ForecastHorizon:
        requested_horizon = str(input_data.get("horizon", input_data.get("horizon_days", "all"))).lower()
        if requested_horizon in {"7", "30", "90", "all"}:
            return requested_horizon  # type: ignore[return-value]
        return "all"

    def _build_historical_demand(
        self,
        sku: SeedRecord,
        supplier_id: str,
        inventory_records: list[SeedRecord],
        shipments: list[SeedRecord],
        risk_events: list[SeedRecord],
        generated_at: datetime,
    ) -> list[DemandHistoryPoint]:
        """Derive daily demand history from seeded inventory demand plus shipment activity.

        The Day 5 dataset does not store a dedicated sales ledger. For v1 we
        construct demand from two explainable inputs we already have:
        1. avg_daily_demand from inventory positions
        2. shipment volume as an operational proxy for consumption pressure
        """

        average_inventory_demand = 0.0
        if inventory_records:
            average_inventory_demand = sum(float(item["avg_daily_demand"]) for item in inventory_records) / len(
                inventory_records
            )

        shipment_created_proxy: dict[date, float] = defaultdict(float)
        shipment_delivered_proxy: dict[date, float] = defaultdict(float)

        for shipment in shipments:
            created_date = datetime.fromisoformat(str(shipment["created_at"])).date()
            shipment_created_proxy[created_date] += float(shipment["quantity"]) / 32.0

            if shipment.get("actual_delivery_date"):
                delivered_date = datetime.fromisoformat(str(shipment["actual_delivery_date"])).date()
                shipment_delivered_proxy[delivered_date] += float(shipment["quantity"]) / 40.0

        relevant_events = [
            event
            for event in risk_events
            if event.get("affected_sku_id") == sku["sku_id"] or event.get("affected_supplier_id") == supplier_id
        ]

        history: list[DemandHistoryPoint] = []
        start_date = generated_at.date() - timedelta(days=89)
        for offset in range(90):
            observation_date = start_date + timedelta(days=offset)

            # Inventory demand is the stable foundation. Shipment activity then
            # nudges the day up or down to reflect what the network actually moved.
            base_units = average_inventory_demand * self.WEEKDAY_MULTIPLIER[observation_date.weekday()]
            shipment_signal = shipment_created_proxy.get(observation_date, 0.0) * 0.6
            delivery_signal = shipment_delivered_proxy.get(observation_date, 0.0) * 0.4
            event_multiplier = self._historical_event_multiplier(observation_date, relevant_events)

            units_sold = max(
                1,
                round((base_units + shipment_signal + delivery_signal) * event_multiplier),
            )
            history.append(
                {
                    "date": observation_date.isoformat(),
                    "units_sold": units_sold,
                }
            )

        return history

    def _historical_event_multiplier(self, observation_date: date, relevant_events: list[SeedRecord]) -> float:
        """Model the historical pull-forward effect of open disruption signals."""

        multiplier = 1.0
        for event in relevant_events:
            started_date = datetime.fromisoformat(str(event["started_at"])).date()
            resolved_at = event.get("resolved_at")
            resolved_date = datetime.fromisoformat(str(resolved_at)).date() if resolved_at else None
            if observation_date < started_date:
                continue
            if resolved_date is not None and observation_date > resolved_date:
                continue

            severity = str(event["severity"]).lower()
            if severity in {"critical", "high"}:
                multiplier = max(multiplier, 1.15)
            elif severity == "medium":
                multiplier = max(multiplier, 1.08)
            elif severity == "low":
                multiplier = max(multiplier, 1.03)
        return multiplier

    def _weighted_moving_average(self, series: list[int]) -> float:
        """Apply a linear weight ramp so the newest day has the strongest voice."""

        if not series:
            return 0.0
        weights = list(range(1, len(series) + 1))
        weighted_total = sum(value * weight for value, weight in zip(series, weights, strict=True))
        return weighted_total / sum(weights)

    def _determine_trend(self, recent_wma: float, prior_wma: float) -> str:
        if prior_wma <= 0:
            return "stable"

        delta_ratio = (recent_wma - prior_wma) / prior_wma
        if delta_ratio > 0.05:
            return "rising"
        if delta_ratio < -0.05:
            return "falling"
        return "stable"

    def _active_risk_adjustment(
        self,
        sku_id: str,
        supplier_id: str,
        risk_events: list[SeedRecord],
    ) -> tuple[float, str | None]:
        """Pick the strongest active event tied to the SKU or supplier.

        Critical events are treated as High in v1 so the PM demo keeps one
        explainable uplift rule for any materially disruptive signal.
        """

        ongoing_events = [
            event
            for event in risk_events
            if event["is_ongoing"]
            and (event.get("affected_sku_id") == sku_id or event.get("affected_supplier_id") == supplier_id)
        ]
        if not ongoing_events:
            return 1.0, None

        priority = {"critical": 3, "high": 2, "medium": 1, "low": 0}
        selected_event = max(ongoing_events, key=lambda event: priority.get(str(event["severity"]).lower(), 0))
        severity = str(selected_event["severity"]).lower()
        if severity in {"critical", "high"}:
            return 1.15, str(selected_event["event_id"])
        if severity == "medium":
            return 1.08, str(selected_event["event_id"])
        return 1.0, str(selected_event["event_id"])

    def _build_horizon(
        self,
        base_daily_demand: float,
        start_date: date,
        horizon_days: int,
        band_width: float,
        risk_multiplier: float,
    ) -> list[dict[str, Any]]:
        """Project demand forward using the weighted average as the base rate."""

        points: list[dict[str, Any]] = []
        for offset in range(1, horizon_days + 1):
            forecast_date = start_date + timedelta(days=offset)
            seasonality_multiplier = self.SEASONALITY[forecast_date.month]
            predicted_units = max(1, round(base_daily_demand * seasonality_multiplier * risk_multiplier))
            lower_bound = max(0, round(predicted_units * (1 - band_width)))
            upper_bound = max(predicted_units, round(predicted_units * (1 + band_width)))
            points.append(
                {
                    "date": forecast_date.isoformat(),
                    "predicted_units": predicted_units,
                    "lower_bound": lower_bound,
                    "upper_bound": upper_bound,
                }
            )
        return points

    def _select_horizons(
        self,
        requested_horizon: ForecastHorizon,
        full_horizons: dict[int, list[dict[str, Any]]],
    ) -> dict[int, list[dict[str, Any]]]:
        if requested_horizon == "all":
            return full_horizons

        selected = int(requested_horizon)
        return {horizon: values if horizon == selected else [] for horizon, values in full_horizons.items()}

    def _confidence_for_horizon(self, requested_horizon: ForecastHorizon, risk_multiplier: float) -> float:
        horizon_for_score = 90 if requested_horizon == "all" else int(requested_horizon)
        confidence = self.CONFIDENCE_BASE[horizon_for_score]
        if risk_multiplier > 1.0:
            confidence -= 0.05
        return max(0.0, min(1.0, confidence))
