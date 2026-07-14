"""Conversation memory: Redis session cache + context-window management."""

from __future__ import annotations

import json
import uuid

from src.core.config import settings
from src.core.logging import get_logger
from src.services.llm.base import ChatMessage
from src.utils.redis_client import get_redis
from src.utils.token_counter import count_message_tokens

logger = get_logger(__name__)


class MemoryService:
    """Caches active conversation turns in Redis and trims to a token budget."""

    def __init__(self) -> None:
        self._redis = get_redis()
        self._ttl = settings.session_ttl_seconds

    @staticmethod
    def _key(conversation_id: uuid.UUID) -> str:
        return f"conversation:{conversation_id}:messages"

    async def get_cached(self, conversation_id: uuid.UUID) -> list[dict] | None:
        raw = await self._redis.get(self._key(conversation_id))
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:  # pragma: no cover - defensive
            return None

    async def set_cached(self, conversation_id: uuid.UUID, messages: list[dict]) -> None:
        await self._redis.set(
            self._key(conversation_id),
            json.dumps(messages),
            ex=self._ttl,
        )

    async def append(self, conversation_id: uuid.UUID, message: dict) -> None:
        cached = await self.get_cached(conversation_id) or []
        cached.append(message)
        await self.set_cached(conversation_id, cached)

    async def invalidate(self, conversation_id: uuid.UUID) -> None:
        await self._redis.delete(self._key(conversation_id))

    def build_context(
        self,
        *,
        system_prompt: str,
        history: list[dict],
        model: str,
        max_context_tokens: int | None = None,
    ) -> list[ChatMessage]:
        """Assemble the prompt, truncating oldest turns to fit the token budget.

        The system prompt and the most recent turn are always retained.
        """

        budget = max_context_tokens or settings.max_context_tokens
        # Reserve room for the response.
        budget = max(1, budget - settings.max_output_tokens)

        system_tokens = count_message_tokens([{"role": "system", "content": system_prompt}], model)
        available = budget - system_tokens

        # Walk from newest to oldest, keeping messages that fit.
        kept_reversed: list[dict] = []
        running = 0
        for message in reversed(history):
            cost = count_message_tokens([message], model)
            if running + cost > available and kept_reversed:
                logger.info(
                    "Truncating conversation context to fit token budget",
                    extra={"dropped_at_tokens": running},
                )
                break
            kept_reversed.append(message)
            running += cost

        kept = list(reversed(kept_reversed))
        context = [ChatMessage(role="system", content=system_prompt)]
        for message in kept:
            context.append(
                ChatMessage(
                    role=message["role"],
                    content=message["content"],
                    images=message.get("images", []),
                )
            )
        return context
