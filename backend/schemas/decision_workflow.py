"""Pydantic schemas and validators for the Day 10 decision workflow."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.config.workflow_config import ACTION_TO_STATE, REASON_REQUIRED_ACTIONS, CardState


class DecisionAction(str, Enum):
    """Allowed inbound action strings for the decision workflow API."""

    APPROVE = "approve"
    REJECT = "reject"
    DEFER = "defer"
    ESCALATE = "escalate"
    REOPEN = "reopen"


class DecisionActionRequest(BaseModel):
    """Incoming request body for a decision workflow state change."""

    action: DecisionAction
    user_id: str = Field(min_length=1)
    reason: str | None = None
    defer_until: datetime | None = None
    defer_days: int | None = Field(default=None, ge=1)
    escalate_to: str | None = None

    @model_validator(mode="after")
    def validate_fields(self) -> "DecisionActionRequest":
        """Validate required reason and defer rules from the workflow config."""

        target_state = ACTION_TO_STATE[self.action.value]
        if target_state in REASON_REQUIRED_ACTIONS and not (self.reason and self.reason.strip()):
            raise ValueError(f"reason is required for action '{self.action.value}'")

        if self.action == DecisionAction.DEFER:
            if self.defer_until is None and self.defer_days is None:
                raise ValueError("defer requires either defer_until or defer_days")
            if self.defer_until is not None and self.defer_days is not None:
                raise ValueError("provide defer_until OR defer_days, not both")

        return self


class AuditLogEntryResponse(BaseModel):
    """Serialized audit entry returned by history and status endpoints."""

    id: int
    card_id: str
    action: str
    from_state: str
    user_id: str
    reason: str | None
    escalated_to: str | None
    defer_until: datetime | None
    defer_days: int | None = None
    card_snapshot: str
    agent_snapshot: str | None = None
    mock_po_id: str | None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class DecisionStatusResponse(BaseModel):
    """Current persisted status for one decision card plus latest audit row."""

    card_id: str
    current_state: str
    created_at: datetime
    updated_at: datetime
    defer_until: datetime | None
    escalated_to: str | None
    mock_po_id: str | None
    execution_reference: str | None
    latest_action: AuditLogEntryResponse | None

    model_config = ConfigDict(from_attributes=True)


class ActionResponse(BaseModel):
    """Result payload returned after a successful workflow action."""

    card_id: str
    previous_state: str
    new_state: str
    mock_po_id: str | None
    execution_reference: str | None
    audit_log_id: int
    message: str
