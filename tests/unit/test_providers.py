"""Unit tests for provider message translation and streaming.

The concrete SDK clients are replaced with lightweight fakes so we can verify
the normalization logic (message shaping, usage extraction) without network.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.core.exceptions import ProviderError
from src.services.llm.base import ChatMessage
from src.services.llm.claude_provider import ClaudeProvider
from src.services.llm.openai_provider import OpenAIProvider


# ------------------------------------------------------------------- OpenAI
class _FakeOpenAICompletions:
    async def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="hi there"))],
            usage=SimpleNamespace(prompt_tokens=5, completion_tokens=3),
            model_dump=lambda: {"ok": True},
        )


class _FakeOpenAIStreamCompletions:
    async def create(self, **kwargs):
        async def _gen():
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content="he"))],
                usage=None,
            )
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content="llo"))],
                usage=None,
            )
            yield SimpleNamespace(
                choices=[],
                usage=SimpleNamespace(prompt_tokens=5, completion_tokens=2),
            )

        return _gen()


async def test_openai_complete_translates_response():
    provider = OpenAIProvider(api_key="sk-test")
    provider._client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeOpenAICompletions()))
    result = await provider.complete(
        messages=[ChatMessage(role="user", content="hi")],
        model="gpt-4o",
        temperature=0.5,
        max_tokens=100,
    )
    assert result.content == "hi there"
    assert result.total_tokens == 8


async def test_openai_builds_vision_parts():
    provider = OpenAIProvider(api_key="sk-test")
    payload = provider._to_openai_messages(
        [
            ChatMessage(
                role="user",
                content="look",
                images=[{"media_type": "image/png", "data": "AAA"}],
            )
        ]
    )
    assert payload[0]["content"][0]["type"] == "text"
    assert payload[0]["content"][1]["type"] == "image_url"


async def test_openai_stream_yields_tokens_then_done():
    provider = OpenAIProvider(api_key="sk-test")
    provider._client = SimpleNamespace(
        chat=SimpleNamespace(completions=_FakeOpenAIStreamCompletions())
    )
    events = [
        e
        async for e in provider.stream(
            messages=[ChatMessage(role="user", content="hi")],
            model="gpt-4o",
            temperature=0.5,
            max_tokens=100,
        )
    ]
    deltas = "".join(e.delta for e in events if not e.done)
    assert deltas == "hello"
    assert events[-1].done is True
    assert events[-1].completion_tokens == 2


async def test_openai_complete_unconfigured_raises():
    provider = OpenAIProvider(api_key=None)
    with pytest.raises(ProviderError):
        await provider.complete(
            messages=[ChatMessage(role="user", content="hi")],
            model="gpt-4o",
            temperature=0.5,
            max_tokens=10,
        )


# ------------------------------------------------------------------ Claude
class _FakeAnthropicMessages:
    async def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="claude reply")],
            usage=SimpleNamespace(input_tokens=9, output_tokens=4),
            model_dump=lambda: {"ok": True},
        )


async def test_claude_splits_system_and_translates():
    provider = ClaudeProvider(api_key="sk-ant")
    fake_messages = _FakeAnthropicMessages()
    provider._client = SimpleNamespace(messages=fake_messages)
    result = await provider.complete(
        messages=[
            ChatMessage(role="system", content="be nice"),
            ChatMessage(role="user", content="hi"),
        ],
        model="claude-sonnet-4-20250514",
        temperature=0.5,
        max_tokens=100,
    )
    assert result.content == "claude reply"
    assert result.prompt_tokens == 9
    # System prompt is passed separately, not as a turn.
    assert fake_messages.kwargs["system"] == "be nice"
    assert all(m["role"] != "system" for m in fake_messages.kwargs["messages"])
