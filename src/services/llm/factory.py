"""Provider registry / factory with fallback ordering."""

from __future__ import annotations

from src.core.config import settings
from src.services.llm.base import LLMProvider
from src.services.llm.claude_provider import ClaudeProvider
from src.services.llm.gemini_provider import GeminiProvider
from src.services.llm.openai_provider import OpenAIProvider

# Aliases so callers can use either the canonical name or a common synonym.
_ALIASES = {
    "claude": "anthropic",
    "gpt": "openai",
    "google": "gemini",
}


class ProviderFactory:
    """Lazily instantiates and caches provider singletons."""

    def __init__(self) -> None:
        self._cache: dict[str, LLMProvider] = {}

    def _build(self, name: str) -> LLMProvider:
        if name == "openai":
            return OpenAIProvider(settings.openai_api_key)
        if name == "anthropic":
            return ClaudeProvider(settings.anthropic_api_key)
        if name == "gemini":
            return GeminiProvider(settings.google_api_key)
        raise ValueError(f"Unknown provider: {name}")

    def get(self, name: str) -> LLMProvider:
        canonical = _ALIASES.get(name.lower(), name.lower())
        if canonical not in self._cache:
            self._cache[canonical] = self._build(canonical)
        return self._cache[canonical]

    def fallback_chain(self, primary: str) -> list[LLMProvider]:
        """Return the primary provider followed by configured fallbacks.

        Only providers with credentials are included, de-duplicated, primary first.
        """

        ordered: list[str] = [primary]
        for name in settings.provider_fallback_order:
            if name not in ordered:
                ordered.append(name)

        chain: list[LLMProvider] = []
        seen: set[str] = set()
        for name in ordered:
            provider = self.get(name)
            if provider.name in seen:
                continue
            if provider.is_configured:
                chain.append(provider)
                seen.add(provider.name)
        return chain


provider_factory = ProviderFactory()
