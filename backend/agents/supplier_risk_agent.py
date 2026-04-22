"""Deterministic supplier risk scoring for the SENTINEL Day 7 MVP."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, Literal

from backend.agents.base_agent import BaseAgent
from backend.mock_data import load_seed_dataset

SeedRecord = dict[str, Any]
RiskTier = Literal["Low", "Guarded", "Elevated", "Critical"]


class SupplierRiskAgent(BaseAgent):
    """Score supplier risk using seeded operational signals and explainable rules.

    The v1 model is intentionally simple: every factor is a visible rule that a
    PM or stakeholder can follow from input signal to final score without
    needing a statistical black box.
    """

    WEIGHTS: dict[str, float] = {
        "Delay History": 0.35,
        "Geopolitical Risk": 0.20,
        "Weather Risk": 0.15,
        "News Sentiment": 0.15,
        "Manual Flags": 0.15,
    }
    COUNTRY_CODES: dict[str, str] = {
        "China": "CN",
        "Japan": "JP",
        "India": "IN",
        "South Korea": "KR",
        "Malaysia": "MY",
        "Taiwan": "TW",
        "Thailand": "TH",
        "Philippines": "PH",
        "Indonesia": "ID",
        "Singapore": "SG",
        "Vietnam": "VN",
        "Germany": "DE",
        "Sweden": "SE",
        "Italy": "IT",
        "France": "FR",
        "Czech Republic": "CZ",
        "Netherlands": "NL",
        "Poland": "PL",
        "Spain": "ES",
        "Switzerland": "CH",
        "Finland": "FI",
        "Denmark": "DK",
        "United States": "US",
        "Mexico": "MX",
        "Canada": "CA",
    }
    GEOPOLITICAL_RISK: dict[str, float] = {
        "CN": 72.0,
        "TW": 65.0,
        "VN": 55.0,
        "IN": 40.0,
        "DE": 18.0,
        "US": 15.0,
        "MX": 38.0,
        "JP": 25.0,
        "KR": 48.0,
        "MY": 42.0,
        "TH": 46.0,
        "PH": 44.0,
        "ID": 47.0,
        "SG": 18.0,
        "SE": 16.0,
        "IT": 24.0,
        "FR": 20.0,
        "CZ": 22.0,
        "NL": 17.0,
        "PL": 26.0,
        "ES": 21.0,
        "CH": 14.0,
        "FI": 15.0,
        "DK": 14.0,
        "CA": 12.0,
    }
    WEATHER_RISK: dict[str, float] = {
        "Asia-Pacific": 78.0,
        "Europe": 22.0,
        "North America": 20.0,
    }

    @property
    def name(self) -> str:
        return "SupplierRiskAgent"

    async def run(self, input_data: Mapping[str, Any]) -> dict[str, Any]:
        """Return a legacy-compatible supplier risk assessment.

        Day 4 and Day 6 routes already depend on `run()`. We keep this method
        stable and build the richer Day 7 API on top of the same scoring logic.
        """

        supplier_id = str(input_data.get("supplier_id", "SUP-001"))
        detailed_score = self.score_supplier(supplier_id=supplier_id)
        top_reason_descriptions = [reason["description"] for reason in detailed_score["top_reasons"]]

        return {
            "supplier_id": detailed_score["supplier_id"],
            "supplier_name": detailed_score["supplier_name"],
            "risk_score": detailed_score["final_score"],
            "risk_level": detailed_score["risk_tier"],
            "factors": top_reason_descriptions,
            "recommendation": self._legacy_recommendation(detailed_score["risk_tier"]),
            "last_updated": detailed_score["generated_at"],
        }

    def score_supplier(self, supplier_id: str) -> dict[str, Any]:
        """Build a full Day 7 supplier risk response for one supplier."""

        dataset = load_seed_dataset()
        return self.score_supplier_from_dataset(dataset=dataset, supplier_id=supplier_id)

    def score_supplier_from_dataset(self, dataset: dict[str, Any], supplier_id: str) -> dict[str, Any]:
        """Build a full Day 7 supplier risk response from an already loaded dataset."""

        supplier = next((item for item in dataset["suppliers"] if item["supplier_id"] == supplier_id), None)
        if supplier is None:
            raise LookupError(f"Supplier '{supplier_id}' was not found in the seeded dataset.")

        shipments = [shipment for shipment in dataset["shipments"] if shipment["supplier_id"] == supplier_id]
        risk_events = [event for event in dataset["risk_events"] if event.get("affected_supplier_id") == supplier_id]
        scenarios = dataset.get("scenarios", {})

        delay_sub_score, delay_description, data_warning = self._delay_history_score(shipments, dataset["metadata"]["generated_at"])
        country_code = self.COUNTRY_CODES.get(str(supplier["country"]), "UNK")
        geopolitical_sub_score = float(self.GEOPOLITICAL_RISK.get(country_code, 50.0))
        geopolitical_description = (
            f"Country-level geopolitical exposure for {country_code} contributes a base score of "
            f"{geopolitical_sub_score:.1f}."
        )

        weather_sub_score = float(self.WEATHER_RISK.get(str(supplier["region"]), 35.0))
        weather_description = (
            f"Current regional weather disruption baseline for {supplier['region']} contributes "
            f"{weather_sub_score:.1f} points."
        )

        sentiment_sub_score = self._sentiment_score(
            supplier_id=supplier_id,
            scenarios=scenarios,
        )
        sentiment_description = self._sentiment_description(
            supplier_id=supplier_id,
            sentiment_score=sentiment_sub_score,
            scenarios=scenarios,
        )

        manual_sub_score, active_flag_event_id, manual_description = self._manual_flag_score(risk_events)

        factor_scores = {
            "Delay History": round(delay_sub_score, 1),
            "Geopolitical Risk": round(geopolitical_sub_score, 1),
            "Weather Risk": round(weather_sub_score, 1),
            "News Sentiment": round(sentiment_sub_score, 1),
            "Manual Flags": round(manual_sub_score, 1),
        }

        reason_details = [
            ("Delay History", delay_description),
            ("Geopolitical Risk", geopolitical_description),
            ("Weather Risk", weather_description),
            ("News Sentiment", sentiment_description),
            ("Manual Flags", manual_description),
        ]

        weighted_contributions = {
            factor_name: round(factor_scores[factor_name] * self.WEIGHTS[factor_name], 1)
            for factor_name in factor_scores
        }
        final_score = round(sum(weighted_contributions.values()), 1)
        risk_tier = self._risk_tier(final_score)

        # We sort the reasons by weighted contribution so the first explanation
        # always tells the PM what mattered most in the final score.
        sorted_reasons = sorted(
            (
                {
                    "factor_name": factor_name,
                    "contribution": weighted_contributions[factor_name],
                    "description": description,
                }
                for factor_name, description in reason_details
            ),
            key=lambda item: item["contribution"],
            reverse=True,
        )

        return {
            "supplier_id": supplier_id,
            "supplier_name": supplier["name"],
            "country": supplier["country"],
            "region": supplier["region"],
            "final_score": final_score,
            "risk_tier": risk_tier,
            "top_reasons": sorted_reasons[:3],
            "factor_scores": factor_scores,
            "active_flag_event_id": active_flag_event_id,
            "generated_at": str(dataset["metadata"]["generated_at"]),
            "data_warning": data_warning,
        }

    def score_all_suppliers(self, tier: str | None = None) -> dict[str, Any]:
        """Score all seeded suppliers for the Supplier Risk Center table."""

        dataset = load_seed_dataset()
        scored_suppliers = [
            self.score_supplier_from_dataset(dataset=dataset, supplier_id=str(supplier["supplier_id"]))
            for supplier in dataset["suppliers"]
        ]
        scored_suppliers.sort(key=lambda supplier: supplier["final_score"], reverse=True)

        if tier:
            scored_suppliers = [supplier for supplier in scored_suppliers if supplier["risk_tier"] == tier]

        return {
            "suppliers": scored_suppliers,
            "generated_at": str(dataset["metadata"]["generated_at"]),
            "total_count": len(scored_suppliers),
            "critical_count": sum(1 for supplier in scored_suppliers if supplier["risk_tier"] == "Critical"),
            "elevated_count": sum(1 for supplier in scored_suppliers if supplier["risk_tier"] == "Elevated"),
        }

    def _delay_history_score(
        self,
        shipments: list[SeedRecord],
        generated_at: str,
    ) -> tuple[float, str, str | None]:
        """Score recent shipment reliability.

        We treat both late deliveries and shipments still marked as `Delayed` as
        late outcomes, because an in-flight delayed shipment is already a live
        operational problem for the supplier.
        """

        cutoff = datetime.fromisoformat(str(generated_at)) - timedelta(days=90)
        recent_shipments = [
            shipment
            for shipment in shipments
            if datetime.fromisoformat(str(shipment["created_at"])) >= cutoff
        ]

        total_shipments = len(recent_shipments)
        if total_shipments == 0:
            return (
                50.0,
                "No shipment history was available in the last 90 days, so a neutral delay score was applied.",
                "Shipment history is missing for this supplier; delay history used a neutral score of 50.",
            )

        late_shipments = 0
        for shipment in recent_shipments:
            expected_delivery = datetime.fromisoformat(str(shipment["expected_delivery_date"]))
            actual_delivery = shipment.get("actual_delivery_date")
            status = str(shipment["status"])
            if status == "Delayed":
                late_shipments += 1
                continue
            if actual_delivery and datetime.fromisoformat(str(actual_delivery)) > expected_delivery:
                late_shipments += 1

        delay_rate = late_shipments / total_shipments
        sub_score = min(delay_rate * 150.0, 100.0)
        description = (
            f"{late_shipments} of {total_shipments} shipments were late or currently delayed in the last "
            f"90 days ({round(delay_rate * 100)}% delay rate)."
        )
        return sub_score, description, None

    def _sentiment_score(self, supplier_id: str, scenarios: dict[str, Any]) -> float:
        """Generate a deterministic mock sentiment score per supplier."""

        perfect_storm_suppliers = set(scenarios.get("perfect_storm", {}).get("supplier_ids", []))
        recovery_suppliers = set(scenarios.get("recovery_path", {}).get("supplier_ids", []))

        if supplier_id in perfect_storm_suppliers:
            digest = hashlib.md5(f"storm:{supplier_id}".encode("utf-8")).hexdigest()
            return float(65 + (int(digest[:4], 16) % 26))

        if supplier_id in recovery_suppliers:
            digest = hashlib.md5(f"recovery:{supplier_id}".encode("utf-8")).hexdigest()
            return float(10 + (int(digest[:4], 16) % 21))

        digest = hashlib.md5(supplier_id.encode("utf-8")).hexdigest()
        return float(20 + (int(digest[:6], 16) % 40))

    def _sentiment_description(
        self,
        supplier_id: str,
        sentiment_score: float,
        scenarios: dict[str, Any],
    ) -> str:
        perfect_storm_suppliers = set(scenarios.get("perfect_storm", {}).get("supplier_ids", []))
        recovery_suppliers = set(scenarios.get("recovery_path", {}).get("supplier_ids", []))

        if supplier_id in perfect_storm_suppliers:
            return (
                f"Mock news sentiment is strongly negative for {supplier_id}, reflecting the active disruption "
                f"storyline in the perfect-storm scenario."
            )
        if supplier_id in recovery_suppliers:
            return (
                f"Mock news sentiment is calm for {supplier_id}, reflecting recovery and stabilised supply conditions."
            )
        return f"Mock supplier sentiment currently contributes {sentiment_score:.1f} points in the neutral-to-cautious range."

    def _manual_flag_score(self, risk_events: list[SeedRecord]) -> tuple[float, str | None, str]:
        """Translate active seeded supplier events into an operations override signal.

        The seed data stores supplier links as `affected_supplier_id` plus the
        `is_ongoing` boolean. That is the Day 5 equivalent of an active manual
        operations flag, so we use it here instead of inventing a new field.
        """

        ongoing_events = [event for event in risk_events if event.get("affected_supplier_id") and event["is_ongoing"]]
        if not ongoing_events:
            return 0.0, None, "No active supplier-specific risk flags are open right now."

        severity_to_score = {
            "critical": 100.0,
            "high": 80.0,
            "medium": 50.0,
            "low": 25.0,
        }
        severity_priority = {"critical": 3, "high": 2, "medium": 1, "low": 0}
        top_event = max(ongoing_events, key=lambda event: severity_priority.get(str(event["severity"]).lower(), 0))
        severity = str(top_event["severity"]).lower()
        score = severity_to_score.get(severity, 0.0)
        description = (
            f"An active {severity.title()} supplier event ({top_event['event_id']}) is open in operations, "
            f"which adds a manual escalation score of {score:.1f}."
        )
        return score, str(top_event["event_id"]), description

    def _risk_tier(self, final_score: float) -> RiskTier:
        if final_score >= 80:
            return "Critical"
        if final_score >= 50:
            return "Elevated"
        if final_score >= 25:
            return "Guarded"
        return "Low"

    def _legacy_recommendation(self, risk_tier: str) -> str:
        if risk_tier == "Critical":
            return "Escalate immediately and activate backup sourcing options."
        if risk_tier == "Elevated":
            return "Increase monitoring cadence and prepare mitigation actions."
        if risk_tier == "Guarded":
            return "Maintain active monitoring and review shipment performance weekly."
        return "Continue standard supplier monitoring."
