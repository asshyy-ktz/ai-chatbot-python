"""Unit tests for context-window management and Redis caching."""

from __future__ import annotations

import uuid

import pytest

from src.services.memory_service import MemoryService


def test_build_context_prepends_system_prompt():
    memory = MemoryService()
    history = [{"role": "user", "content": "hi"}]
    context = memory.build_context(system_prompt="You are a bot.", history=history, model="gpt-4o")
    assert context[0].role == "system"
    assert context[0].content == "You are a bot."
    assert context[-1].content == "hi"


def test_build_context_truncates_to_budget():
    memory = MemoryService()
    history = [{"role": "user", "content": "word " * 50} for _ in range(50)]
    context = memory.build_context(
        system_prompt="sys",
        history=history,
        model="gpt-4o",
        max_context_tokens=200,
    )
    # System prompt always present, and older turns dropped.
    assert context[0].role == "system"
    assert len(context) < len(history) + 1


async def test_cache_roundtrip(fake_redis):
    memory = MemoryService()
    conv_id = uuid.uuid4()
    await memory.set_cached(conv_id, [{"role": "user", "content": "hi"}])
    cached = await memory.get_cached(conv_id)
    assert cached == [{"role": "user", "content": "hi"}]

    await memory.append(conv_id, {"role": "assistant", "content": "yo"})
    cached = await memory.get_cached(conv_id)
    assert len(cached) == 2

    await memory.invalidate(conv_id)
    assert await memory.get_cached(conv_id) is None


@pytest.mark.parametrize("model", ["gpt-4o", "claude-sonnet-4-20250514", "gemini-2.5-flash"])
def test_build_context_supports_all_models(model):
    memory = MemoryService()
    context = memory.build_context(
        system_prompt="sys", history=[{"role": "user", "content": "hi"}], model=model
    )
    assert len(context) == 2
