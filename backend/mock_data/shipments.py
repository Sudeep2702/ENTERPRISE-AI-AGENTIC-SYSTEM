"""Shipment record generation for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random

SKURecord = dict[str, int | float | str | bool]
SupplierRecord = dict[str, int | float | str | bool]
ShipmentRecord = dict[str, int | float | str | bool | None]
ScenarioBlueprint = dict[str, list[str]]

CARRIERS = ["DHL Global Forwarding", "Maersk", "Flexport", "UPS Supply Chain", "FedEx Freight", "DB Schenker"]


def _supplier_map(suppliers: list[SupplierRecord]) -> dict[str, SupplierRecord]:
    return {str(supplier["supplier_id"]): supplier for supplier in suppliers}


def _build_shipment_record(
    shipment_id: int,
    sku_id: str,
    supplier_id: str,
    origin_region: str,
    destination_warehouse: str,
    quantity: int,
    created_at: datetime,
    expected_delivery_date: datetime,
    status: str,
    rng: Random,
    delay_days: int = 0,
    actual_delivery_date: datetime | None = None,
) -> ShipmentRecord:
    return {
        "shipment_id": f"SHP-{shipment_id:05d}",
        "sku_id": sku_id,
        "supplier_id": supplier_id,
        "origin_region": origin_region,
        "destination_warehouse": destination_warehouse,
        "quantity": quantity,
        "expected_delivery_date": expected_delivery_date.isoformat(),
        "actual_delivery_date": actual_delivery_date.isoformat() if actual_delivery_date is not None else None,
        "status": status,
        "delay_days": delay_days,
        "carrier": rng.choice(CARRIERS),
        "created_at": created_at.isoformat(),
    }


def generate_shipments(
    skus: list[SKURecord],
    suppliers: list[SupplierRecord],
    blueprint: ScenarioBlueprint,
    seed: int = 42,
) -> list[ShipmentRecord]:
    """Generate five hundred shipment records with clustered delay patterns."""

    rng = Random(seed + 303)
    now = datetime(2026, 4, 15, 12, 0, tzinfo=timezone.utc)
    supplier_by_id = _supplier_map(suppliers)
    sku_by_id = {str(sku["sku_id"]): sku for sku in skus}
    shipments: list[ShipmentRecord] = []
    shipment_id = 1

    # Scenario A: ongoing APAC delays
    for offset, sku_id in enumerate(blueprint["perfect_storm_skus"][:4]):
        supplier_id = str(sku_by_id[sku_id]["primary_supplier_id"])
        created_at = now - timedelta(days=offset + 5)
        expected = created_at + timedelta(days=18)
        shipments.append(
            _build_shipment_record(
                shipment_id=shipment_id,
                sku_id=sku_id,
                supplier_id=supplier_id,
                origin_region="Asia-Pacific",
                destination_warehouse=str(sku_by_id[sku_id]["warehouse_region"]),
                quantity=rng.randint(180, 420),
                created_at=created_at,
                expected_delivery_date=expected,
                status="Delayed",
                delay_days=rng.randint(7, 13),
                actual_delivery_date=None,
                rng=rng,
            )
        )
        shipment_id += 1

    # Scenario B: moderate delays
    for offset, sku_id in enumerate(blueprint["early_warning_skus"][:6]):
        supplier_id = str(sku_by_id[sku_id]["primary_supplier_id"])
        created_at = now - timedelta(days=offset + 12)
        expected = created_at + timedelta(days=14)
        actual = expected + timedelta(days=rng.randint(5, 10))
        shipments.append(
            _build_shipment_record(
                shipment_id=shipment_id,
                sku_id=sku_id,
                supplier_id=supplier_id,
                origin_region=str(supplier_by_id[supplier_id]["region"]),
                destination_warehouse=str(sku_by_id[sku_id]["warehouse_region"]),
                quantity=rng.randint(90, 260),
                created_at=created_at,
                expected_delivery_date=expected,
                status="Delivered",
                delay_days=(actual - expected).days,
                actual_delivery_date=actual,
                rng=rng,
            )
        )
        shipment_id += 1

    # Scenario C: successful recovery deliveries from stable suppliers
    for offset, sku_id in enumerate(blueprint["recovery_path_skus"]):
        supplier_id = str(sku_by_id[sku_id]["primary_supplier_id"])
        created_at = now - timedelta(days=25 + offset * 4)
        expected = created_at + timedelta(days=12)
        actual = expected - timedelta(days=rng.randint(0, 2))
        shipments.append(
            _build_shipment_record(
                shipment_id=shipment_id,
                sku_id=sku_id,
                supplier_id=supplier_id,
                origin_region=str(supplier_by_id[supplier_id]["region"]),
                destination_warehouse=str(sku_by_id[sku_id]["warehouse_region"]),
                quantity=rng.randint(140, 300),
                created_at=created_at,
                expected_delivery_date=expected,
                status="Delivered",
                delay_days=0,
                actual_delivery_date=actual,
                rng=rng,
            )
        )
        shipment_id += 1

    delayed_target = 90
    delayed_recent_target = 54
    current_delayed = sum(1 for shipment in shipments if shipment["status"] == "Delayed")
    current_delayed_recent = sum(
        1
        for shipment in shipments
        if shipment["status"] == "Delayed"
        and datetime.fromisoformat(str(shipment["created_at"])) >= now - timedelta(days=30)
    )

    while len(shipments) < 500:
        sku = rng.choice(skus)
        supplier_id = str(sku["primary_supplier_id"])
        supplier = supplier_by_id[supplier_id]
        status_roll = rng.random()
        status = "Delivered"
        delay_days = 0
        actual_delivery_date: datetime | None = None

        created_days_ago = rng.randint(1, 90)
        if current_delayed < delayed_target and current_delayed_recent < delayed_recent_target:
            created_days_ago = rng.randint(1, 30)
        created_at = now - timedelta(days=created_days_ago, hours=rng.randint(1, 20))
        expected = created_at + timedelta(days=rng.randint(7, 35))

        if current_delayed < delayed_target and status_roll < 0.18:
            status = "Delayed"
            delay_days = rng.randint(4, 16)
            current_delayed += 1
            if created_at >= now - timedelta(days=30):
                current_delayed_recent += 1
            if supplier["region"] == "Asia-Pacific":
                delay_days = max(delay_days, rng.randint(6, 14))
            if str(sku["warehouse_region"]) == "North America" and created_at >= now - timedelta(days=30):
                delay_days = max(delay_days, rng.randint(5, 12))
        elif status_roll < 0.32:
            status = "In Transit"
        elif status_roll < 0.36:
            status = "Cancelled"
        else:
            actual_delivery_date = expected + timedelta(days=rng.randint(0, 3))
            delay_days = max(0, (actual_delivery_date - expected).days)

        shipments.append(
            _build_shipment_record(
                shipment_id=shipment_id,
                sku_id=str(sku["sku_id"]),
                supplier_id=supplier_id,
                origin_region=str(supplier["region"]),
                destination_warehouse=str(sku["warehouse_region"]),
                quantity=rng.randint(40, 460),
                created_at=created_at,
                expected_delivery_date=expected,
                status=status,
                delay_days=delay_days if status != "Cancelled" else 0,
                actual_delivery_date=actual_delivery_date if status == "Delivered" else None,
                rng=rng,
            )
        )
        shipment_id += 1

    return shipments[:500]
