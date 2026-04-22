"""Optional LLM narrative generation for Day 18 explainability."""

from __future__ import annotations

import logging

from backend.config.settings import settings
from backend.schemas.explainability import ExplainabilityResponse

logger = logging.getLogger(__name__)
FALLBACK_NARRATIVE = (
    "AI narrative unavailable - configure ANTHROPIC_API_KEY to enable intelligent supply chain summaries."
)


def _llm_available() -> bool:
    """Return whether a usable Anthropic-compatible API key is configured."""

    return bool(settings.ANTHROPIC_API_KEY or settings.CLAUDE_API_KEY)


class LLMNarrativeService:
    """Generate an optional PM-facing narrative without blocking core explainability.

    The Day 18 explainability contract is always satisfied by deterministic
    rule-based output first. This service is only an additive layer; any
    failure, missing credentials, or network issue returns a graceful fallback
    string so the frontend still renders a non-broken PM summary.
    """

    async def generate_narrative(self, explain: ExplainabilityResponse) -> str | None:
        """Attempt a best-effort LLM narrative from deterministic explain output."""

        api_key = settings.ANTHROPIC_API_KEY or settings.CLAUDE_API_KEY
        if not _llm_available():
            return FALLBACK_NARRATIVE

        try:
            import httpx
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM narrative unavailable for card=%s: %s", explain.card_id, exc)
            return FALLBACK_NARRATIVE

        factor_lines = "\n".join(
            f"- {factor.factor}: {factor.contribution_statement}"
            for factor in explain.why_this_recommendation
        )
        prompt = (
            "You are helping a supply chain PM understand a recommendation.\n"
            f"Card ID: {explain.card_id}\n"
            f"Verdict: {explain.pm_summary.verdict}\n"
            f"Risk level: {explain.pm_summary.risk_level}\n"
            f"Urgency: {explain.pm_summary.urgency}\n"
            f"Estimated cost USD: {explain.pm_summary.estimated_cost_usd:.2f}\n"
            f"Recommended action: {explain.pm_summary.recommended_action}\n"
            "Top driving factors:\n"
            f"{factor_lines}\n\n"
            "Write 2-3 sentences for a supply chain PM explaining why this recommendation was made and what they should do. "
            "Be specific, cite the numbers, and avoid jargon."
        )

        payload = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 220,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    json=payload,
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                )
                response.raise_for_status()
                body = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM narrative unavailable for card=%s: %s", explain.card_id, exc)
            return FALLBACK_NARRATIVE

        try:
            content = body.get("content", [])
            if not content:
                return FALLBACK_NARRATIVE
            text = content[0].get("text")
            return text.strip() if isinstance(text, str) and text.strip() else FALLBACK_NARRATIVE
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM narrative unavailable for card=%s: %s", explain.card_id, exc)
            return FALLBACK_NARRATIVE
