"""Risk event generation for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random

SKURecord = dict[str, int | float | str | bool]
SupplierRecord = dict[str, int | float | str | bool]
RiskEventRecord = dict[str, int | float | str | bool | None]
ScenarioBlueprint = dict[str, list[str]]

EVENT_TARGETS = {
    "Shipment Delay": 130,
    "Port Congestion": 90,
    "Supplier Quality Failure": 80,
    "Geopolitical Disruption": 70,
    "Weather / Natural Disaster": 80,
    "Demand Spike / Stockout": 50,
}


def _build_event(
    event_id: int,
    event_type: str,
    severity: str,
    region: str,
    description: str,
    started_at: datetime,
    impact_score: int,
    affected_supplier_id: str | None = None,
    affected_sku_id: str | None = None,
    resolved_at: datetime | None = None,
) -> RiskEventRecord:
    return {
        "event_id": f"EVT-{event_id:05d}",
        "event_type": event_type,
        "severity": severity,
        "affected_supplier_id": affected_supplier_id,
        "affected_sku_id": affected_sku_id,
        "region": region,
        "description": description,
        "started_at": started_at.isoformat(),
        "resolved_at": resolved_at.isoformat() if resolved_at is not None else None,
        "impact_score": impact_score,
        "is_ongoing": resolved_at is None,
    }


def generate_risk_events(
    skus: list[SKURecord],
    suppliers: list[SupplierRecord],
    blueprint: ScenarioBlueprint,
    seed: int = 42,
) -> list[RiskEventRecord]:
    """Generate five hundred risk events with the required type and time clustering."""

    rng = Random(seed + 404)
    now = datetime(2026, 4, 15, 13, 0, tzinfo=timezone.utc)
    sku_by_id = {str(sku["sku_id"]): sku for sku in skus}
    supplier_by_id = {str(supplier["supplier_id"]): supplier for supplier in suppliers}
    remaining = dict(EVENT_TARGETS)
    events: list[RiskEventRecord] = []
    event_id = 1

    for sku_id in blueprint["perfect_storm_skus"]:
        supplier_id = str(sku_by_id[sku_id]["primary_supplier_id"])
        started_at = now - timedelta(days=rng.randint(2, 10))
        events.append(
            _build_event(
                event_id=event_id,
                event_type="Demand Spike / Stockout",
                severity="Critical",
                region=str(sku_by_id[sku_id]["warehouse_region"]),
                description=f"Demand spike is rapidly reducing available stock for {sku_id}.",
                started_at=started_at,
                impact_score=10,
                affected_supplier_id=supplier_id,
                affected_sku_id=sku_id,
                resolved_at=None,
            )
        )
        event_id += 1
        remaining["Demand Spike / Stockout"] -= 1

    events.append(
        _build_event(
            event_id=event_id,
            event_type="Port Congestion",
            severity="Critical",
            region="Asia-Pacific",
            description="Severe berth congestion is delaying outbound semiconductor shipments from APAC ports.",
            started_at=now - timedelta(days=6),
            impact_score=9,
            affected_supplier_id=blueprint["perfect_storm_suppliers"][0],
            affected_sku_id=blueprint["perfect_storm_skus"][0],
            resolved_at=None,
        )
    )
    event_id += 1
    remaining["Port Congestion"] -= 1

    for supplier_id in blueprint["early_warning_suppliers"][:2]:
        started_at = now - timedelta(days=rng.randint(12, 24))
        events.append(
            _build_event(
                event_id=event_id,
                event_type="Supplier Quality Failure",
                severity="Medium",
                region=str(supplier_by_id[supplier_id]["region"]),
                description=f"Inspection variance detected at supplier {supplier_id}, but corrective action has been completed.",
                started_at=started_at,
                impact_score=5,
                affected_supplier_id=supplier_id,
                affected_sku_id=blueprint["early_warning_skus"][0],
                resolved_at=started_at + timedelta(days=4),
            )
        )
        event_id += 1
        remaining["Supplier Quality Failure"] -= 1

    for supplier_id in blueprint["recovery_original_suppliers"]:
        started_at = now - timedelta(days=rng.randint(45, 75))
        events.append(
            _build_event(
                event_id=event_id,
                event_type="Geopolitical Disruption",
                severity="High",
                region="Asia-Pacific",
                description=f"Trade controls temporarily affected supplier {supplier_id} before the network switched to a backup source.",
                started_at=started_at,
                impact_score=8,
                affected_supplier_id=supplier_id,
                affected_sku_id=blueprint["recovery_path_skus"][0],
                resolved_at=started_at + timedelta(days=12),
            )
        )
        event_id += 1
        remaining["Geopolitical Disruption"] -= 1

    geopolitical_ongoing_left = 3
    recent_clustered_types = {"Shipment Delay", "Port Congestion", "Weather / Natural Disaster"}

    while len(events) < 500:
        event_type = next(event for event, count in remaining.items() if count > 0)
        remaining[event_type] -= 1

        severity = rng.choice(["Low", "Medium", "High", "Critical"])
        if event_type in {"Port Congestion", "Geopolitical Disruption"}:
            severity = rng.choice(["High", "Critical"])
        elif event_type == "Demand Spike / Stockout":
            severity = rng.choice(["Medium", "High", "Critical"])

        if event_type in recent_clustered_types and rng.random() < 0.7:
            started_at = now - timedelta(days=rng.randint(1, 30), hours=rng.randint(1, 18))
        else:
            started_at = now - timedelta(days=rng.randint(1, 90), hours=rng.randint(1, 18))

        region = rng.choice(["Asia-Pacific", "Europe", "North America"])
        affected_supplier_id: str | None = None
        affected_sku_id: str | None = None
        description = ""
        resolved_at: datetime | None

        if event_type == "Shipment Delay":
            sku = rng.choice([sku for sku in skus if sku["status"] in {"Low", "Critical"}])
            affected_sku_id = str(sku["sku_id"])
            affected_supplier_id = str(sku["primary_supplier_id"])
            region = "Asia-Pacific" if rng.random() < 0.6 else str(sku["warehouse_region"])
            description = f"Shipment slippage is affecting replenishment timing for {affected_sku_id}."
            resolved_at = None if severity in {"High", "Critical"} and started_at >= now - timedelta(days=30) else started_at + timedelta(days=rng.randint(2, 8))
        elif event_type == "Port Congestion":
            sku = rng.choice([sku for sku in skus if sku["category"] == "Semiconductors"])
            affected_sku_id = str(sku["sku_id"])
            affected_supplier_id = str(sku["primary_supplier_id"])
            region = "Asia-Pacific"
            description = "Port congestion is slowing departures for high-value APAC-origin supply lanes."
            resolved_at = None if started_at >= now - timedelta(days=18) else started_at + timedelta(days=rng.randint(5, 14))
        elif event_type == "Supplier Quality Failure":
            supplier = rng.choice(suppliers)
            affected_supplier_id = str(supplier["supplier_id"])
            region = str(supplier["region"])
            description = f"Quality escape detected in a recent lot from {supplier['name']}."
            resolved_at = started_at + timedelta(days=rng.randint(1, 10))
        elif event_type == "Geopolitical Disruption":
            supplier = rng.choice([supplier for supplier in suppliers if supplier["region"] == "Asia-Pacific"])
            affected_supplier_id = str(supplier["supplier_id"])
            region = str(supplier["region"])
            description = f"Regional policy and trade friction is increasing uncertainty for supplier {supplier['supplier_id']}."
            if geopolitical_ongoing_left > 0:
                resolved_at = None
                geopolitical_ongoing_left -= 1
            else:
                resolved_at = started_at + timedelta(days=rng.randint(6, 18))
        elif event_type == "Weather / Natural Disaster":
            sku = rng.choice(skus)
            affected_sku_id = str(sku["sku_id"])
            affected_supplier_id = str(sku["primary_supplier_id"])
            region = "North America" if started_at >= now - timedelta(days=30) else rng.choice(["North America", "Europe"])
            description = f"Weather disruption is affecting inbound handling for {affected_sku_id}."
            resolved_at = None if severity == "Critical" and started_at >= now - timedelta(days=14) else started_at + timedelta(days=rng.randint(2, 7))
        else:
            sku = rng.choice([sku for sku in skus if sku["status"] in {"Low", "Critical"}])
            affected_sku_id = str(sku["sku_id"])
            affected_supplier_id = str(sku["primary_supplier_id"])
            region = str(sku["warehouse_region"])
            description = f"Demand acceleration is pushing {affected_sku_id} toward a stockout threshold."
            resolved_at = None if severity in {"High", "Critical"} else started_at + timedelta(days=rng.randint(1, 4))

        events.append(
            _build_event(
                event_id=event_id,
                event_type=event_type,
                severity=severity,
                region=region,
                description=description,
                started_at=started_at,
                impact_score=rng.randint(1, 10),
                affected_supplier_id=affected_supplier_id,
                affected_sku_id=affected_sku_id,
                resolved_at=resolved_at,
            )
        )
        event_id += 1

    return events[:500]
