"""Persistent mock dataset generation and compatibility helpers for SENTINEL."""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random
from typing import Any

from sqlalchemy import delete

from backend.database import AsyncSessionLocal
from backend.models.inventory import Inventory
from backend.models.supplier import Supplier
from backend.mock_data.inventory import generate_inventory_positions
from backend.mock_data.risk_events import generate_risk_events
from backend.mock_data.scenarios import DEMO_SCENARIOS, build_demo_scenarios, select_scenario_blueprint
from backend.mock_data.shipments import generate_shipments
from backend.mock_data.skus import generate_skus
from backend.mock_data.suppliers import generate_suppliers

SeedDataset = dict[str, Any]

DATASET_FILE = Path(__file__).with_name("generated_dataset.json")
DEFAULT_SEED = 42


def _dataset_timestamp() -> str:
    return datetime(2026, 4, 15, 14, 0, tzinfo=timezone.utc).isoformat()


def build_seed_dataset(seed: int = DEFAULT_SEED) -> SeedDataset:
    """Generate the full Day 5 dataset in memory."""

    suppliers = generate_suppliers(seed=seed)
    skus = generate_skus(suppliers=suppliers, seed=seed)
    blueprint = select_scenario_blueprint(skus=skus, suppliers=suppliers)
    inventory = generate_inventory_positions(skus=skus, seed=seed)
    shipments = generate_shipments(skus=skus, suppliers=suppliers, blueprint=blueprint, seed=seed)
    risk_events = generate_risk_events(skus=skus, suppliers=suppliers, blueprint=blueprint, seed=seed)
    scenarios = build_demo_scenarios(blueprint=blueprint, shipments=shipments, risk_events=risk_events)

    return {
        "metadata": {
            "seed": seed,
            "generated_at": _dataset_timestamp(),
            "counts": {
                "skus": len(skus),
                "suppliers": len(suppliers),
                "inventory": len(inventory),
                "shipments": len(shipments),
                "risk_events": len(risk_events),
            },
        },
        "skus": skus,
        "suppliers": suppliers,
        "inventory": inventory,
        "shipments": shipments,
        "risk_events": risk_events,
        "scenarios": scenarios,
    }


def save_seed_dataset(dataset: SeedDataset) -> Path:
    """Persist the generated dataset to disk."""

    DATASET_FILE.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    return DATASET_FILE


def load_seed_dataset() -> SeedDataset:
    """Load the persisted dataset, generating a default one if needed."""

    if not DATASET_FILE.exists():
        dataset = build_seed_dataset()
        save_seed_dataset(dataset)
        _apply_day8_inventory_optimizer_fixtures(dataset)
        return dataset

    dataset = json.loads(DATASET_FILE.read_text(encoding="utf-8"))
    _apply_day8_inventory_optimizer_fixtures(dataset)
    DEMO_SCENARIOS.clear()
    DEMO_SCENARIOS.update(dataset.get("scenarios", {}))
    return dataset


def reset_seed_dataset() -> None:
    """Remove the persisted dataset file."""

    if DATASET_FILE.exists():
        DATASET_FILE.unlink()
    DEMO_SCENARIOS.clear()


def dataset_summary(dataset: SeedDataset) -> dict[str, Any]:
    """Return a concise summary of the generated seed dataset."""

    return {
        "generated_at": dataset["metadata"]["generated_at"],
        "counts": dataset["metadata"]["counts"],
        "scenario_keys": list(dataset["scenarios"].keys()),
        "path": str(DATASET_FILE),
    }


def _apply_day8_inventory_optimizer_fixtures(dataset: SeedDataset) -> None:
    """Guarantee the deterministic Day 8 edge cases expected by the optimizer."""

    _ensure_stocked_out_perfect_storm_sku(dataset)
    _intensify_perfect_storm_supplier_delays(dataset)


def _ensure_stocked_out_perfect_storm_sku(dataset: SeedDataset) -> None:
    """Force one perfect-storm SKU into a true zero-stock state for Day 8 demos."""

    perfect_storm_skus = dataset.get("scenarios", {}).get("perfect_storm", {}).get("sku_ids", [])
    if not perfect_storm_skus:
        return

    stocked_out_sku_id = str(perfect_storm_skus[0])
    sku = next((item for item in dataset["skus"] if str(item["sku_id"]) == stocked_out_sku_id), None)
    if sku is None:
        return

    primary_record = next(
        (
            record
            for record in dataset["inventory"]
            if str(record["sku_id"]) == stocked_out_sku_id
            and str(record["warehouse_region"]) == str(sku["warehouse_region"])
        ),
        None,
    )
    if primary_record is None:
        return

    primary_record["current_stock"] = 0
    primary_record["reserved_stock"] = 0
    primary_record["available_stock"] = 0
    primary_record["days_of_supply"] = 0.0


def _intensify_perfect_storm_supplier_delays(dataset: SeedDataset) -> None:
    """Boost delay rates for perfect-storm suppliers so their risk is truly critical."""

    perfect_storm_supplier_ids = dataset.get("scenarios", {}).get("perfect_storm", {}).get("supplier_ids", [])
    if not perfect_storm_supplier_ids:
        return

    generated_at = datetime.fromisoformat(str(dataset["metadata"]["generated_at"]))
    cutoff = generated_at - timedelta(days=90)

    for supplier_id in perfect_storm_supplier_ids:
        recent_shipments = [
            shipment
            for shipment in dataset["shipments"]
            if str(shipment["supplier_id"]) == str(supplier_id)
            and datetime.fromisoformat(str(shipment["created_at"])) >= cutoff
        ]
        if not recent_shipments:
            continue

        late_shipments = [shipment for shipment in recent_shipments if _is_late_shipment(shipment)]
        target_late_count = max(1, math.ceil(len(recent_shipments) * 0.67))

        for shipment in recent_shipments:
            if len(late_shipments) >= target_late_count:
                break
            if _is_late_shipment(shipment):
                continue

            shipment["status"] = "Delayed"
            shipment["delay_days"] = max(7, int(shipment.get("delay_days") or 0))
            shipment["actual_delivery_date"] = None
            late_shipments.append(shipment)


def _is_late_shipment(shipment: dict[str, Any]) -> bool:
    """Mirror the Day 7 delay logic so dataset fixtures match supplier scoring."""

    if str(shipment["status"]) == "Delayed":
        return True

    actual_delivery = shipment.get("actual_delivery_date")
    if not actual_delivery:
        return False

    expected_delivery = datetime.fromisoformat(str(shipment["expected_delivery_date"]))
    return datetime.fromisoformat(str(actual_delivery)) > expected_delivery


def _inventory_summary_records(dataset: SeedDataset) -> list[dict[str, Any]]:
    sku_map = {sku["sku_id"]: sku for sku in dataset["skus"]}
    primary_positions: dict[str, dict[str, Any]] = {}
    for position in dataset["inventory"]:
        sku_id = str(position["sku_id"])
        sku = sku_map[sku_id]
        if sku_id not in primary_positions or position["warehouse_region"] == sku["warehouse_region"]:
            primary_positions[sku_id] = position

    created_at = dataset["metadata"]["generated_at"]
    records: list[dict[str, Any]] = []
    for index, sku in enumerate(dataset["skus"], start=1):
        position = primary_positions[str(sku["sku_id"])]
        records.append(
            {
                "id": index,
                "sku_id": sku["sku_id"],
                "product_name": sku["product_name"],
                "category": sku["category"],
                "current_stock": position["current_stock"],
                "reorder_point": sku["reorder_point"],
                "lead_time_days": sku["lead_time_days"],
                "status": sku["status"],
                "created_at": created_at,
                "updated_at": position["last_updated"],
            }
        )
    return records


def _supplier_summary_records(dataset: SeedDataset) -> list[dict[str, Any]]:
    created_at = dataset["metadata"]["generated_at"]
    records: list[dict[str, Any]] = []
    for index, supplier in enumerate(dataset["suppliers"], start=1):
        records.append(
            {
                "id": index,
                "supplier_id": supplier["supplier_id"],
                "name": supplier["name"],
                "region": supplier["region"],
                "risk_score": supplier["risk_score"],
                "on_time_delivery_pct": supplier["on_time_delivery_pct"],
                "lead_time_variance": supplier["lead_time_variance_days"],
                "status": supplier["status"],
                "created_at": supplier.get("created_at", created_at),
                "updated_at": supplier.get("updated_at", created_at),
            }
        )
    return records


def list_inventory_items() -> list[dict[str, Any]]:
    """Return inventory records shaped for the existing Day 4 inventory routes."""

    return _inventory_summary_records(load_seed_dataset())


def get_inventory_item(sku_id: str) -> dict[str, Any] | None:
    """Return a single inventory summary record by SKU ID."""

    return next((item for item in list_inventory_items() if item["sku_id"] == sku_id), None)


def list_suppliers() -> list[dict[str, Any]]:
    """Return supplier records shaped for the existing Day 4 supplier routes."""

    return _supplier_summary_records(load_seed_dataset())


def get_supplier(supplier_id: str) -> dict[str, Any] | None:
    """Return a single supplier summary record by supplier ID."""

    return next((item for item in list_suppliers() if item["supplier_id"] == supplier_id), None)


def build_demand_forecast(sku_id: str, horizon_days: int) -> dict[str, Any]:
    """Build a seven-point demand forecast using the generated dataset as context."""

    dataset = load_seed_dataset()
    inventory_positions = [item for item in dataset["inventory"] if item["sku_id"] == sku_id]
    avg_daily_demand = 20
    if inventory_positions:
        avg_daily_demand = int(sum(int(item["avg_daily_demand"]) for item in inventory_positions) / len(inventory_positions))

    demand_events = [
        event
        for event in dataset["risk_events"]
        if event["event_type"] == "Demand Spike / Stockout" and event.get("affected_sku_id") == sku_id
    ]
    pressure_multiplier = 1.35 if demand_events else 1.1
    rng = Random(f"{sku_id}:{horizon_days}")
    points: list[dict[str, Any]] = []
    for day in range(1, 8):
        predicted = int(avg_daily_demand * pressure_multiplier + rng.randint(4, 18) + day * 3)
        confidence = round(max(0.72, 0.95 - day * 0.025), 2)
        points.append({"day": day, "predicted_demand": predicted, "confidence": confidence})

    return {
        "sku_id": sku_id,
        "horizon_days": horizon_days,
        "generated_at": _dataset_timestamp(),
        "points": points,
        "summary": f"Forecast reflects current demand pressure for {sku_id} using seeded operational signals.",
    }


def build_reorder_recommendation(sku_id: str, current_stock: int) -> dict[str, Any]:
    """Build a reorder recommendation using the generated SKU metadata."""

    dataset = load_seed_dataset()
    sku = next((item for item in dataset["skus"] if item["sku_id"] == sku_id), None)
    reorder_point = int(sku["reorder_point"]) if sku else 1200
    lead_time_days = int(sku["lead_time_days"]) if sku else 14
    recommended_order_qty = max(400, int(reorder_point * 1.25) - current_stock)
    priority = "High" if current_stock < reorder_point * 0.5 else "Medium" if current_stock < reorder_point else "Low"

    return {
        "sku_id": sku_id,
        "current_stock": current_stock,
        "recommended_order_qty": recommended_order_qty,
        "priority": priority,
        "lead_time_days": lead_time_days,
        "rationale": "Seeded planning rules indicate stock coverage should be replenished before the next lead-time window closes.",
        "status": "draft",
    }


def build_supplier_risk_assessment(supplier_id: str) -> dict[str, Any]:
    """Build a supplier risk response from the seeded supplier and risk-event dataset."""

    dataset = load_seed_dataset()
    supplier = next((item for item in dataset["suppliers"] if item["supplier_id"] == supplier_id), None)
    risk_events = [
        event
        for event in dataset["risk_events"]
        if event.get("affected_supplier_id") == supplier_id and event["is_ongoing"]
    ]
    factors = [str(event["description"]) for event in risk_events[:3]]
    if not factors:
        factors = [
            "On-time delivery remains stable across current open orders.",
            "Lead time variance is within seeded planning thresholds.",
        ]

    risk_score = float(supplier["risk_score"]) if supplier else 55.0
    risk_level = "High" if risk_score >= 81 else "Medium" if risk_score >= 50 else "Low"

    return {
        "supplier_id": supplier_id,
        "supplier_name": supplier["name"] if supplier else "Unknown Supplier",
        "risk_score": risk_score,
        "risk_level": risk_level,
        "factors": factors,
        "recommendation": "Maintain backup sourcing readiness for critical supply lanes." if risk_level != "Low" else "Continue monitoring standard delivery performance.",
        "last_updated": _dataset_timestamp(),
    }


async def seed_backend_data(seed: int = DEFAULT_SEED) -> dict[str, Any]:
    """Generate, persist, and sync the Day 5 dataset into the existing SQLite tables."""

    dataset = build_seed_dataset(seed=seed)
    save_seed_dataset(dataset)

    async with AsyncSessionLocal() as session:
        await session.execute(delete(Inventory))
        await session.execute(delete(Supplier))

        inventory_rows = [
            Inventory(
                sku_id=item["sku_id"],
                product_name=item["product_name"],
                category=item["category"],
                current_stock=int(item["current_stock"]),
                reorder_point=int(item["reorder_point"]),
                lead_time_days=int(item["lead_time_days"]),
                status=item["status"],
                created_at=datetime.fromisoformat(str(item["created_at"])),
                updated_at=datetime.fromisoformat(str(item["updated_at"])),
            )
            for item in _inventory_summary_records(dataset)
        ]
        supplier_rows = [
            Supplier(
                supplier_id=item["supplier_id"],
                name=item["name"],
                region=item["region"],
                risk_score=float(item["risk_score"]),
                on_time_delivery_pct=float(item["on_time_delivery_pct"]),
                lead_time_variance=float(item["lead_time_variance"]),
                status=item["status"],
                created_at=datetime.fromisoformat(str(item["created_at"])),
                updated_at=datetime.fromisoformat(str(item["updated_at"])),
            )
            for item in _supplier_summary_records(dataset)
        ]

        session.add_all(inventory_rows)
        session.add_all(supplier_rows)
        await session.commit()

    return dataset_summary(dataset)


async def reset_backend_data() -> dict[str, Any]:
    """Remove persisted seed data and clear the seeded SQLite tables."""

    reset_seed_dataset()
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Inventory))
        await session.execute(delete(Supplier))
        await session.commit()

    dataset = build_seed_dataset()
    return {"status": "reset", "next_seed_preview": dataset_summary(dataset)}


__all__ = [
    "DEMO_SCENARIOS",
    "build_demand_forecast",
    "build_reorder_recommendation",
    "build_seed_dataset",
    "build_supplier_risk_assessment",
    "dataset_summary",
    "get_inventory_item",
    "get_supplier",
    "list_inventory_items",
    "list_suppliers",
    "load_seed_dataset",
    "reset_backend_data",
    "reset_seed_dataset",
    "save_seed_dataset",
    "seed_backend_data",
]
