"""Abstract LLM provider interface and shared value objects.

Concrete providers translate a normalized message list into their native SDK
calls and yield a uniform :class:`CompletionResult` / stream of
:class:`StreamEvent` objects so the service layer stays provider-agnostic.
"""

from __future__ import annotations

import abc
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ChatMessage:
    """Normalized message passed to a provider."""

    role: str  # "system" | "user" | "assistant"
    content: str
    # Optional vision attachments: list of {"media_type", "data" (base64)}.
    images: list[dict[str, str]] = field(default_factory=list)


@dataclass
class CompletionResult:
    """Result of a non-streaming completion."""

    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class StreamEvent:
    """One streaming event. ``done`` marks the terminal event with usage."""

    delta: str = ""
    done: bool = False
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(abc.ABC):
    """Common interface implemented by every provider."""

    name: str

    def __init__(self, api_key: str | None) -> None:
        self.api_key = api_key

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @abc.abstractmethod
    async def complete(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> CompletionResult:
        """Return a full completion in one shot."""

    @abc.abstractmethod
    async def stream(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        """Yield incremental :class:`StreamEvent` objects, ending with ``done``."""

    @staticmethod
    def _split_system(messages: list[ChatMessage]) -> tuple[str | None, list[ChatMessage]]:
        """Separate a leading system message from the conversation turns."""

        system: str | None = None
        rest: list[ChatMessage] = []
        for msg in messages:
            if msg.role == "system" and system is None:
                system = msg.content
            else:
                rest.append(msg)
        return system, rest
