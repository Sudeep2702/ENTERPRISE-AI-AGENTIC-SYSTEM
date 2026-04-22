"""Async tests for Day 18 explainability."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import backend.models.decision_workflow  # noqa: F401
from backend.database import Base
from backend.models.decision_workflow import AuditLogEntry
from backend.routes.explainability import (
    explain_alternatives as explain_alternatives_route,
    explain_assumptions as explain_assumptions_route,
    explain_card as explain_card_route,
)
from backend.services.explainability_service import ExplainabilityService
from backend.services.orchestrator import OrchestratorService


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
def explain_service() -> ExplainabilityService:
    """Return the real explainability service implementation."""

    return ExplainabilityService()


@pytest.fixture()
def orchestrator_service() -> OrchestratorService:
    """Return the real orchestrator service used to derive live card ids."""

    return OrchestratorService()


async def first_live_card(orchestrator_service: OrchestratorService):
    """Return a real live decision card from the seeded orchestrator output."""

    result = await orchestrator_service.run()
    assert result.cards
    return result.cards[0]


async def several_live_cards(orchestrator_service: OrchestratorService, count: int = 5):
    """Return up to ``count`` real live cards from the seeded orchestrator output."""

    result = await orchestrator_service.run()
    assert result.cards
    return result.cards[:count]


async def insert_prior_snapshot(db_session: AsyncSession, card_snapshot: dict[str, object], hours_ago: int = 6) -> None:
    """Insert a prior audited card snapshot so historical baseline can compare against it."""

    now = datetime.now(timezone.utc)
    entry = AuditLogEntry(
        card_id=str(card_snapshot["card_id"]),
        action="approved",
        from_state="pending",
        user_id="pm_test",
        reason="Historical baseline seed",
        escalated_to=None,
        defer_until=None,
        defer_days=None,
        card_snapshot=json.dumps(card_snapshot, sort_keys=True),
        agent_snapshot=None,
        mock_po_id=None,
        timestamp=now - timedelta(hours=hours_ago),
    )
    db_session.add(entry)
    await db_session.commit()


@pytest.mark.asyncio
async def test_explain_live_card_returns_full_response(
    db_session: AsyncSession,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    payload = await explain_card_route(card.card_id, include_llm=False, db=db_session)

    assert payload.pm_summary is not None
    assert payload.assumptions is not None
    assert payload.historical_baseline is not None
    assert payload.data_freshness is not None
    assert len(payload.why_this_recommendation) == 3
    assert len(payload.alternatives) == 3


@pytest.mark.asyncio
async def test_explain_simulated_card(
    db_session: AsyncSession,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    simulated_id = f"SIMCARD-{card.card_id}"
    payload = await explain_card_route(simulated_id, include_llm=False, db=db_session)

    assert payload.is_simulated is True
    assert payload.is_actionable is False
    assert payload.pm_summary is not None
    assert payload.assumptions is not None
    assert payload.data_freshness is not None


@pytest.mark.asyncio
async def test_driving_factors_always_three(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    cards = await several_live_cards(orchestrator_service, count=5)
    for card in cards:
        explain = await explain_service.explain_card(card.card_id, db_session)
        assert len(explain.why_this_recommendation) == 3


@pytest.mark.asyncio
async def test_flip_conditions_contain_real_values(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    explain = await explain_service.explain_card(card.card_id, db_session)

    for condition in explain.flip_conditions:
        assert condition.threshold_value is not None
        assert condition.current_value is not None
        assert str(int(condition.threshold_value)) in condition.condition_statement or f"{condition.threshold_value:.1f}" in condition.condition_statement


@pytest.mark.asyncio
async def test_assumptions_formula_readable(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    explain = await explain_service.explain_card(card.card_id, db_session)
    formula = explain.assumptions.safety_stock_formula_readable or ""

    assert any(char.isdigit() for char in formula)
    if explain.assumptions.safety_stock_method_used == "z_score":
        assert "Z-score" in formula
        assert "variability" in formula


@pytest.mark.asyncio
async def test_alternatives_exactly_three(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    explain = await explain_service.explain_card(card.card_id, db_session)

    assert len(explain.alternatives) == 3
    for alternative in explain.alternatives:
        assert alternative.visual_label in {"Lower cost", "Lower risk", "Balanced"}
        assert "but" in alternative.tradeoff_statement.lower()


@pytest.mark.asyncio
async def test_alternatives_deterministic_ranking(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    first = await explain_service.explain_card(card.card_id, db_session)
    second = await explain_service.explain_card(card.card_id, db_session)

    assert [item.action_label for item in first.alternatives] == [item.action_label for item in second.alternatives]


@pytest.mark.asyncio
async def test_data_freshness_fresh(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    explain = await explain_service.explain_card(card.card_id, db_session)
    freshness = explain_service.build_data_freshness(
        inventory_ts=datetime.now(timezone.utc),
        supplier_ts=datetime.now(timezone.utc),
        forecast_ts=datetime.now(timezone.utc),
        risk_ts=datetime.now(timezone.utc),
    )

    assert freshness.overall_freshness_label == "Fresh"
    assert explain.data_freshness is not None


@pytest.mark.asyncio
async def test_data_freshness_stale(explain_service: ExplainabilityService) -> None:
    stale = datetime.now(timezone.utc) - timedelta(hours=48)
    freshness = explain_service.build_data_freshness(
        inventory_ts=datetime.now(timezone.utc),
        supplier_ts=stale,
        forecast_ts=datetime.now(timezone.utc),
        risk_ts=datetime.now(timezone.utc),
    )

    assert freshness.overall_freshness_label == "Stale"


@pytest.mark.asyncio
async def test_data_freshness_unavailable(explain_service: ExplainabilityService) -> None:
    freshness = explain_service.build_data_freshness(
        inventory_ts=None,
        supplier_ts=None,
        forecast_ts=None,
        risk_ts=None,
    )

    assert freshness.overall_freshness_label == "Unavailable"


@pytest.mark.asyncio
async def test_missing_values_graceful_fallback(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    explain = await explain_service.explain_card(card.card_id, db_session)

    assert explain.historical_baseline.previous_stockout_estimate_days is None
    assert explain.historical_baseline.baseline_label == "No previous run available"


@pytest.mark.asyncio
async def test_llm_narrative_optional(
    db_session: AsyncSession,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    payload = await explain_card_route(card.card_id, include_llm=False, db=db_session)

    assert payload.pm_summary.llm_narrative is None
    assert payload.generation_method == "rule_based"


@pytest.mark.asyncio
async def test_unknown_card_id_returns_404(db_session: AsyncSession) -> None:
    with pytest.raises(HTTPException) as exc_info:
        await explain_card_route("CARD-DOESNOTEXIST", include_llm=False, db=db_session)

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_historical_baseline_comparison(
    db_session: AsyncSession,
    explain_service: ExplainabilityService,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)
    prior_snapshot = card.model_dump(mode="json")
    prior_snapshot["generated_at"] = (datetime.fromisoformat(card.generated_at) - timedelta(hours=6)).isoformat()
    prior_snapshot["financial_impact"]["estimated_reorder_cost"] = max(
        1.0,
        float(prior_snapshot["financial_impact"]["estimated_reorder_cost"]) - 1200.0,
    )
    prior_snapshot["operational_impact"]["days_until_stockout"] = int(prior_snapshot["operational_impact"]["days_until_stockout"]) + 3
    await insert_prior_snapshot(db_session, prior_snapshot, hours_ago=6)

    explain = await explain_service.explain_card(card.card_id, db_session)

    assert explain.historical_baseline.previous_stockout_estimate_days is not None
    assert explain.historical_baseline.previous_reorder_cost_usd is not None
    assert "ago" in explain.historical_baseline.baseline_label


@pytest.mark.asyncio
async def test_route_panels_return_expected_sections(
    db_session: AsyncSession,
    orchestrator_service: OrchestratorService,
) -> None:
    card = await first_live_card(orchestrator_service)

    assumptions = await explain_assumptions_route(card.card_id, db=db_session)
    alternatives = await explain_alternatives_route(card.card_id, db=db_session)

    assert assumptions.forecast_horizon_days == 30
    assert len(alternatives) == 3
