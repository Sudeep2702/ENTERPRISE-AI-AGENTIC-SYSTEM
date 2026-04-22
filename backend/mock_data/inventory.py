"""Inventory position generation for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random

SKURecord = dict[str, int | float | str | bool]
InventoryPositionRecord = dict[str, int | float | str]

WAREHOUSE_REGIONS = ["APAC", "Europe", "North America"]


def _avg_daily_demand_from_sku(sku: SKURecord) -> int:
    reorder_point = int(sku["reorder_point"])
    lead_time_days = max(1, int(sku["lead_time_days"]))
    return max(1, int(round(reorder_point / (lead_time_days * 1.2))))


def _primary_stock_from_status(status: str, reorder_point: int, rng: Random) -> int:
    if status == "Critical":
        return max(1, int(reorder_point * rng.uniform(0.08, 0.28)))
    if status == "Low":
        return int(reorder_point * rng.uniform(0.35, 0.78))
    return int(reorder_point * rng.uniform(1.15, 2.8))


def generate_inventory_positions(skus: list[SKURecord], seed: int = 42) -> list[InventoryPositionRecord]:
    """Generate roughly 240 inventory position records across three warehouse regions."""

    rng = Random(seed + 202)
    base_time = datetime(2026, 4, 15, 8, 0, tzinfo=timezone.utc)
    inventory_records: list[InventoryPositionRecord] = []
    extra_sku_ids = {sku["sku_id"] for sku in skus[:40]}

    inventory_id = 1
    for sku in skus:
        reorder_point = int(sku["reorder_point"])
        avg_daily_demand = _avg_daily_demand_from_sku(sku)
        primary_stock = _primary_stock_from_status(str(sku["status"]), reorder_point, rng)
        reserved_stock = max(0, int(primary_stock * rng.uniform(0.08, 0.24)))
        available_stock = max(0, primary_stock - reserved_stock)
        inventory_records.append(
            {
                "inventory_id": f"INV-{inventory_id:04d}",
                "sku_id": str(sku["sku_id"]),
                "warehouse_region": str(sku["warehouse_region"]),
                "current_stock": primary_stock,
                "reserved_stock": reserved_stock,
                "available_stock": available_stock,
                "last_updated": (base_time - timedelta(hours=rng.randint(1, 72))).isoformat(),
                "avg_daily_demand": avg_daily_demand,
                "days_of_supply": round(available_stock / avg_daily_demand, 1),
            }
        )
        inventory_id += 1

        if sku["sku_id"] in extra_sku_ids:
            secondary_region = rng.choice([region for region in WAREHOUSE_REGIONS if region != sku["warehouse_region"]])
            secondary_stock = int(max(30, reorder_point * rng.uniform(0.15, 0.9)))
            secondary_reserved = max(0, int(secondary_stock * rng.uniform(0.05, 0.18)))
            secondary_available = max(0, secondary_stock - secondary_reserved)
            inventory_records.append(
                {
                    "inventory_id": f"INV-{inventory_id:04d}",
                    "sku_id": str(sku["sku_id"]),
                    "warehouse_region": secondary_region,
                    "current_stock": secondary_stock,
                    "reserved_stock": secondary_reserved,
                    "available_stock": secondary_available,
                    "last_updated": (base_time - timedelta(hours=rng.randint(1, 120))).isoformat(),
                    "avg_daily_demand": max(1, int(avg_daily_demand * rng.uniform(0.45, 0.85))),
                    "days_of_supply": round(secondary_available / max(1, int(avg_daily_demand * rng.uniform(0.45, 0.85))), 1),
                }
            )
            inventory_id += 1

    return inventory_records
