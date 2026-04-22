"""Named demo scenarios for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from collections.abc import Iterable

SKURecord = dict[str, int | float | str | bool]
SupplierRecord = dict[str, int | float | str | bool]
ShipmentRecord = dict[str, int | float | str | bool | None]
RiskEventRecord = dict[str, int | float | str | bool | None]
ScenarioBundle = dict[str, str | list[str]]
ScenarioBlueprint = dict[str, list[str]]

DEMO_SCENARIOS: dict[str, ScenarioBundle] = {}


def _unique_ids(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def select_scenario_blueprint(skus: list[SKURecord], suppliers: list[SupplierRecord]) -> ScenarioBlueprint:
    """Select deterministic scenario target IDs from the generated SKU and supplier pools."""

    supplier_by_id = {str(supplier["supplier_id"]): supplier for supplier in suppliers}

    perfect_storm_skus = [
        str(sku["sku_id"])
        for sku in skus
        if sku["category"] == "Semiconductors"
        and sku["status"] == "Critical"
        and supplier_by_id[str(sku["primary_supplier_id"])]["risk_score"] >= 81
    ][:4]

    early_warning_skus = [
        str(sku["sku_id"])
        for sku in skus
        if sku["category"] in {"Industrial Sensors", "Mechanical Assemblies"}
        and sku["status"] == "Low"
        and 50 <= float(supplier_by_id[str(sku["primary_supplier_id"])]["risk_score"]) <= 79
    ][:6]

    recovery_path_skus = [
        str(sku["sku_id"])
        for sku in skus
        if sku["category"] in {"Mechanical Assemblies", "Electrical Components"}
        and sku["status"] == "In Stock"
        and supplier_by_id[str(sku["primary_supplier_id"])]["status"] == "Stable"
    ][:3]

    original_recovery_suppliers = [
        str(supplier["supplier_id"])
        for supplier in suppliers
        if supplier["status"] in {"Critical", "Watch"}
    ][:3]

    return {
        "perfect_storm_skus": perfect_storm_skus,
        "perfect_storm_suppliers": _unique_ids(str(supplier_by_id[sku["primary_supplier_id"]]["supplier_id"]) for sku in skus if str(sku["sku_id"]) in perfect_storm_skus),
        "early_warning_skus": early_warning_skus,
        "early_warning_suppliers": _unique_ids(str(supplier_by_id[sku["primary_supplier_id"]]["supplier_id"]) for sku in skus if str(sku["sku_id"]) in early_warning_skus),
        "recovery_path_skus": recovery_path_skus,
        "recovery_path_suppliers": _unique_ids(str(supplier_by_id[sku["primary_supplier_id"]]["supplier_id"]) for sku in skus if str(sku["sku_id"]) in recovery_path_skus),
        "recovery_original_suppliers": original_recovery_suppliers,
    }


def build_demo_scenarios(
    blueprint: ScenarioBlueprint,
    shipments: list[ShipmentRecord],
    risk_events: list[RiskEventRecord],
) -> dict[str, ScenarioBundle]:
    """Build queryable scenario bundles from generated IDs and related records."""

    def shipment_ids_for(target_skus: set[str]) -> list[str]:
        return [
            str(shipment["shipment_id"])
            for shipment in shipments
            if str(shipment["sku_id"]) in target_skus
        ]

    def event_ids_for(target_skus: set[str], target_suppliers: set[str]) -> list[str]:
        return [
            str(event["event_id"])
            for event in risk_events
            if (event.get("affected_sku_id") and str(event["affected_sku_id"]) in target_skus)
            or (event.get("affected_supplier_id") and str(event["affected_supplier_id"]) in target_suppliers)
        ]

    scenarios = {
        "perfect_storm": {
            "name": "Perfect Storm",
            "story": "Demand is surging, stock is critically low, the supplier is risky, and shipments are stuck in APAC.",
            "sku_ids": blueprint["perfect_storm_skus"],
            "supplier_ids": blueprint["perfect_storm_suppliers"],
            "shipment_ids": shipment_ids_for(set(blueprint["perfect_storm_skus"])),
            "risk_event_ids": event_ids_for(set(blueprint["perfect_storm_skus"]), set(blueprint["perfect_storm_suppliers"])),
        },
        "early_warning": {
            "name": "Early Warning",
            "story": "Signals show a manageable disruption forming before it becomes critical.",
            "sku_ids": blueprint["early_warning_skus"],
            "supplier_ids": blueprint["early_warning_suppliers"],
            "shipment_ids": shipment_ids_for(set(blueprint["early_warning_skus"])),
            "risk_event_ids": event_ids_for(set(blueprint["early_warning_skus"]), set(blueprint["early_warning_suppliers"])),
        },
        "recovery_path": {
            "name": "Recovery Path",
            "story": "A stable backup supplier and completed shipments show the system recovering from earlier disruption.",
            "sku_ids": blueprint["recovery_path_skus"],
            "supplier_ids": _unique_ids(blueprint["recovery_path_suppliers"] + blueprint["recovery_original_suppliers"]),
            "shipment_ids": shipment_ids_for(set(blueprint["recovery_path_skus"])),
            "risk_event_ids": event_ids_for(
                set(blueprint["recovery_path_skus"]),
                set(blueprint["recovery_path_suppliers"] + blueprint["recovery_original_suppliers"]),
            ),
        },
    }

    DEMO_SCENARIOS.clear()
    DEMO_SCENARIOS.update(scenarios)
    return scenarios
