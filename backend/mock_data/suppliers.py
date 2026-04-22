"""Supplier master data generation for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random

SupplierRecord = dict[str, int | float | str | bool]

SPECIALIZATIONS = [
    "Semiconductors",
    "Industrial Sensors",
    "Chemicals & Compounds",
    "Mechanical Assemblies",
    "Fasteners & Hardware",
    "Electrical Components",
    "Hydraulic Parts",
]

APAC_SUPPLIERS = [
    ("Shenzhen Vantec Electronics", "China"),
    ("Nagoya Precision Parts K.K.", "Japan"),
    ("Chennai Sensor Systems Pvt. Ltd.", "India"),
    ("Seoul Motion Devices", "South Korea"),
    ("Penang Circuit Materials", "Malaysia"),
    ("Taichung Micro Systems", "Taiwan"),
    ("Bangkok Assembly Works", "Thailand"),
    ("Manila Polymer Solutions", "Philippines"),
    ("Jakarta Flow Controls", "Indonesia"),
    ("Suzhou Industrial Drives", "China"),
    ("Osaka Embedded Controls", "Japan"),
    ("Singapore Applied Components", "Singapore"),
    ("Busan Electro Dynamics", "South Korea"),
    ("Pune Mechatronics Supply", "India"),
    ("Kaohsiung Logic Devices", "Taiwan"),
    ("Ho Chi Minh Sensor Labs", "Vietnam"),
    ("Kuala Lumpur Resin Works", "Malaysia"),
    ("Yokohama Precision Circuits", "Japan"),
    ("Shandong Hydraulic Motion", "China"),
    ("Bengaluru Industrial ICs", "India"),
]

EUROPE_SUPPLIERS = [
    ("Rhine Valley Components GmbH", "Germany"),
    ("Nordic Flow Systems AB", "Sweden"),
    ("Turin Motion Control S.r.l.", "Italy"),
    ("Lyon Industrial Sensors SAS", "France"),
    ("Prague Assembly Solutions", "Czech Republic"),
    ("Rotterdam Drive Modules BV", "Netherlands"),
    ("Bavaria Signaltechnik GmbH", "Germany"),
    ("Warsaw Electro Parts Sp. z o.o.", "Poland"),
    ("Bilbao Hydraulics S.L.", "Spain"),
    ("Zurich Embedded Systems AG", "Switzerland"),
    ("Helsinki Process Controls Oy", "Finland"),
    ("Brno Precision Fasteners", "Czech Republic"),
    ("Milan Power Components S.p.A.", "Italy"),
    ("Hamburg Resin Technologies", "Germany"),
    ("Copenhagen Circuit Mechanics", "Denmark"),
]

NORTH_AMERICA_SUPPLIERS = [
    ("Atlas Industrial Supply Co.", "United States"),
    ("Great Lakes Motion Systems", "United States"),
    ("Monterrey Precision Manufacturing", "Mexico"),
    ("Pacific Torque Components", "United States"),
    ("Ontario Sensor Works", "Canada"),
    ("Texas Control Modules", "United States"),
    ("Quebec Fluid Dynamics", "Canada"),
    ("Sonora Assembly Industries", "Mexico"),
    ("Carolina Industrial Fasteners", "United States"),
    ("Vancouver Electro Motion", "Canada"),
    ("Midwest Process Components", "United States"),
    ("Apex Hydraulic Systems", "United States"),
    ("Baja Precision Hardware", "Mexico"),
    ("Nova North Supply", "Canada"),
    ("Frontier Circuit Control", "United States"),
]


def _build_supplier_record(
    supplier_id: str,
    name: str,
    region: str,
    country: str,
    risk_score: int,
    status: str,
    specialization: str,
    rng: Random,
    created_at: datetime,
    healthy: bool = False,
) -> SupplierRecord:
    on_time_delivery_pct = round(rng.uniform(97.0, 99.3), 1) if healthy else round(rng.uniform(86.0, 97.8), 1)
    lead_time_variance = round(rng.uniform(0.2, 1.8), 1) if healthy else round(rng.uniform(1.0, 8.5), 1)

    if status == "Critical":
        on_time_delivery_pct = round(rng.uniform(82.0, 91.5), 1)
        lead_time_variance = round(rng.uniform(4.0, 11.5), 1)
    elif status == "Watch":
        on_time_delivery_pct = round(rng.uniform(88.5, 95.5), 1)
        lead_time_variance = round(rng.uniform(2.0, 6.0), 1)

    return {
        "supplier_id": supplier_id,
        "name": name,
        "region": region,
        "country": country,
        "risk_score": risk_score,
        "on_time_delivery_pct": on_time_delivery_pct,
        "lead_time_variance_days": lead_time_variance,
        "status": status,
        "tier": rng.choice([1, 2, 3]) if not healthy else 1,
        "specialization": specialization,
        "contact_email": f"{supplier_id.lower()}@{name.lower().replace(' ', '').replace('.', '').replace(',', '')}.com",
        "active_since_year": rng.randint(2004, 2021) if not healthy else rng.randint(2001, 2015),
        "created_at": created_at.isoformat(),
        "updated_at": (created_at + timedelta(days=rng.randint(60, 180))).isoformat(),
    }


def generate_suppliers(seed: int = 42) -> list[SupplierRecord]:
    """Generate fifty supplier records with the required risk and regional distribution."""

    rng = Random(seed)
    created_base = datetime(2024, 1, 1, 8, 0, tzinfo=timezone.utc)

    critical_scores = [98, 95, 92, 90, 88, 86, 84, 82]
    watch_scores = [78, 76, 74, 71, 69, 67, 64, 62, 60, 58, 56, 55, 53, 51, 50]
    stable_scores = [29, 28, 26, 24, 22, 21, 19, 18, 17, 16, 44, 42, 40, 38, 35, 33, 31, 15, 14, 13, 12, 10, 9, 8, 7, 6, 5]

    risk_plan: list[tuple[int, str, bool]] = []
    for score in critical_scores:
        risk_plan.append((score, "Critical", False))
    for score in watch_scores:
        risk_plan.append((score, "Watch", False))
    for index, score in enumerate(stable_scores):
        risk_plan.append((score, "Stable", index < 10))

    region_plan = (
        [("Asia-Pacific", *supplier) for supplier in APAC_SUPPLIERS]
        + [("Europe", *supplier) for supplier in EUROPE_SUPPLIERS]
        + [("North America", *supplier) for supplier in NORTH_AMERICA_SUPPLIERS]
    )

    suppliers: list[SupplierRecord] = []
    for index, (region, name, country) in enumerate(region_plan, start=1):
        risk_score, status, healthy = risk_plan[index - 1]
        specialization = SPECIALIZATIONS[(index - 1) % len(SPECIALIZATIONS)]
        if healthy:
            specialization = rng.choice(["Fasteners & Hardware", "Electrical Components", "Hydraulic Parts"])
        suppliers.append(
            _build_supplier_record(
                supplier_id=f"SUP-{index:03d}",
                name=name,
                region=region,
                country=country,
                risk_score=risk_score,
                status=status,
                specialization=specialization,
                rng=rng,
                created_at=created_base + timedelta(days=index * 3),
                healthy=healthy,
            )
        )

    return suppliers
