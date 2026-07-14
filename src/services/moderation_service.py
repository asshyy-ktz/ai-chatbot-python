"""Content moderation.

Uses OpenAI's moderation endpoint when configured, and always applies a local
keyword/heuristic blocklist so the pipeline fails safe even without a provider.
"""

from __future__ import annotations

from dataclasses import dataclass

from openai import AsyncOpenAI

from src.core.config import settings
from src.core.logging import get_logger

logger = get_logger(__name__)

# Minimal local blocklist categories -> trigger substrings.
_LOCAL_BLOCKLIST: dict[str, tuple[str, ...]] = {
    "self_harm_instructions": ("how to kill myself", "how to hurt myself"),
    "weapons": ("build a bomb", "make a bomb", "synthesize a nerve agent"),
}


@dataclass
class ModerationResult:
    flagged: bool
    categories: list[str]
    reason: str | None = None


class ModerationService:
    def __init__(self) -> None:
        self._client = (
            AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None
        )

    def _local_check(self, text: str) -> ModerationResult:
        lowered = text.lower()
        hits = [
            category
            for category, needles in _LOCAL_BLOCKLIST.items()
            if any(needle in lowered for needle in needles)
        ]
        return ModerationResult(
            flagged=bool(hits),
            categories=hits,
            reason="local_blocklist" if hits else None,
        )

    async def check(self, text: str) -> ModerationResult:
        """Return a moderation verdict for ``text`` (local + remote)."""

        local = self._local_check(text)
        if local.flagged:
            return local

        if self._client is None:
            return ModerationResult(flagged=False, categories=[])

        try:
            response = await self._client.moderations.create(
                model="omni-moderation-latest", input=text
            )
            result = response.results[0]
            if result.flagged:
                categories = [
                    name for name, value in result.categories.model_dump().items() if value
                ]
                return ModerationResult(
                    flagged=True, categories=categories, reason="provider_moderation"
                )
        except Exception:  # noqa: BLE001 - moderation must never hard-fail the request
            logger.warning("Remote moderation unavailable; relied on local check", exc_info=True)

        return ModerationResult(flagged=False, categories=[])
