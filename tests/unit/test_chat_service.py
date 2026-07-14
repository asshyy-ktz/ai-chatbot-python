"""Service-level tests: provider fallback and persistence."""

from __future__ import annotations

import pytest

from src.core.exceptions import AllProvidersFailedError, ModerationError, ProviderError
from src.schemas.chat import ChatRequest
from src.services.chat_service import ChatService
from src.services.llm.base import CompletionResult, StreamEvent


class _FailingProvider:
    name = "openai"
    is_configured = True

    async def complete(self, **_):
        raise ProviderError("boom")

    async def stream(self, **_):  # pragma: no cover - not used here
        raise ProviderError("boom")
        yield StreamEvent(done=True)


class _OkProvider:
    name = "anthropic"
    is_configured = True

    async def complete(self, *, model, **_):
        return CompletionResult(
            content="recovered", model=model, prompt_tokens=3, completion_tokens=2
        )

    async def stream(self, **_):  # pragma: no cover
        yield StreamEvent(done=True)


async def _no_moderation(text):
    from src.services.moderation_service import ModerationResult

    return ModerationResult(flagged=False, categories=[])


async def test_fallback_recovers_after_primary_failure(session_factory, seeded, monkeypatch):
    monkeypatch.setattr(
        "src.services.chat_service.provider_factory.fallback_chain",
        lambda primary: [_FailingProvider(), _OkProvider()],
    )
    monkeypatch.setattr(
        "src.services.moderation_service.ModerationService.check",
        staticmethod(_no_moderation),
    )

    async with session_factory() as session:
        service = ChatService(session)
        request = ChatRequest(chatbot_id=seeded["chatbot_id"], message="hello")
        response = await service.send_message(seeded["tenant_id"], request)
        await session.commit()

    assert response.message.content == "recovered"
    assert response.usage.total_tokens == 5


async def test_all_providers_failing_raises(session_factory, seeded, monkeypatch):
    monkeypatch.setattr(
        "src.services.chat_service.provider_factory.fallback_chain",
        lambda primary: [_FailingProvider()],
    )
    monkeypatch.setattr(
        "src.services.moderation_service.ModerationService.check",
        staticmethod(_no_moderation),
    )

    async with session_factory() as session:
        service = ChatService(session)
        request = ChatRequest(chatbot_id=seeded["chatbot_id"], message="hello")
        with pytest.raises(AllProvidersFailedError):
            await service.send_message(seeded["tenant_id"], request)


async def test_moderation_blocks_message(session_factory, seeded, monkeypatch):
    async def _flag(text):
        from src.services.moderation_service import ModerationResult

        return ModerationResult(flagged=True, categories=["weapons"], reason="local")

    monkeypatch.setattr(
        "src.services.moderation_service.ModerationService.check", staticmethod(_flag)
    )

    async with session_factory() as session:
        service = ChatService(session)
        request = ChatRequest(chatbot_id=seeded["chatbot_id"], message="bad")
        with pytest.raises(ModerationError):
            await service.send_message(seeded["tenant_id"], request)
