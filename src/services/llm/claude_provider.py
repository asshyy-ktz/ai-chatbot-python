"""Anthropic Claude provider implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic

from src.core.exceptions import ProviderError
from src.core.logging import get_logger
from src.services.llm.base import (
    ChatMessage,
    CompletionResult,
    LLMProvider,
    StreamEvent,
)

logger = get_logger(__name__)


class ClaudeProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str | None) -> None:
        super().__init__(api_key)
        self._client = AsyncAnthropic(api_key=api_key) if api_key else None

    def _to_anthropic_messages(self, messages: list[ChatMessage]) -> list[dict]:
        payload: list[dict] = []
        for msg in messages:
            if msg.images:
                blocks: list[dict] = []
                for image in msg.images:
                    blocks.append(
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": image["media_type"],
                                "data": image["data"],
                            },
                        }
                    )
                blocks.append({"type": "text", "text": msg.content})
                payload.append({"role": msg.role, "content": blocks})
            else:
                payload.append({"role": msg.role, "content": msg.content})
        return payload

    async def complete(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> CompletionResult:
        if self._client is None:
            raise ProviderError("Anthropic provider is not configured.")
        system, turns = self._split_system(messages)
        try:
            response = await self._client.messages.create(
                model=model,
                system=system or "",
                messages=self._to_anthropic_messages(turns),
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Anthropic completion failed")
            raise ProviderError(f"Anthropic error: {exc}") from exc

        content = "".join(block.text for block in response.content if block.type == "text")
        return CompletionResult(
            content=content,
            model=model,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
            raw=response.model_dump(),
        )

    async def stream(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[StreamEvent]:
        if self._client is None:
            raise ProviderError("Anthropic provider is not configured.")
        system, turns = self._split_system(messages)
        prompt_tokens = 0
        completion_tokens = 0
        try:
            async with self._client.messages.stream(
                model=model,
                system=system or "",
                messages=self._to_anthropic_messages(turns),
                temperature=temperature,
                max_tokens=max_tokens,
            ) as stream:
                async for text in stream.text_stream:
                    if text:
                        yield StreamEvent(delta=text)
                final = await stream.get_final_message()
                prompt_tokens = final.usage.input_tokens
                completion_tokens = final.usage.output_tokens
        except Exception as exc:  # noqa: BLE001
            logger.exception("Anthropic streaming failed")
            raise ProviderError(f"Anthropic stream error: {exc}") from exc

        yield StreamEvent(
            done=True,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
