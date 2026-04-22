"""Business logic for the Day 10 approval workflow."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import cast

from fastapi import HTTPException
from sqlalchemy import Select, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config.workflow_config import (
    ACTION_TO_STATE,
    ALLOWED_TRANSITIONS,
    REOPEN_ALLOWED_FROM,
    CardState,
)
from backend.models.decision_workflow import AuditLogEntry, DecisionCardStatus
from backend.schemas.decision_workflow import (
    ActionResponse,
    AuditLogEntryResponse,
    DecisionActionRequest,
    DecisionStatusResponse,
)

logger = logging.getLogger(__name__)


class DecisionWorkflowService:
    """Apply deterministic, audit-safe approval actions to Day 9 cards."""

    async def get_or_create_status(self, card_id: str, db: AsyncSession) -> DecisionCardStatus:
        """Fetch an existing workflow status row or stage a new pending one."""

        status_query: Select[tuple[DecisionCardStatus]] = select(DecisionCardStatus).where(
            DecisionCardStatus.card_id == card_id
        )
        status = await db.scalar(status_query)
        if status is not None:
            return status

        now = datetime.now(timezone.utc)
        status = DecisionCardStatus(
            card_id=card_id,
            current_state=CardState.PENDING.value,
            created_at=now,
            updated_at=now,
        )
        db.add(status)
        await db.flush()
        return status

    async def apply_action(
        self,
        card_id: str,
        request: DecisionActionRequest,
        card_payload: dict[str, object],
        db: AsyncSession,
    ) -> ActionResponse:
        """Validate a state transition, write audit history, and update card status atomically."""

        now = datetime.now(timezone.utc)
        status = await self.get_or_create_status(card_id=card_id, db=db)
        from_state = CardState(status.current_state)
        to_state = ACTION_TO_STATE[request.action.value]

        # Reopen has a dedicated business rule and error message: a card must
        # first leave pending before it can ever be reopened.
        if to_state == CardState.REOPENED and from_state == CardState.PENDING:
            raise HTTPException(status_code=400, detail="Reopen is not allowed from pending state")

        # Transition validation always references the central workflow matrix so
        # route behavior, tests, and PM expectations all stay aligned.
        allowed_transitions = ALLOWED_TRANSITIONS[from_state]
        if to_state not in allowed_transitions:
            allowed_values = [state.value for state in allowed_transitions]
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cannot transition from {from_state.value} to {to_state.value}. "
                    f"Allowed: {allowed_values}"
                ),
            )

        # Reopen is further restricted to the explicit reopen-eligible states
        # defined in workflow_config so the service still points to one source of truth.
        if to_state == CardState.REOPENED and from_state not in REOPEN_ALLOWED_FROM:
            raise HTTPException(status_code=400, detail="Reopen is not allowed from pending state")

        resolved_defer_until: datetime | None = None
        if request.action.value == "defer":
            if request.defer_until is not None:
                resolved_defer_until = self._ensure_utc(request.defer_until)
            elif request.defer_days is not None:
                # defer_days is converted into a concrete UTC datetime so the
                # audit log preserves the exact deadline used by the workflow.
                resolved_defer_until = now + timedelta(days=request.defer_days)

        mock_po_id: str | None = None
        execution_reference: str | None = None
        if request.action.value == "approve":
            # Approval creates a deterministic downstream artifact so the demo
            # behaves like a real workflow without invoking external systems.
            mock_po_id, execution_reference = self.generate_mock_po(card_id=card_id)

        agent_snapshot = self._build_agent_snapshot(card_payload=card_payload)
        audit_entry = AuditLogEntry(
            card_id=card_id,
            action=to_state.value,
            from_state=from_state.value,
            user_id=request.user_id,
            reason=request.reason.strip() if request.reason is not None else None,
            escalated_to=request.escalate_to,
            defer_until=resolved_defer_until,
            defer_days=request.defer_days,
            card_snapshot=json.dumps(card_payload, default=self._json_default, sort_keys=True),
            agent_snapshot=json.dumps(agent_snapshot, sort_keys=True) if agent_snapshot else None,
            mock_po_id=mock_po_id,
            timestamp=now,
        )

        try:
            db.add(audit_entry)

            status.current_state = to_state.value
            status.updated_at = now

            # Only the state-specific fields relevant to the latest action remain
            # on the mutable status row; the audit log preserves every prior value.
            status.defer_until = resolved_defer_until if to_state == CardState.DEFERRED else None
            status.escalated_to = request.escalate_to if to_state == CardState.ESCALATED else None
            status.mock_po_id = mock_po_id if to_state == CardState.APPROVED else None
            status.execution_reference = execution_reference if to_state == CardState.APPROVED else None

            await db.flush()
            await db.commit()
        except Exception:  # noqa: BLE001
            await db.rollback()
            raise

        logger.info(
            "card=%s transition=%s->%s user=%s",
            card_id,
            from_state.value,
            to_state.value,
            request.user_id,
        )

        return ActionResponse(
            card_id=card_id,
            previous_state=from_state.value,
            new_state=to_state.value,
            mock_po_id=mock_po_id,
            execution_reference=execution_reference,
            audit_log_id=cast(int, audit_entry.id),
            message=f"Decision card {card_id} moved from {from_state.value} to {to_state.value}",
        )

    async def get_status(self, card_id: str, db: AsyncSession) -> DecisionStatusResponse:
        """Return the current workflow status and most recent audit entry for a card."""

        status_query: Select[tuple[DecisionCardStatus]] = select(DecisionCardStatus).where(
            DecisionCardStatus.card_id == card_id
        )
        status = await db.scalar(status_query)
        if status is None:
            raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")

        latest_action_query: Select[tuple[AuditLogEntry]] = (
            select(AuditLogEntry)
            .where(AuditLogEntry.card_id == card_id)
            .order_by(desc(AuditLogEntry.timestamp), desc(AuditLogEntry.id))
            .limit(1)
        )
        latest_action = await db.scalar(latest_action_query)

        return DecisionStatusResponse(
            card_id=status.card_id,
            current_state=status.current_state,
            created_at=self._ensure_utc(status.created_at),
            updated_at=self._ensure_utc(status.updated_at),
            defer_until=self._ensure_utc(status.defer_until) if status.defer_until is not None else None,
            escalated_to=status.escalated_to,
            mock_po_id=status.mock_po_id,
            execution_reference=status.execution_reference,
            latest_action=(
                AuditLogEntryResponse.model_validate(latest_action)
                if latest_action is not None
                else None
            ),
        )

    async def get_history(self, card_id: str, db: AsyncSession) -> list[AuditLogEntryResponse]:
        """Return the full audit trail for one card ordered oldest to newest."""

        status_query: Select[tuple[DecisionCardStatus]] = select(DecisionCardStatus.id).where(
            DecisionCardStatus.card_id == card_id
        )
        status_id = await db.scalar(status_query)
        if status_id is None:
            raise HTTPException(status_code=404, detail=f"Decision card not found: {card_id}")

        history_query: Select[tuple[AuditLogEntry]] = (
            select(AuditLogEntry)
            .where(AuditLogEntry.card_id == card_id)
            .order_by(AuditLogEntry.timestamp.asc(), AuditLogEntry.id.asc())
        )
        history = await db.scalars(history_query)
        return [AuditLogEntryResponse.model_validate(entry) for entry in history.all()]

    async def get_all_history(self, db: AsyncSession, limit: int = 200) -> list[AuditLogEntryResponse]:
        """Return the most recent audit entries across all cards, newest first."""

        history_query: Select[tuple[AuditLogEntry]] = (
            select(AuditLogEntry)
            .order_by(desc(AuditLogEntry.timestamp), desc(AuditLogEntry.id))
            .limit(limit)
        )
        history = await db.scalars(history_query)
        return [AuditLogEntryResponse.model_validate(entry) for entry in history.all()]

    def generate_mock_po(self, card_id: str) -> tuple[str, str]:
        """Build a deterministic mock purchase-order reference for approvals."""

        mock_po_id = f"PO-{card_id}-{date.today().strftime('%Y%m%d')}"
        execution_reference = f"EXEC-{card_id.upper()}"
        return mock_po_id, execution_reference

    def _build_agent_snapshot(self, card_payload: dict[str, object]) -> dict[str, object]:
        """Extract a lightweight agent evidence snapshot from the Day 9 card payload."""

        snapshot_keys = {
            "agents_used",
            "warnings",
            "demand_trend",
            "supplier_risk_score",
            "top_supplier_reasons",
            "forecast_confidence",
            "priority_score",
            "confidence_score",
            "recommended_action",
        }
        return {
            key: card_payload[key]
            for key in snapshot_keys
            if key in card_payload
        }

    def _json_default(self, value: object) -> str:
        """Serialize datetimes in audit snapshots using ISO 8601."""

        if isinstance(value, datetime):
            return self._ensure_utc(value).isoformat()
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    def _ensure_utc(self, value: datetime) -> datetime:
        """Normalize naive or offset datetimes into timezone-aware UTC."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
