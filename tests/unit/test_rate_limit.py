"""Unit tests for the sliding-window rate limiter."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from src.api.middleware import rate_limit
from src.core.exceptions import RateLimitError


async def test_allows_when_under_limit(monkeypatch):
    fake = AsyncMock()
    fake.eval = AsyncMock(return_value=1)
    monkeypatch.setattr(rate_limit, "get_redis", lambda: fake)
    # Should not raise.
    await rate_limit.enforce_rate_limit("key-1")
    fake.eval.assert_awaited_once()


async def test_blocks_when_over_limit(monkeypatch):
    fake = AsyncMock()
    fake.eval = AsyncMock(return_value=0)
    monkeypatch.setattr(rate_limit, "get_redis", lambda: fake)
    with pytest.raises(RateLimitError):
        await rate_limit.enforce_rate_limit("key-2")
