"""Unit tests for the provider factory and fallback chain."""

from __future__ import annotations

import pytest

from src.services.llm.claude_provider import ClaudeProvider
from src.services.llm.factory import ProviderFactory
from src.services.llm.openai_provider import OpenAIProvider


def test_get_resolves_aliases():
    factory = ProviderFactory()
    assert isinstance(factory.get("claude"), ClaudeProvider)
    assert isinstance(factory.get("gpt"), OpenAIProvider)


def test_get_caches_instances():
    factory = ProviderFactory()
    assert factory.get("anthropic") is factory.get("anthropic")


def test_unknown_provider_raises():
    factory = ProviderFactory()
    with pytest.raises(ValueError):
        factory.get("does-not-exist")


def test_fallback_chain_only_includes_configured(monkeypatch):
    from src.services.llm import factory as factory_module

    monkeypatch.setattr(factory_module.settings, "openai_api_key", "sk-test")
    monkeypatch.setattr(factory_module.settings, "anthropic_api_key", None)
    monkeypatch.setattr(factory_module.settings, "google_api_key", None)
    monkeypatch.setattr(
        factory_module.settings, "provider_fallback_order", ["anthropic", "openai", "gemini"]
    )

    factory = ProviderFactory()
    chain = factory.fallback_chain("openai")
    names = [p.name for p in chain]
    assert names == ["openai"]
