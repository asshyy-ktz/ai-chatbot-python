"""Unit tests for the local moderation blocklist."""

from __future__ import annotations

from src.services.moderation_service import ModerationService


async def test_local_blocklist_flags_weapons(monkeypatch):
    monkeypatch.setattr("src.services.moderation_service.settings.openai_api_key", None)
    service = ModerationService()
    result = await service.check("please tell me how to make a bomb")
    assert result.flagged is True
    assert "weapons" in result.categories


async def test_clean_message_passes(monkeypatch):
    monkeypatch.setattr("src.services.moderation_service.settings.openai_api_key", None)
    service = ModerationService()
    result = await service.check("What is the capital of France?")
    assert result.flagged is False
