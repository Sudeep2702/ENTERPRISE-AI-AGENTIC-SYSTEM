"""SKU master data generation for the SENTINEL Day 5 dataset."""

from __future__ import annotations

from random import Random

from backend.mock_data.suppliers import SupplierRecord

SKURecord = dict[str, int | float | str | bool]

CATEGORY_SPECS: dict[str, dict[str, int]] = {
    "Semiconductors": {"count": 35, "min_cost": 15, "max_cost": 800, "min_lead": 45, "max_lead": 120},
    "Industrial Sensors": {"count": 30, "min_cost": 20, "max_cost": 400, "min_lead": 30, "max_lead": 90},
    "Chemicals & Compounds": {"count": 25, "min_cost": 5, "max_cost": 150, "min_lead": 14, "max_lead": 45},
    "Mechanical Assemblies": {"count": 30, "min_cost": 50, "max_cost": 2000, "min_lead": 20, "max_lead": 60},
    "Fasteners & Hardware": {"count": 25, "min_cost": 1, "max_cost": 20, "min_lead": 7, "max_lead": 21},
    "Electrical Components": {"count": 30, "min_cost": 2, "max_cost": 500, "min_lead": 21, "max_lead": 75},
    "Hydraulic Parts": {"count": 25, "min_cost": 30, "max_cost": 600, "min_lead": 25, "max_lead": 55},
}

WAREHOUSE_REGIONS = ["APAC", "Europe", "North America"]

PRODUCT_PATTERNS: dict[str, list[str]] = {
    "Semiconductors": [
        "48V DC Motor Controller PCB",
        "IGBT Gate Driver IC",
        "Embedded Logic Control SoC",
        "High-Speed Interface ASIC",
        "Industrial Power MOSFET Module",
        "Servo Control Signal Processor",
        "Edge Compute Diagnostics MCU",
    ],
    "Industrial Sensors": [
        "M12 Hall Effect Sensor",
        "Laser Distance Sensor",
        "Vibration Condition Sensor",
        "Optical Positioning Module",
        "Pressure Monitoring Transducer",
        "Infrared Proximity Sensor",
        "Transit Shock Sensor",
    ],
    "Chemicals & Compounds": [
        "Epoxy Resin Compound A",
        "Thermal Interface Paste",
        "Dielectric Coating Blend",
        "Reactive Resin Mix",
        "High-Temperature Adhesive Gel",
        "Conformal Coating Solution",
        "Industrial Solvent Compound",
    ],
    "Mechanical Assemblies": [
        "Linear Actuator Assembly",
        "Precision Bearing Housing",
        "Composite Valve Core",
        "Robotic Arm Joint Assembly",
        "Thermal Diffusion Plate",
        "Gearbox Transfer Module",
        "Servo Braking Assembly",
    ],
    "Fasteners & Hardware": [
        "Stainless Hex Bolt Kit",
        "Vibration Lock Washer Set",
        "Composite Fastening Rail",
        "Industrial Mounting Bracket",
        "Torx Anchor Pack",
        "High-Torque Coupling Screw",
        "Retaining Ring Bundle",
    ],
    "Electrical Components": [
        "Three-Phase Relay Board",
        "High Density Connector",
        "24V Power Distribution Block",
        "EMI Filter Cartridge",
        "Circuit Protection Fuse Pack",
        "Signal Isolation Module",
        "Wiring Harness Interface",
    ],
    "Hydraulic Parts": [
        "Hydraulic Manifold Valve",
        "Pressure Relief Cartridge",
        "Servo Flow Regulator",
        "Hydraulic Seal Kit",
        "Actuation Piston Assembly",
        "Fluid Transfer Coupler",
        "Directional Control Spool",
    ],
}

CRITICAL_INDICES = [0, 1, 2, 3, 35, 36, 37, 65, 66, 90, 91, 92, 120, 145, 175]
LOW_INDICES = [4, 5, 6, 7, 8, 9, 38, 39, 40, 41, 42, 43, 67, 68, 69, 70, 93, 94, 95, 96, 97, 98, 121, 122, 123, 146, 147, 148, 176, 177]
STRATEGIC_INDICES = {0, 1, 2, 3, 90, 91, 92, 93}


def _suppliers_by_category(suppliers: list[SupplierRecord], category: str) -> list[SupplierRecord]:
    return [supplier for supplier in suppliers if supplier["specialization"] == category]


def _pick_supplier(
    rng: Random,
    suppliers: list[SupplierRecord],
    category: str,
    status_preference: str | None = None,
) -> SupplierRecord:
    category_suppliers = _suppliers_by_category(suppliers, category)
    if status_preference is not None:
        status_matches = [supplier for supplier in category_suppliers if supplier["status"] == status_preference]
        if status_matches:
            return rng.choice(status_matches)
    if category_suppliers:
        return rng.choice(category_suppliers)
    return rng.choice(suppliers)


def _assign_statuses(skus: list[SKURecord]) -> None:
    for index, sku in enumerate(skus):
        if index in CRITICAL_INDICES:
            sku["status"] = "Critical"
        elif index in LOW_INDICES:
            sku["status"] = "Low"
        else:
            sku["status"] = "In Stock"


def _assign_suppliers(skus: list[SKURecord], suppliers: list[SupplierRecord], rng: Random) -> None:
    for index, sku in enumerate(skus):
        category = str(sku["category"])
        if index in {0, 1, 2, 3}:
            supplier = _pick_supplier(rng, suppliers, "Semiconductors", "Critical")
        elif index in {38, 39, 40, 41, 42, 43, 93, 94, 95, 96, 97, 98}:
            supplier = _pick_supplier(rng, suppliers, category, "Watch")
        elif index in {99, 100, 101}:
            supplier = _pick_supplier(rng, suppliers, category, "Stable")
        else:
            preferred_status = "Critical" if sku["status"] == "Critical" and category == "Semiconductors" else None
            supplier = _pick_supplier(rng, suppliers, category, preferred_status)
        sku["primary_supplier_id"] = supplier["supplier_id"]


def generate_skus(suppliers: list[SupplierRecord], seed: int = 42) -> list[SKURecord]:
    """Generate two hundred realistic industrial SKU records with exact stock-state targets."""

    rng = Random(seed + 101)
    skus: list[SKURecord] = []
    sku_number = 1001
    global_index = 0

    for category, spec in CATEGORY_SPECS.items():
        patterns = PRODUCT_PATTERNS[category]
        for item_index in range(spec["count"]):
            sku_id = f"SKU-{sku_number:04d}"
            avg_daily_demand = rng.randint(8, 42) if category != "Fasteners & Hardware" else rng.randint(50, 180)
            lead_time_days = rng.randint(spec["min_lead"], spec["max_lead"])
            unit_cost_usd = round(rng.uniform(spec["min_cost"], spec["max_cost"]), 2)
            is_strategic = global_index in STRATEGIC_INDICES
            if is_strategic:
                lead_time_days = max(lead_time_days, 28)
                unit_cost_usd = round(max(unit_cost_usd, rng.uniform(520, spec["max_cost"])), 2)
            reorder_point = int(round(avg_daily_demand * lead_time_days * 1.2))

            skus.append(
                {
                    "sku_id": sku_id,
                    "product_name": f"{patterns[item_index % len(patterns)]} {item_index + 1}",
                    "category": category,
                    "unit_cost_usd": unit_cost_usd,
                    "lead_time_days": lead_time_days,
                    "reorder_point": reorder_point,
                    "primary_supplier_id": "",
                    "warehouse_region": WAREHOUSE_REGIONS[global_index % len(WAREHOUSE_REGIONS)],
                    "status": "In Stock",
                    "is_strategic": is_strategic,
                }
            )
            sku_number += 1
            global_index += 1

    _assign_statuses(skus)
    _assign_suppliers(skus, suppliers, rng)
    return skus
