"""SENTINEL deployment smoke test."""

from __future__ import annotations

import sys
from typing import Any

import httpx


def fail(test_name: str, detail: str) -> None:
    """Print a failure message and exit immediately."""

    print(f"FAIL  {test_name} - {detail}")
    sys.exit(1)


def ensure(condition: bool, test_name: str, detail: str) -> None:
    """Exit with a friendly failure if an expectation is not met."""

    if not condition:
        fail(test_name, detail)


def get_json(client: httpx.Client, url: str, test_name: str, **kwargs: Any) -> Any:
    """GET a JSON endpoint and fail clearly if the response is invalid."""

    response = client.get(url, **kwargs)
    ensure(response.status_code == 200, test_name, f"expected HTTP 200, received {response.status_code}")
    try:
        return response.json()
    except Exception as exc:  # noqa: BLE001
        fail(test_name, f"expected JSON response, received parse error: {exc}")


def main() -> None:
    """Run the production readiness smoke checks against one backend base URL."""

    if len(sys.argv) != 2:
        print("Usage: python backend/smoke_test.py <base-url>")
        sys.exit(1)

    base_url = sys.argv[1].rstrip("/")

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        health = get_json(client, f"{base_url}/api/v1/health", "Health check")
        ensure(health.get("status") == "ok", "Health check", f"expected status=ok, received {health.get('status')!r}")
        ensure(
            health.get("database") == "connected",
            "Health check",
            f"expected database=connected, received {health.get('database')!r}",
        )
        print("PASS  Health check - database connected")

        inventory_payload = get_json(
            client,
            f"{base_url}/api/v1/inventory/recommendations",
            "Inventory recommendations load",
        )
        recommendations = inventory_payload.get("recommendations", []) if isinstance(inventory_payload, dict) else []
        ensure(isinstance(recommendations, list), "Inventory recommendations load", "expected a recommendations list payload")
        ensure(len(recommendations) >= 1, "Inventory recommendations load", "expected at least 1 recommendation")
        print(f"PASS  Inventory - {len(recommendations)} recommendations loaded")

        hero_sku = next((item for item in recommendations if item.get("sku_id") == "SKU-1001"), None)
        ensure(hero_sku is not None, "Hero SKU exists", "expected SKU-1001 in recommendations")
        ensure(
            hero_sku.get("urgency_tier") == "Critical",
            "Hero SKU exists",
            f"expected urgency_tier=Critical, received {hero_sku.get('urgency_tier')!r}",
        )
        ensure(
            hero_sku.get("current_inventory") == 0,
            "Hero SKU exists",
            f"expected current_inventory=0, received {hero_sku.get('current_inventory')!r}",
        )
        print("PASS  Hero SKU-1001 - Critical, stocked out")

        forecast = get_json(
            client,
            f"{base_url}/api/v1/forecast/SKU-1001",
            "Forecast loads for hero SKU",
            params={"horizon": "all"},
        )
        ensure("horizon_30" in forecast, "Forecast loads for hero SKU", "expected horizon_30 in response")
        ensure(
            isinstance(forecast.get("horizon_30"), list) and len(forecast["horizon_30"]) > 0,
            "Forecast loads for hero SKU",
            "expected non-empty horizon_30 forecast list",
        )
        print("PASS  Forecast - SKU-1001 30-day horizon loaded")

        supplier_payload = get_json(client, f"{base_url}/api/v1/supplier-risk", "Supplier risk data loads")
        suppliers = supplier_payload.get("suppliers", []) if isinstance(supplier_payload, dict) else []
        ensure(isinstance(suppliers, list), "Supplier risk data loads", "expected suppliers list payload")
        critical_suppliers = [item for item in suppliers if item.get("risk_tier") == "Critical"]
        ensure(len(critical_suppliers) >= 1, "Supplier risk data loads", "expected at least one Critical supplier")
        print(f"PASS  Supplier risk - {len(critical_suppliers)} Critical suppliers found")

        decisions_payload = get_json(client, f"{base_url}/api/v1/orchestrate/latest", "Decision cards load")
        cards = decisions_payload if isinstance(decisions_payload, list) else decisions_payload.get("cards", [])
        ensure(isinstance(cards, list), "Decision cards load", "expected cards list payload")
        pending = [card for card in cards if card.get("status") == "pending"]
        ensure(len(pending) >= 1, "Decision cards load", "expected at least one pending approval card")
        print(f"PASS  Decisions - {len(pending)} pending approvals found")

        card_id = str(pending[0]["card_id"])
        approve_response = client.patch(
            f"{base_url}/api/v1/decision/{card_id}/action",
            json={"action": "approve", "user_id": "smoke_test"},
        )
        ensure(
            approve_response.status_code in {200, 204},
            "Approval workflow",
            f"expected HTTP 200/204, received {approve_response.status_code}",
        )
        print(f"PASS  Approval - card {card_id} approved successfully")

        cors_response = client.get(
            f"{base_url}/api/v1/health",
            headers={"Origin": "https://sentinel.vercel.app"},
        )
        ensure(
            "access-control-allow-origin" in cors_response.headers,
            "CORS headers present",
            "expected access-control-allow-origin header to be present",
        )
        print("PASS  CORS - headers present")

    print("==================================")
    print("SENTINEL smoke test complete")
    print("8/8 tests passed")
    print("Ready for demo")
    print("==================================")


if __name__ == "__main__":
    main()
