"""Google Gemini provider implementation (google-genai SDK)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from google import genai
from google.genai import types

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


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str | None) -> None:
        super().__init__(api_key)
        self._client = genai.Client(api_key=api_key) if api_key else None

    def _to_contents(self, messages: list[ChatMessage]) -> list[types.Content]:
        contents: list[types.Content] = []
        for msg in messages:
            role = "model" if msg.role == "assistant" else "user"
            parts: list[types.Part] = [types.Part.from_text(text=msg.content)]
            for image in msg.images:
                import base64

                parts.append(
                    types.Part.from_bytes(
                        data=base64.b64decode(image["data"]),
                        mime_type=image["media_type"],
                    )
                )
            contents.append(types.Content(role=role, parts=parts))
        return contents

    async def complete(
        self,
        *,
        messages: list[ChatMessage],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> CompletionResult:
        if self._client is None:
            raise ProviderError("Gemini provider is not configured.")
        system, turns = self._split_system(messages)
        try:
            response = await self._client.aio.models.generate_content(
                model=model,
                contents=self._to_contents(turns),
                config=types.GenerateContentConfig(
                    system_instruction=system or None,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gemini completion failed")
            raise ProviderError(f"Gemini error: {exc}") from exc

        usage = response.usage_metadata
        return CompletionResult(
            content=response.text or "",
            model=model,
            prompt_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            completion_tokens=getattr(usage, "candidates_token_count", 0) or 0,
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
            raise ProviderError("Gemini provider is not configured.")
        system, turns = self._split_system(messages)
        prompt_tokens = count_message_tokens(
            [{"role": m.role, "content": m.content} for m in turns], model
        )
        collected: list[str] = []
        completion_tokens = 0
        try:
            stream = await self._client.aio.models.generate_content_stream(
                model=model,
                contents=self._to_contents(turns),
                config=types.GenerateContentConfig(
                    system_instruction=system or None,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            async for chunk in stream:
                text = chunk.text or ""
                if text:
                    collected.append(text)
                    yield StreamEvent(delta=text)
                if chunk.usage_metadata is not None:
                    prompt_tokens = (
                        getattr(chunk.usage_metadata, "prompt_token_count", 0) or prompt_tokens
                    )
                    completion_tokens = (
                        getattr(chunk.usage_metadata, "candidates_token_count", 0)
                        or completion_tokens
                    )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gemini streaming failed")
            raise ProviderError(f"Gemini stream error: {exc}") from exc

        if not completion_tokens:
            completion_tokens = count_tokens("".join(collected), model)
        yield StreamEvent(
            done=True,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
