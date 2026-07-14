"""OpenAI provider implementation (GPT-4o family)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from src.core.exceptions import ProviderError
from src.core.logging import get_logger
from src.services.llm.base import (
    ChatMessage,
    CompletionResult,
    LLMProvider,
    StreamEvent,
)
from src.utils.token_counter import count_message_tokens, count_tokens

logger = get_logger(__name__)


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str | None) -> None:
        super().__init__(api_key)
        self._client = AsyncOpenAI(api_key=api_key) if api_key else None

    def _to_openai_messages(self, messages: list[ChatMessage]) -> list[dict]:
        payload: list[dict] = []
        for msg in messages:
            if msg.images:
                parts: list[dict] = [{"type": "text", "text": msg.content}]
                for image in msg.images:
                    parts.append(
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image['media_type']};base64,{image['data']}"
                            },
                        }
                    )
                payload.append({"role": msg.role, "content": parts})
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
            raise ProviderError("OpenAI provider is not configured.")
        try:
            response = await self._client.chat.completions.create(
                model=model,
                messages=self._to_openai_messages(messages),
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # noqa: BLE001 - normalize SDK errors
            logger.exception("OpenAI completion failed")
            raise ProviderError(f"OpenAI error: {exc}") from exc

        choice = response.choices[0]
        usage = response.usage
        return CompletionResult(
            content=choice.message.content or "",
            model=model,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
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
            raise ProviderError("OpenAI provider is not configured.")
        prompt_tokens = count_message_tokens(
            [{"role": m.role, "content": m.content} for m in messages], model
        )
        collected: list[str] = []
        try:
            stream = await self._client.chat.completions.create(
                model=model,
                messages=self._to_openai_messages(messages),
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                stream_options={"include_usage": True},
            )
            final_prompt = prompt_tokens
            final_completion = 0
            async for chunk in stream:
                if chunk.usage is not None:
                    final_prompt = chunk.usage.prompt_tokens
                    final_completion = chunk.usage.completion_tokens
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    collected.append(delta)
                    yield StreamEvent(delta=delta)
        except Exception as exc:  # noqa: BLE001
            logger.exception("OpenAI streaming failed")
            raise ProviderError(f"OpenAI stream error: {exc}") from exc

        if not final_completion:
            final_completion = count_tokens("".join(collected), model)
        yield StreamEvent(
            done=True,
            prompt_tokens=final_prompt,
            completion_tokens=final_completion,
        )
