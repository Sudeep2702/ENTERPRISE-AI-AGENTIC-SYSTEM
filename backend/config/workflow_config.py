"""Single-source workflow constants for the Day 10 approval backend."""

from __future__ import annotations

from enum import Enum


class CardState(str, Enum):
    """Stored decision-card states for approval workflow persistence."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    ESCALATED = "escalated"
    REOPENED = "reopened"


# A pending card has not yet been decided, so every first action is allowed.
ALLOWED_TRANSITIONS: dict[CardState, list[CardState]] = {
    CardState.PENDING: [CardState.APPROVED, CardState.REJECTED, CardState.DEFERRED, CardState.ESCALATED],
    # Approved cards are considered complete unless a human explicitly reopens them.
    CardState.APPROVED: [CardState.REOPENED],
    # Rejected cards are also terminal until someone intentionally reopens them.
    CardState.REJECTED: [CardState.REOPENED],
    # Deferred cards can later be decided or reopened once the delay window is revisited.
    CardState.DEFERRED: [CardState.APPROVED, CardState.REJECTED, CardState.ESCALATED, CardState.REOPENED],
    # Escalated cards may still flow into a final decision or be reopened for direct action.
    CardState.ESCALATED: [CardState.APPROVED, CardState.REJECTED, CardState.DEFERRED, CardState.REOPENED],
    # Reopened cards behave like pending cards because they are back under active review.
    CardState.REOPENED: [CardState.APPROVED, CardState.REJECTED, CardState.DEFERRED, CardState.ESCALATED],
}

# These actions materially change the audit story, so a human reason is mandatory.
REASON_REQUIRED_ACTIONS: set[CardState] = {
    CardState.REJECTED,
    CardState.DEFERRED,
    CardState.ESCALATED,
    CardState.REOPENED,
}

# Reopen only makes sense after a card has already left the initial pending state.
REOPEN_ALLOWED_FROM: set[CardState] = {
    CardState.APPROVED,
    CardState.REJECTED,
    CardState.DEFERRED,
    CardState.ESCALATED,
}

# Request actions are translated once here so routes and services never hardcode mappings.
ACTION_TO_STATE: dict[str, CardState] = {
    "approve": CardState.APPROVED,
    "reject": CardState.REJECTED,
    "defer": CardState.DEFERRED,
    "escalate": CardState.ESCALATED,
    "reopen": CardState.REOPENED,
}
