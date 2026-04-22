"""Production-safe demo seeding for SENTINEL.

This script refreshes the mock-data dataset used by the Day 5-18 agents and
then inserts any missing summary/workflow rows into the configured database.
It is intentionally idempotent: existing rows are left untouched.

Run from repo root:
    python -m backend.seed

Run from inside /backend:
    python seed.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(BACKEND_DIR / ".env")

from backend.database import AsyncSessionLocal, init_db  # noqa: E402
from backend.models.decision_workflow import AuditLogEntry, DecisionCardStatus  # noqa: E402
from backend.models.inventory import Inventory  # noqa: E402
from backend.models.supplier import Supplier  # noqa: E402
from backend.services.orchestrator import OrchestratorService  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)

DATASET_FILE = BACKEND_DIR / "mock_data" / "generated_dataset.json"
DEMO_USER_ID = "demo_pm"


@dataclass(frozen=True)
class InsertStats:
    """Track how many rows were inserted versus skipped."""

    inserted: int = 0
    skipped: int = 0


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp without microseconds."""

    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(value: datetime) -> str:
    """Serialize UTC datetimes consistently for dataset JSON."""

    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _supplier(
    *,
    supplier_id: str,
    name: str,
    country: str,
    region: str,
    specialization: str,
    risk_score: float,
    risk_tier: str,
    on_time_delivery_pct: float,
    lead_time_variance_days: float,
    contact_email: str,
    risk_factors: Sequence[str] | None = None,
) -> dict[str, object]:
    tier_map = {"Critical": 3, "Elevated": 2, "Guarded": 1, "Low": 0}
    created_at = datetime(2024, 1, 4, 8, 0, tzinfo=timezone.utc)
    updated_at = created_at + timedelta(days=146)
    return {
        "supplier_id": supplier_id,
        "name": name,
        "region": region,
        "country": country,
        "risk_score": risk_score,
        "on_time_delivery_pct": on_time_delivery_pct,
        "lead_time_variance_days": lead_time_variance_days,
        "status": risk_tier,
        "tier": tier_map.get(risk_tier, 0),
        "specialization": specialization,
        "contact_email": contact_email,
        "active_since_year": 2016,
        "created_at": iso(created_at),
        "updated_at": iso(updated_at),
        "risk_factors": list(risk_factors or []),
    }


def _sku(
    *,
    sku_id: str,
    product_name: str,
    category: str,
    unit_cost_usd: float,
    lead_time_days: int,
    reorder_point: int,
    primary_supplier_id: str,
    warehouse_region: str,
    status: str,
    is_strategic: bool,
) -> dict[str, object]:
    return {
        "sku_id": sku_id,
        "product_name": product_name,
        "category": category,
        "unit_cost_usd": unit_cost_usd,
        "lead_time_days": lead_time_days,
        "reorder_point": reorder_point,
        "primary_supplier_id": primary_supplier_id,
        "warehouse_region": warehouse_region,
        "status": status,
        "is_strategic": is_strategic,
    }


def _inventory(
    *,
    inventory_id: str,
    sku_id: str,
    warehouse_region: str,
    current_stock: int,
    avg_daily_demand: float,
    last_updated: datetime,
) -> dict[str, object]:
    available_stock = max(current_stock, 0)
    days_of_supply = 0.0 if avg_daily_demand <= 0 else round(current_stock / avg_daily_demand, 1)
    return {
        "inventory_id": inventory_id,
        "sku_id": sku_id,
        "warehouse_region": warehouse_region,
        "current_stock": current_stock,
        "reserved_stock": 0,
        "available_stock": available_stock,
        "last_updated": iso(last_updated),
        "avg_daily_demand": avg_daily_demand,
        "days_of_supply": days_of_supply,
    }


def _shipment(
    *,
    shipment_id: str,
    sku_id: str,
    supplier_id: str,
    origin_region: str,
    destination_warehouse: str,
    quantity: int,
    created_at: datetime,
    transit_days: int,
    late: bool = False,
    delay_days: int = 0,
) -> dict[str, object]:
    expected_delivery = created_at + timedelta(days=transit_days)
    actual_delivery = None
    status = "Delayed" if late else "Delivered"
    if not late:
        actual_delivery = expected_delivery - timedelta(days=1)
    return {
        "shipment_id": shipment_id,
        "sku_id": sku_id,
        "supplier_id": supplier_id,
        "origin_region": origin_region,
        "destination_warehouse": destination_warehouse,
        "quantity": quantity,
        "expected_delivery_date": iso(expected_delivery),
        "actual_delivery_date": iso(actual_delivery) if actual_delivery is not None else None,
        "status": status,
        "delay_days": delay_days if late else 0,
        "carrier": "DHL Global Forwarding",
        "created_at": iso(created_at),
    }


def _risk_event(
    *,
    event_id: str,
    event_type: str,
    severity: str,
    description: str,
    started_at: datetime,
    affected_supplier_id: str | None = None,
    affected_sku_id: str | None = None,
    region: str,
    impact_score: int,
    is_ongoing: bool = True,
    resolved_at: datetime | None = None,
) -> dict[str, object]:
    return {
        "event_id": event_id,
        "event_type": event_type,
        "severity": severity,
        "affected_supplier_id": affected_supplier_id,
        "affected_sku_id": affected_sku_id,
        "region": region,
        "description": description,
        "started_at": iso(started_at),
        "resolved_at": iso(resolved_at) if resolved_at is not None else None,
        "impact_score": impact_score,
        "is_ongoing": is_ongoing,
    }


def build_demo_dataset(reference_time: datetime) -> dict[str, object]:
    """Build the deterministic Day 19 demo dataset for the mock-data engine."""

    suppliers = [
        _supplier(
            supplier_id="SUP-001",
            name="Manila Polymer Solutions",
            country="Philippines",
            region="Asia-Pacific",
            specialization="Semiconductors",
            risk_score=91.0,
            risk_tier="Critical",
            on_time_delivery_pct=54.0,
            lead_time_variance_days=11.0,
            contact_email="ops@manilapolymer.example.com",
            risk_factors=[
                "Active typhoon season",
                "Port congestion at Manila",
                "Labour dispute reported",
            ],
        ),
        _supplier(
            supplier_id="SUP-002",
            name="Shenzhen Microtech Co.",
            country="China",
            region="Asia-Pacific",
            specialization="Electronics",
            risk_score=87.0,
            risk_tier="Critical",
            on_time_delivery_pct=58.0,
            lead_time_variance_days=10.0,
            contact_email="ops@shenzhenmicrotech.example.com",
            risk_factors=[
                "Export restriction risk",
                "Factory audit overdue",
                "Single-source dependency",
            ],
        ),
        _supplier(
            supplier_id="SUP-003",
            name="Jakarta Industrial Parts",
            country="Indonesia",
            region="Asia-Pacific",
            specialization="Mechanical Assemblies",
            risk_score=68.0,
            risk_tier="Elevated",
            on_time_delivery_pct=72.0,
            lead_time_variance_days=7.0,
            contact_email="ops@jakartaindustrial.example.com",
            risk_factors=[
                "Currency volatility",
                "Logistics delays",
            ],
        ),
        _supplier(
            supplier_id="SUP-004",
            name="Colombo Textiles Ltd",
            country="Sri Lanka",
            region="Asia-Pacific",
            specialization="Raw Materials",
            risk_score=61.0,
            risk_tier="Elevated",
            on_time_delivery_pct=76.0,
            lead_time_variance_days=6.0,
            contact_email="ops@colombotextiles.example.com",
            risk_factors=[
                "Port strike - partially resolved",
            ],
        ),
        _supplier(
            supplier_id="SUP-005",
            name="Sonora Assembly Industries",
            country="Mexico",
            region="North America",
            specialization="Semiconductors",
            risk_score=22.0,
            risk_tier="Low",
            on_time_delivery_pct=96.0,
            lead_time_variance_days=2.0,
            contact_email="ops@sonoraassembly.example.com",
        ),
        _supplier(
            supplier_id="SUP-006",
            name="Munich Precision GmbH",
            country="Germany",
            region="Europe",
            specialization="Electronics",
            risk_score=18.0,
            risk_tier="Low",
            on_time_delivery_pct=97.0,
            lead_time_variance_days=1.0,
            contact_email="ops@munichprecision.example.com",
        ),
        _supplier(
            supplier_id="SUP-007",
            name="Ontario Components Inc",
            country="Canada",
            region="North America",
            specialization="Semiconductors",
            risk_score=31.0,
            risk_tier="Guarded",
            on_time_delivery_pct=90.0,
            lead_time_variance_days=3.0,
            contact_email="ops@ontariocomponents.example.com",
        ),
        _supplier(
            supplier_id="SUP-008",
            name="Sao Paulo Logistics SA",
            country="Brazil",
            region="South America",
            specialization="Raw Materials",
            risk_score=29.0,
            risk_tier="Guarded",
            on_time_delivery_pct=89.0,
            lead_time_variance_days=4.0,
            contact_email="ops@saopaulologistics.example.com",
        ),
    ]

    skus = [
        _sku(
            sku_id="SKU-1001",
            product_name="48V DC Motor Controller PCB 1",
            category="Semiconductors",
            unit_cost_usd=559.66,
            lead_time_days=50,
            reorder_point=3295,
            primary_supplier_id="SUP-001",
            warehouse_region="APAC",
            status="Critical",
            is_strategic=True,
        ),
        _sku(
            sku_id="SKU-1002",
            product_name="Industrial Servo Driver Board 1",
            category="Electronics",
            unit_cost_usd=312.50,
            lead_time_days=35,
            reorder_point=1200,
            primary_supplier_id="SUP-002",
            warehouse_region="APAC",
            status="Critical",
            is_strategic=True,
        ),
        _sku(
            sku_id="SKU-1003",
            product_name="High-Temp Polymer Housing 1",
            category="Semiconductors",
            unit_cost_usd=88.40,
            lead_time_days=42,
            reorder_point=2100,
            primary_supplier_id="SUP-001",
            warehouse_region="APAC",
            status="Critical",
            is_strategic=True,
        ),
        _sku(
            sku_id="SKU-1004",
            product_name="Precision Bearing Assembly 1",
            category="Mechanical Assemblies",
            unit_cost_usd=145.00,
            lead_time_days=21,
            reorder_point=2000,
            primary_supplier_id="SUP-003",
            warehouse_region="EMEA",
            status="High",
            is_strategic=True,
        ),
        _sku(
            sku_id="SKU-1005",
            product_name="Copper Winding Wire 2mm",
            category="Raw Materials",
            unit_cost_usd=12.30,
            lead_time_days=18,
            reorder_point=8000,
            primary_supplier_id="SUP-004",
            warehouse_region="EMEA",
            status="High",
            is_strategic=True,
        ),
        _sku(
            sku_id="SKU-1006",
            product_name="Standard M8 Fastener Kit",
            category="Mechanical Assemblies",
            unit_cost_usd=18.50,
            lead_time_days=14,
            reorder_point=700,
            primary_supplier_id="SUP-005",
            warehouse_region="AMER",
            status="In Stock",
            is_strategic=False,
        ),
        _sku(
            sku_id="SKU-1007",
            product_name="PCB Mounting Bracket 40mm",
            category="Electronics",
            unit_cost_usd=42.00,
            lead_time_days=14,
            reorder_point=620,
            primary_supplier_id="SUP-006",
            warehouse_region="EMEA",
            status="In Stock",
            is_strategic=False,
        ),
        _sku(
            sku_id="SKU-1008",
            product_name="Logic Gate IC Array",
            category="Semiconductors",
            unit_cost_usd=47.00,
            lead_time_days=14,
            reorder_point=950,
            primary_supplier_id="SUP-007",
            warehouse_region="AMER",
            status="In Stock",
            is_strategic=False,
        ),
        _sku(
            sku_id="SKU-1009",
            product_name="HDPE Pellets Grade 5",
            category="Raw Materials",
            unit_cost_usd=15.00,
            lead_time_days=14,
            reorder_point=1100,
            primary_supplier_id="SUP-008",
            warehouse_region="AMER",
            status="In Stock",
            is_strategic=False,
        ),
        _sku(
            sku_id="SKU-1010",
            product_name="Thermal Interface Pad 50W",
            category="Electronics",
            unit_cost_usd=33.00,
            lead_time_days=14,
            reorder_point=780,
            primary_supplier_id="SUP-006",
            warehouse_region="APAC",
            status="In Stock",
            is_strategic=False,
        ),
    ]

    inventory = [
        _inventory(
            inventory_id="INV-0001",
            sku_id="SKU-1001",
            warehouse_region="APAC",
            current_stock=0,
            avg_daily_demand=41.7,
            last_updated=reference_time - timedelta(hours=2),
        ),
        _inventory(
            inventory_id="INV-0002",
            sku_id="SKU-1002",
            warehouse_region="APAC",
            current_stock=180,
            avg_daily_demand=28.0,
            last_updated=reference_time - timedelta(hours=3),
        ),
        _inventory(
            inventory_id="INV-0003",
            sku_id="SKU-1003",
            warehouse_region="APAC",
            current_stock=420,
            avg_daily_demand=55.0,
            last_updated=reference_time - timedelta(hours=3),
        ),
        _inventory(
            inventory_id="INV-0004",
            sku_id="SKU-1004",
            warehouse_region="EMEA",
            current_stock=1050,
            avg_daily_demand=38.0,
            last_updated=reference_time - timedelta(hours=4),
        ),
        _inventory(
            inventory_id="INV-0005",
            sku_id="SKU-1005",
            warehouse_region="EMEA",
            current_stock=6200,
            avg_daily_demand=210.0,
            last_updated=reference_time - timedelta(hours=5),
        ),
        _inventory(
            inventory_id="INV-0006",
            sku_id="SKU-1006",
            warehouse_region="AMER",
            current_stock=2100,
            avg_daily_demand=24.0,
            last_updated=reference_time - timedelta(hours=6),
        ),
        _inventory(
            inventory_id="INV-0007",
            sku_id="SKU-1007",
            warehouse_region="EMEA",
            current_stock=1860,
            avg_daily_demand=36.0,
            last_updated=reference_time - timedelta(hours=6),
        ),
        _inventory(
            inventory_id="INV-0008",
            sku_id="SKU-1008",
            warehouse_region="AMER",
            current_stock=2850,
            avg_daily_demand=42.0,
            last_updated=reference_time - timedelta(hours=7),
        ),
        _inventory(
            inventory_id="INV-0009",
            sku_id="SKU-1009",
            warehouse_region="AMER",
            current_stock=3300,
            avg_daily_demand=63.0,
            last_updated=reference_time - timedelta(hours=7),
        ),
        _inventory(
            inventory_id="INV-0010",
            sku_id="SKU-1010",
            warehouse_region="APAC",
            current_stock=2340,
            avg_daily_demand=29.0,
            last_updated=reference_time - timedelta(hours=8),
        ),
    ]

    shipment_specs = {
        "SUP-001": [
            ("SKU-1001", True),
            ("SKU-1001", True),
            ("SKU-1001", True),
            ("SKU-1003", True),
            ("SKU-1003", True),
            ("SKU-1003", True),
            ("SKU-1001", True),
            ("SKU-1003", False),
            ("SKU-1001", False),
        ],
        "SUP-002": [
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", True),
            ("SKU-1002", False),
            ("SKU-1002", False),
        ],
        "SUP-003": [
            ("SKU-1004", True),
            ("SKU-1004", True),
            ("SKU-1004", True),
            ("SKU-1004", True),
            ("SKU-1004", False),
            ("SKU-1004", False),
            ("SKU-1004", False),
            ("SKU-1004", False),
        ],
        "SUP-004": [
            ("SKU-1005", True),
            ("SKU-1005", True),
            ("SKU-1005", True),
            ("SKU-1005", False),
            ("SKU-1005", False),
            ("SKU-1005", False),
            ("SKU-1005", False),
            ("SKU-1005", False),
        ],
        "SUP-005": [
            ("SKU-1006", False),
            ("SKU-1006", False),
            ("SKU-1006", False),
            ("SKU-1006", False),
            ("SKU-1006", False),
            ("SKU-1006", True),
        ],
        "SUP-006": [
            ("SKU-1007", False),
            ("SKU-1007", False),
            ("SKU-1007", False),
            ("SKU-1010", False),
            ("SKU-1010", False),
            ("SKU-1010", True),
        ],
        "SUP-007": [
            ("SKU-1008", True),
            ("SKU-1008", True),
            ("SKU-1008", True),
            ("SKU-1008", True),
            ("SKU-1008", False),
            ("SKU-1008", False),
            ("SKU-1008", False),
            ("SKU-1008", False),
        ],
        "SUP-008": [
            ("SKU-1009", True),
            ("SKU-1009", True),
            ("SKU-1009", False),
            ("SKU-1009", False),
            ("SKU-1009", False),
            ("SKU-1009", False),
        ],
    }

    supplier_lookup = {item["supplier_id"]: item for item in suppliers}
    sku_lookup = {item["sku_id"]: item for item in skus}
    shipments: list[dict[str, object]] = []
    shipment_counter = 1
    for supplier_id, entries in shipment_specs.items():
        supplier = supplier_lookup[supplier_id]
        for index, (sku_id, late) in enumerate(entries, start=1):
            sku = sku_lookup[sku_id]
            shipments.append(
                _shipment(
                    shipment_id=f"SHP-{shipment_counter:05d}",
                    sku_id=sku_id,
                    supplier_id=supplier_id,
                    origin_region=str(supplier["region"]),
                    destination_warehouse=str(sku["warehouse_region"]),
                    quantity=200 + (shipment_counter * 7),
                    created_at=reference_time - timedelta(days=6 * index),
                    transit_days=16 if str(supplier["region"]) == "Asia-Pacific" else 10,
                    late=late,
                    delay_days=8 if late else 0,
                )
            )
            shipment_counter += 1

    risk_events = [
        _risk_event(
            event_id="EVT-00001",
            event_type="Weather disruption",
            severity="Critical",
            description="Active typhoon season is disrupting exports from Manila.",
            started_at=reference_time - timedelta(days=4),
            affected_supplier_id="SUP-001",
            affected_sku_id="SKU-1001",
            region="APAC",
            impact_score=10,
        ),
        _risk_event(
            event_id="EVT-00002",
            event_type="Port congestion",
            severity="High",
            description="Port congestion at Manila is delaying outbound containers.",
            started_at=reference_time - timedelta(days=6),
            affected_supplier_id="SUP-001",
            affected_sku_id="SKU-1003",
            region="APAC",
            impact_score=9,
        ),
        _risk_event(
            event_id="EVT-00003",
            event_type="Labour dispute",
            severity="High",
            description="Labour dispute reported at Manila Polymer Solutions.",
            started_at=reference_time - timedelta(days=8),
            affected_supplier_id="SUP-001",
            region="APAC",
            impact_score=8,
        ),
        _risk_event(
            event_id="EVT-00004",
            event_type="Trade restriction",
            severity="Critical",
            description="Export restriction risk is pressuring Shenzhen Microtech supply lanes.",
            started_at=reference_time - timedelta(days=5),
            affected_supplier_id="SUP-002",
            affected_sku_id="SKU-1002",
            region="APAC",
            impact_score=10,
        ),
        _risk_event(
            event_id="EVT-00005",
            event_type="Audit backlog",
            severity="High",
            description="Factory audit overdue at Shenzhen Microtech Co.",
            started_at=reference_time - timedelta(days=9),
            affected_supplier_id="SUP-002",
            region="APAC",
            impact_score=8,
        ),
        _risk_event(
            event_id="EVT-00006",
            event_type="Logistics delay",
            severity="Medium",
            description="Jakarta outbound freight is trending slower than plan.",
            started_at=reference_time - timedelta(days=7),
            affected_supplier_id="SUP-003",
            affected_sku_id="SKU-1004",
            region="APAC",
            impact_score=6,
        ),
        _risk_event(
            event_id="EVT-00007",
            event_type="Port strike",
            severity="Medium",
            description="Port strike in Colombo is partially resolved but still affecting raw material flow.",
            started_at=reference_time - timedelta(days=5),
            affected_supplier_id="SUP-004",
            affected_sku_id="SKU-1005",
            region="APAC",
            impact_score=5,
        ),
        _risk_event(
            event_id="EVT-00008",
            event_type="Demand spike",
            severity="Critical",
            description="Demand spike is rapidly reducing available stock for SKU-1001.",
            started_at=reference_time - timedelta(days=3),
            affected_supplier_id="SUP-001",
            affected_sku_id="SKU-1001",
            region="APAC",
            impact_score=10,
        ),
        _risk_event(
            event_id="EVT-00009",
            event_type="Demand spike",
            severity="High",
            description="Accelerating order intake is compressing inventory coverage for SKU-1002.",
            started_at=reference_time - timedelta(days=2),
            affected_supplier_id="SUP-002",
            affected_sku_id="SKU-1002",
            region="APAC",
            impact_score=8,
        ),
        _risk_event(
            event_id="EVT-00010",
            event_type="Stock pressure",
            severity="High",
            description="High-temperature polymer housing demand is staying elevated above plan.",
            started_at=reference_time - timedelta(days=4),
            affected_supplier_id="SUP-001",
            affected_sku_id="SKU-1003",
            region="APAC",
            impact_score=7,
        ),
    ]

    scenarios = {
        "perfect_storm": {
            "name": "Perfect Storm",
            "story": "Critical APAC suppliers are under weather, port, and trade pressure while hero SKUs burn through stock.",
            "sku_ids": ["SKU-1001", "SKU-1002", "SKU-1003"],
            "supplier_ids": ["SUP-001", "SUP-002"],
            "shipment_ids": [item["shipment_id"] for item in shipments if item["supplier_id"] in {"SUP-001", "SUP-002"}],
            "risk_event_ids": ["EVT-00001", "EVT-00002", "EVT-00003", "EVT-00004", "EVT-00005", "EVT-00008", "EVT-00009", "EVT-00010"],
        },
        "recovery_path": {
            "name": "Recovery Path",
            "story": "Healthy suppliers in North America and Europe provide lower-risk backup options for the PM demo.",
            "sku_ids": ["SKU-1006", "SKU-1007", "SKU-1010"],
            "supplier_ids": ["SUP-005", "SUP-006", "SUP-007"],
            "shipment_ids": [item["shipment_id"] for item in shipments if item["supplier_id"] in {"SUP-005", "SUP-006", "SUP-007"}],
            "risk_event_ids": [],
        },
    }

    return {
        "metadata": {
            "seed": 20260421,
            "generated_at": iso(reference_time),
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


def write_dataset_file(dataset: dict[str, object]) -> None:
    """Persist the handcrafted demo dataset to the existing mock-data path."""

    DATASET_FILE.write_text(json.dumps(dataset, indent=2), encoding="utf-8")


async def _seed_suppliers(session, dataset: dict[str, object]) -> InsertStats:
    inserted = 0
    skipped = 0
    for supplier_data in dataset["suppliers"]:  # type: ignore[index]
        supplier_data = dict(supplier_data)
        existing = await session.scalar(
            select(Supplier).where(Supplier.supplier_id == str(supplier_data["supplier_id"]))
        )
        if existing is not None:
            skipped += 1
            continue

        session.add(
            Supplier(
                supplier_id=str(supplier_data["supplier_id"]),
                name=str(supplier_data["name"]),
                region=str(supplier_data["region"]),
                risk_score=float(supplier_data["risk_score"]),
                on_time_delivery_pct=float(supplier_data["on_time_delivery_pct"]),
                lead_time_variance=float(supplier_data["lead_time_variance_days"]),
                status=str(supplier_data["status"]),
                created_at=datetime.fromisoformat(str(supplier_data["created_at"])),
                updated_at=datetime.fromisoformat(str(supplier_data["updated_at"])),
            )
        )
        inserted += 1

    return InsertStats(inserted=inserted, skipped=skipped)


async def _seed_inventory(session, dataset: dict[str, object]) -> InsertStats:
    inserted = 0
    skipped = 0
    sku_lookup = {str(item["sku_id"]): item for item in dataset["skus"]}  # type: ignore[index]
    for inventory_row in dataset["inventory"]:  # type: ignore[index]
        inventory_row = dict(inventory_row)
        sku_id = str(inventory_row["sku_id"])
        sku = dict(sku_lookup[sku_id])
        existing = await session.scalar(select(Inventory).where(Inventory.sku_id == sku_id))
        if existing is not None:
            skipped += 1
            continue

        session.add(
            Inventory(
                sku_id=sku_id,
                product_name=str(sku["product_name"]),
                category=str(sku["category"]),
                current_stock=int(inventory_row["current_stock"]),
                reorder_point=int(sku["reorder_point"]),
                lead_time_days=int(sku["lead_time_days"]),
                status=str(sku["status"]),
                created_at=datetime.fromisoformat(str(dataset["metadata"]["generated_at"])),  # type: ignore[index]
                updated_at=datetime.fromisoformat(str(inventory_row["last_updated"])),
            )
        )
        inserted += 1

    return InsertStats(inserted=inserted, skipped=skipped)


async def _seed_decision_workflow(
    session,
    *,
    cards_by_sku: dict[str, dict[str, object]],
    reference_time: datetime,
) -> tuple[InsertStats, InsertStats]:
    inserted_status = 0
    skipped_status = 0
    inserted_audit = 0
    skipped_audit = 0

    plan = [
        ("SKU-1001", "pending", reference_time - timedelta(hours=2), None),
        ("SKU-1002", "pending", reference_time - timedelta(hours=5), None),
        ("SKU-1003", "pending", reference_time - timedelta(hours=12), None),
        ("SKU-1004", "approved", reference_time - timedelta(hours=18), "Approved during procurement stand-up."),
        ("SKU-1005", "rejected", reference_time - timedelta(hours=30), "Existing buffer stock held for Q2 demand review."),
    ]

    for sku_id, state, timestamp, reason in plan:
        card_payload = cards_by_sku.get(sku_id)
        if card_payload is None:
            raise RuntimeError(f"Expected orchestrator card for {sku_id}, but none was generated by the seeded dataset.")

        card_id = str(card_payload["card_id"])
        existing_status = await session.scalar(
            select(DecisionCardStatus).where(DecisionCardStatus.card_id == card_id)
        )
        if existing_status is None:
            mock_po_id = f"PO-{card_id}-{timestamp.strftime('%Y%m%d')}" if state == "approved" else None
            execution_reference = f"EXEC-{card_id}" if state == "approved" else None
            session.add(
                DecisionCardStatus(
                    card_id=card_id,
                    current_state=state,
                    created_at=timestamp,
                    updated_at=timestamp,
                    defer_until=None,
                    escalated_to=None,
                    mock_po_id=mock_po_id,
                    execution_reference=execution_reference,
                )
            )
            inserted_status += 1
        else:
            skipped_status += 1

        if state == "pending":
            continue

        existing_audit = await session.scalar(
            select(AuditLogEntry).where(
                AuditLogEntry.card_id == card_id,
                AuditLogEntry.action == state,
                AuditLogEntry.user_id == DEMO_USER_ID,
            )
        )
        if existing_audit is not None:
            skipped_audit += 1
            continue

        mock_po_id = f"PO-{card_id}-{timestamp.strftime('%Y%m%d')}" if state == "approved" else None
        execution_reference = f"EXEC-{card_id}" if state == "approved" else None
        session.add(
            AuditLogEntry(
                card_id=card_id,
                action=state,
                from_state="pending",
                user_id=DEMO_USER_ID,
                reason=reason,
                escalated_to=None,
                defer_until=None,
                defer_days=None,
                card_snapshot=json.dumps(card_payload, sort_keys=True),
                agent_snapshot=json.dumps(
                    {
                        key: card_payload.get(key)
                        for key in (
                            "agents_used",
                            "warnings",
                            "demand_trend",
                            "supplier_risk_score",
                            "top_supplier_reasons",
                            "forecast_confidence",
                            "priority_score",
                            "confidence_score",
                            "recommended_action",
                        )
                    },
                    sort_keys=True,
                ),
                mock_po_id=mock_po_id,
                timestamp=timestamp,
            )
        )
        inserted_audit += 1

    return InsertStats(inserted=inserted_status, skipped=skipped_status), InsertStats(
        inserted=inserted_audit,
        skipped=skipped_audit,
    )


async def seed_demo_database() -> None:
    """Write the Day 19 demo dataset and seed any missing DB rows."""

    reference_time = utc_now()
    dataset = build_demo_dataset(reference_time=reference_time)

    print("Seeding SENTINEL demo database...")
    write_dataset_file(dataset)

    import backend.models.inventory  # noqa: F401
    import backend.models.supplier  # noqa: F401
    import backend.models.decision_workflow  # noqa: F401

    await init_db()

    orchestrator = OrchestratorService()
    result = await orchestrator.run()
    cards_by_sku = {str(card.sku_id): card.model_dump(mode="json") for card in result.cards}
    for expected_sku in ("SKU-1001", "SKU-1002", "SKU-1003", "SKU-1004", "SKU-1005"):
        if expected_sku not in cards_by_sku:
            raise RuntimeError(
                f"Seed validation failed: orchestrator did not generate a decision card for {expected_sku}."
            )

    async with AsyncSessionLocal() as session:
        supplier_stats = await _seed_suppliers(session, dataset)
        inventory_stats = await _seed_inventory(session, dataset)
        status_stats, audit_stats = await _seed_decision_workflow(
            session,
            cards_by_sku=cards_by_sku,
            reference_time=reference_time,
        )
        await session.commit()

    dataset_counts = dataset["metadata"]["counts"]  # type: ignore[index]
    print(
        "Dataset file refreshed - "
        f"{dataset_counts['suppliers']} suppliers, "
        f"{dataset_counts['skus']} SKUs, "
        f"{dataset_counts['inventory']} inventory rows, "
        f"{dataset_counts['shipments']} shipments, "
        f"{dataset_counts['risk_events']} risk events."
    )
    print(f"Suppliers     inserted={supplier_stats.inserted} skipped={supplier_stats.skipped}")
    print(f"Inventory     inserted={inventory_stats.inserted} skipped={inventory_stats.skipped}")
    print(f"Card status   inserted={status_stats.inserted} skipped={status_stats.skipped}")
    print(f"Audit log     inserted={audit_stats.inserted} skipped={audit_stats.skipped}")
    print("Seed complete. Demo scenario is ready.")


if __name__ == "__main__":
    asyncio.run(seed_demo_database())
