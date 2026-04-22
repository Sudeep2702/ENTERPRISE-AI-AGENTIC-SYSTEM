"""ORM models for the Day 10 decision approval workflow."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.config.workflow_config import CardState
from backend.database import Base


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp for workflow persistence."""

    return datetime.now(timezone.utc)


class DecisionCardStatus(Base):
    """Current mutable status row for a single Day 9 decision card."""

    __tablename__ = "decision_card_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    current_state: Mapped[str] = mapped_column(String(20), default=CardState.PENDING.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    defer_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mock_po_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    execution_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)


class AuditLogEntry(Base):
    """Append-only audit log for every irreversible workflow action."""

    __tablename__ = "decision_audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[str] = mapped_column(String(100), index=True)
    action: Mapped[str] = mapped_column(String(20))
    from_state: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[str] = mapped_column(String(255))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalated_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    defer_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    defer_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    card_snapshot: Mapped[str] = mapped_column(Text)
    agent_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    mock_po_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
