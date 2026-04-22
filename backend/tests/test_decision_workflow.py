"""Async tests for the Day 10 decision approval workflow."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models.decision_card import AlternativeAction, DecisionCard, FinancialImpact, OperationalImpact
from backend.models.supplier_risk import SupplierRiskReason
from backend.schemas.decision_workflow import DecisionActionRequest
from backend.services.decision_workflow_service import DecisionWorkflowService


def build_card_payload(card_id: str, sku_id: str = "SKU-1001") -> dict[str, object]:
    """Create a realistic Day 9 decision card payload for workflow tests."""

    decision_card = DecisionCard(
        card_id=card_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        status="pending",
        sku_id=sku_id,
        sku_name="Critical Sensor Module",
        issue="Critical Sensor Module faces imminent stockout in 0 days while primary supplier Apex is rated Critical risk. Immediate intervention required.",
        priority_score=92.5,
        confidence_score=0.91,
        recommended_action="Switch Supplier and Reorder",
        recommendation_detail="SKU Critical Sensor Module is projected to stock out immediately and should be reordered now.",
        financial_impact=FinancialImpact(
            estimated_revenue_at_risk=0.0,
            estimated_reorder_cost=12500.0,
            currency="USD",
        ),
        operational_impact=OperationalImpact(
            days_until_stockout=0,
            affected_sku_count=1,
            urgency_tier="Critical",
            supplier_risk_tier="Critical",
            lead_time_days_adjusted=21.0,
        ),
        alternatives=[
            AlternativeAction(
                action_id="alt_1",
                title="Expedite Existing Order",
                description="Contact supplier to expedite any in-transit shipments and reduce lead time where possible.",
                trade_off="Reduces stockout risk but may incur premium freight costs.",
            ),
            AlternativeAction(
                action_id="alt_2",
                title="Switch to Alternate Supplier",
                description="Route reorder to Beacon Components to bypass primary supplier risk.",
                trade_off="Mitigates supplier risk but may require qualification steps.",
            ),
        ],
        demand_trend="rising",
        supplier_risk_score=94.0,
        top_supplier_reasons=[
            SupplierRiskReason(
                factor_name="lead_time_variance",
                contribution=28.5,
                description="Lead time variance is materially above target.",
            )
        ],
        forecast_confidence=0.87,
        agents_used=["DemandForecasterAgent", "InventoryOptimizerAgent", "SupplierRiskAgent"],
        warnings=[],
    )
    return decision_card.model_dump(mode="json")


@pytest_asyncio.fixture()
async def db_session() -> AsyncSession:
    """Provide a fresh in-memory async SQLite session for each test."""

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        yield session

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture()
def workflow_service() -> DecisionWorkflowService:
    """Return the real service implementation under test."""

    return DecisionWorkflowService()


@pytest.mark.asyncio
async def test_approve_pending_card(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1001-20260417"
    response = await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(action="approve", user_id="pm_01"),
        card_payload=build_card_payload(card_id=card_id),
        db=db_session,
    )

    assert response.new_state == "approved"
    assert response.mock_po_id is not None
    assert response.mock_po_id == f"PO-{card_id}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"


@pytest.mark.asyncio
async def test_reject_pending_card(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1002-20260417"
    reason = "Supplier risk exceeds tolerance."
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(action="reject", user_id="pm_02", reason=reason),
        card_payload=build_card_payload(card_id=card_id, sku_id="SKU-1002"),
        db=db_session,
    )

    history = await workflow_service.get_history(card_id=card_id, db=db_session)
    assert history[0].action == "rejected"
    assert history[0].reason == reason


@pytest.mark.asyncio
async def test_defer_with_defer_days(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1003-20260417"
    expected_date = (datetime.now(timezone.utc) + timedelta(days=7)).date()
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="defer",
            user_id="pm_03",
            reason="Waiting for updated supplier quote.",
            defer_days=7,
        ),
        card_payload=build_card_payload(card_id=card_id, sku_id="SKU-1003"),
        db=db_session,
    )

    status = await workflow_service.get_status(card_id=card_id, db=db_session)
    assert status.current_state == "deferred"
    assert status.defer_until is not None
    assert status.defer_until.date() == expected_date


@pytest.mark.asyncio
async def test_defer_with_defer_until(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1004-20260417"
    defer_until = datetime.now(timezone.utc) + timedelta(days=3)
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="defer",
            user_id="pm_04",
            reason="Need customer confirmation.",
            defer_until=defer_until,
        ),
        card_payload=build_card_payload(card_id=card_id, sku_id="SKU-1004"),
        db=db_session,
    )

    status = await workflow_service.get_status(card_id=card_id, db=db_session)
    assert status.defer_until == defer_until


@pytest.mark.asyncio
async def test_escalate_with_escalate_to(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1005-20260417"
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="escalate",
            user_id="pm_05",
            reason="Regional shortage needs VP review.",
            escalate_to="vp_supply_chain",
        ),
        card_payload=build_card_payload(card_id=card_id, sku_id="SKU-1005"),
        db=db_session,
    )

    history = await workflow_service.get_history(card_id=card_id, db=db_session)
    assert history[0].action == "escalated"
    assert history[0].escalated_to == "vp_supply_chain"


@pytest.mark.asyncio
async def test_reopen_from_approved(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1006-20260417"
    payload = build_card_payload(card_id=card_id, sku_id="SKU-1006")
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(action="approve", user_id="pm_06"),
        card_payload=payload,
        db=db_session,
    )

    response = await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="reopen",
            user_id="pm_06",
            reason="Need to reassess supplier qualification.",
        ),
        card_payload=payload,
        db=db_session,
    )

    assert response.new_state == "reopened"


@pytest.mark.asyncio
async def test_reopen_from_pending_fails(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1007-20260417"
    with pytest.raises(HTTPException) as exc_info:
        await workflow_service.apply_action(
            card_id=card_id,
            request=DecisionActionRequest(
                action="reopen",
                user_id="pm_07",
                reason="Testing invalid reopen.",
            ),
            card_payload=build_card_payload(card_id=card_id, sku_id="SKU-1007"),
            db=db_session,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Reopen is not allowed from pending state"


@pytest.mark.asyncio
async def test_invalid_transition(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1008-20260417"
    payload = build_card_payload(card_id=card_id, sku_id="SKU-1008")
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(action="approve", user_id="pm_08"),
        card_payload=payload,
        db=db_session,
    )

    with pytest.raises(HTTPException) as exc_info:
        await workflow_service.apply_action(
            card_id=card_id,
            request=DecisionActionRequest(
                action="defer",
                user_id="pm_08",
                reason="Trying an invalid defer after approval.",
                defer_days=2,
            ),
            card_payload=payload,
            db=db_session,
        )

    assert exc_info.value.status_code == 400
    assert "Cannot transition from approved to deferred." in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_unknown_card_id(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        await workflow_service.get_status(card_id="CARD-UNKNOWN-20260417", db=db_session)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Decision card not found: CARD-UNKNOWN-20260417"


@pytest.mark.asyncio
async def test_audit_log_append_only(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1009-20260417"
    payload = build_card_payload(card_id=card_id, sku_id="SKU-1009")
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="defer",
            user_id="pm_09",
            reason="Waiting for stock review.",
            defer_days=2,
        ),
        card_payload=payload,
        db=db_session,
    )
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="reopen",
            user_id="pm_09",
            reason="Review completed.",
        ),
        card_payload=payload,
        db=db_session,
    )
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(
            action="reject",
            user_id="pm_09",
            reason="Alternative supplier not approved.",
        ),
        card_payload=payload,
        db=db_session,
    )

    history = await workflow_service.get_history(card_id=card_id, db=db_session)
    assert len(history) == 3
    assert [entry.action for entry in history] == ["deferred", "reopened", "rejected"]


def test_mock_po_deterministic(workflow_service: DecisionWorkflowService) -> None:
    card_id = "CARD-SKU-1010-20260417"
    first = workflow_service.generate_mock_po(card_id=card_id)
    second = workflow_service.generate_mock_po(card_id=card_id)
    assert first == second


@pytest.mark.asyncio
async def test_full_card_snapshot_in_audit(
    db_session: AsyncSession,
    workflow_service: DecisionWorkflowService,
) -> None:
    card_id = "CARD-SKU-1011-20260417"
    payload = build_card_payload(card_id=card_id, sku_id="SKU-1011")
    await workflow_service.apply_action(
        card_id=card_id,
        request=DecisionActionRequest(action="approve", user_id="pm_10"),
        card_payload=payload,
        db=db_session,
    )

    history = await workflow_service.get_history(card_id=card_id, db=db_session)
    snapshot = json.loads(history[0].card_snapshot)
    assert snapshot["card_id"] == card_id
    assert snapshot["sku_id"] == "SKU-1011"
    assert snapshot["recommended_action"] == payload["recommended_action"]
    assert snapshot["financial_impact"]["estimated_reorder_cost"] == payload["financial_impact"]["estimated_reorder_cost"]
