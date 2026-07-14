"""Chat orchestration: moderation, memory, provider fallback, persistence."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import (
    AllProvidersFailedError,
    ModerationError,
    NotFoundError,
    ProviderError,
)
from src.core.logging import get_logger
from src.models.chatbot import Chatbot
from src.models.conversation import Conversation
from src.models.message import Message, MessageRole
from src.models.usage_log import UsageLog
from src.models.webhook_config import WebhookEvent
from src.repositories.chatbot_repo import ChatbotRepository
from src.repositories.conversation_repo import ConversationRepository
from src.repositories.message_repo import MessageRepository
from src.schemas.chat import ChatRequest, ChatResponse, StreamChunk, TokenUsage
from src.schemas.message import MessageResponse
from src.services.llm.base import ChatMessage, CompletionResult, StreamEvent
from src.services.llm.factory import provider_factory
from src.services.memory_service import MemoryService
from src.services.moderation_service import ModerationService
from src.services.webhook_service import WebhookService
from src.utils.cost_calculator import estimate_cost

logger = get_logger(__name__)


@dataclass
class _Prepared:
    chatbot: Chatbot
    conversation: Conversation
    context: list[ChatMessage]


class ChatService:
    """High-level entry point used by the API layer for chat interactions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.chatbots = ChatbotRepository(session)
        self.conversations = ConversationRepository(session)
        self.messages = MessageRepository(session)
        self.memory = MemoryService()
        self.moderation = ModerationService()
        self.webhooks = WebhookService(session)

    # ------------------------------------------------------------------ setup
    async def _prepare(
        self,
        tenant_id: uuid.UUID,
        request: ChatRequest,
        attachments: list[ChatMessage] | None = None,
    ) -> _Prepared:
        chatbot = await self.chatbots.get_for_tenant(request.chatbot_id, tenant_id)
        if chatbot is None or not chatbot.is_active:
            raise NotFoundError("Chatbot not found or inactive.")

        moderation = await self.moderation.check(request.message)
        if moderation.flagged:
            await self.webhooks.dispatch(
                tenant_id,
                WebhookEvent.MODERATION_BLOCKED,
                {"categories": moderation.categories, "chatbot_id": str(chatbot.id)},
            )
            raise ModerationError(
                "Message blocked by content moderation.",
                details={"categories": moderation.categories},
            )

        conversation = await self._get_or_create_conversation(tenant_id, request, chatbot)

        history = await self._load_history(conversation)
        # Attachments enrich the newest user turn as extra context.
        user_content = request.message
        images: list[dict[str, str]] = []
        for att in attachments or []:
            if att.images:
                images.extend(att.images)
            if att.content:
                user_content = f"{user_content}\n\n[Attachment context]\n{att.content}"
        history.append({"role": "user", "content": user_content, "images": images})

        context = self.memory.build_context(
            system_prompt=chatbot.system_prompt,
            history=history,
            model=chatbot.model,
        )
        return _Prepared(chatbot=chatbot, conversation=conversation, context=context)

    async def _get_or_create_conversation(
        self, tenant_id: uuid.UUID, request: ChatRequest, chatbot: Chatbot
    ) -> Conversation:
        if request.conversation_id is not None:
            conversation = await self.conversations.get_for_tenant(
                request.conversation_id, tenant_id
            )
            if conversation is None:
                raise NotFoundError("Conversation not found.")
            return conversation

        conversation = Conversation(
            tenant_id=tenant_id,
            chatbot_id=chatbot.id,
            external_user_id=request.external_user_id,
            title=request.message[:60],
        )
        conversation = await self.conversations.add(conversation)
        await self.webhooks.dispatch(
            tenant_id,
            WebhookEvent.CONVERSATION_CREATED,
            {"conversation_id": str(conversation.id)},
        )
        return conversation

    async def _load_history(self, conversation: Conversation) -> list[dict]:
        cached = await self.memory.get_cached(conversation.id)
        if cached is not None:
            return list(cached)
        stored = await self.messages.list_for_conversation(conversation.id)
        history = [{"role": m.role.value, "content": m.content} for m in stored]
        await self.memory.set_cached(conversation.id, history)
        return history

    # ------------------------------------------------------------ persistence
    async def _persist_turn(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation: Conversation,
        chatbot: Chatbot,
        user_text: str,
        assistant_text: str,
        provider_name: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> Message:
        cost = estimate_cost(model, prompt_tokens, completion_tokens)

        user_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=user_text,
            provider=provider_name,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=0,
            tokens_used=prompt_tokens,
            cost=0.0,
        )
        assistant_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=assistant_text,
            provider=provider_name,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            tokens_used=prompt_tokens + completion_tokens,
            cost=cost,
        )
        await self.messages.add(user_msg)
        assistant_msg = await self.messages.add(assistant_msg)

        self.session.add(
            UsageLog(
                tenant_id=tenant_id,
                chatbot_id=chatbot.id,
                conversation_id=conversation.id,
                provider=provider_name,
                model=model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                cost=cost,
            )
        )

        # Keep the Redis cache coherent with what was persisted.
        await self.memory.append(conversation.id, {"role": "user", "content": user_text})
        await self.memory.append(conversation.id, {"role": "assistant", "content": assistant_text})
        return assistant_msg

    # ------------------------------------------------------------ completion
    async def _complete_with_fallback(
        self, chatbot: Chatbot, context: list[ChatMessage]
    ) -> CompletionResult:
        chain = provider_factory.fallback_chain(chatbot.provider)
        if not chain:
            raise AllProvidersFailedError("No LLM providers are configured.")

        last_error: Exception | None = None
        for provider in chain:
            model = (
                chatbot.model
                if provider.name == chatbot.provider
                else _default_model(provider.name)
            )
            try:
                return await provider.complete(
                    messages=context,
                    model=model,
                    temperature=chatbot.temperature,
                    max_tokens=min(chatbot.max_tokens, settings.max_output_tokens),
                )
            except ProviderError as exc:
                logger.warning("Provider %s failed, trying next", provider.name)
                last_error = exc
                continue
        raise AllProvidersFailedError(
            "All providers failed.", details={"last_error": str(last_error)}
        )

    async def send_message(
        self,
        tenant_id: uuid.UUID,
        request: ChatRequest,
        attachments: list[ChatMessage] | None = None,
    ) -> ChatResponse:
        prepared = await self._prepare(tenant_id, request, attachments)
        result = await self._complete_with_fallback(prepared.chatbot, prepared.context)
        provider_name = _provider_for_model(result.model, prepared.chatbot.provider)

        assistant_msg = await self._persist_turn(
            tenant_id=tenant_id,
            conversation=prepared.conversation,
            chatbot=prepared.chatbot,
            user_text=request.message,
            assistant_text=result.content,
            provider_name=provider_name,
            model=result.model,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
        )

        await self.webhooks.dispatch(
            tenant_id,
            WebhookEvent.MESSAGE_COMPLETED,
            {
                "conversation_id": str(prepared.conversation.id),
                "message_id": str(assistant_msg.id),
            },
        )

        return ChatResponse(
            conversation_id=prepared.conversation.id,
            message=MessageResponse.model_validate(assistant_msg),
            provider=provider_name,
            model=result.model,
            usage=TokenUsage(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                cost=assistant_msg.cost,
            ),
        )

    # ------------------------------------------------------------- streaming
    async def stream_message(
        self,
        tenant_id: uuid.UUID,
        request: ChatRequest,
        attachments: list[ChatMessage] | None = None,
    ) -> AsyncIterator[StreamChunk]:
        prepared = await self._prepare(tenant_id, request, attachments)
        chatbot = prepared.chatbot

        chain = provider_factory.fallback_chain(chatbot.provider)
        if not chain:
            yield StreamChunk(type="error", error="No LLM providers configured.")
            return

        provider = chain[0]
        model = chatbot.model
        collected: list[str] = []
        final: StreamEvent | None = None

        try:
            async for event in provider.stream(
                messages=prepared.context,
                model=model,
                temperature=chatbot.temperature,
                max_tokens=min(chatbot.max_tokens, settings.max_output_tokens),
            ):
                if event.done:
                    final = event
                    break
                collected.append(event.delta)
                yield StreamChunk(
                    type="token",
                    delta=event.delta,
                    conversation_id=prepared.conversation.id,
                )
        except ProviderError as exc:
            yield StreamChunk(type="error", error=str(exc))
            return

        assistant_text = "".join(collected)
        prompt_tokens = final.prompt_tokens if final else 0
        completion_tokens = final.completion_tokens if final else 0

        assistant_msg = await self._persist_turn(
            tenant_id=tenant_id,
            conversation=prepared.conversation,
            chatbot=chatbot,
            user_text=request.message,
            assistant_text=assistant_text,
            provider_name=provider.name,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )
        # Commit streamed turn before signalling completion to the client.
        await self.session.commit()

        await self.webhooks.dispatch(
            tenant_id,
            WebhookEvent.MESSAGE_COMPLETED,
            {
                "conversation_id": str(prepared.conversation.id),
                "message_id": str(assistant_msg.id),
            },
        )

        yield StreamChunk(
            type="done",
            conversation_id=prepared.conversation.id,
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                cost=assistant_msg.cost,
            ),
        )


def _default_model(provider_name: str) -> str:
    return {
        "openai": settings.openai_default_model,
        "anthropic": settings.anthropic_default_model,
        "gemini": settings.gemini_default_model,
    }.get(provider_name, settings.anthropic_default_model)


def _provider_for_model(model: str, primary: str) -> str:
    """Map a returned model back to a provider name for logging/attribution."""

    if model.startswith("gpt") or model.startswith("o1") or model.startswith("o3"):
        return "openai"
    if model.startswith("claude"):
        return "anthropic"
    if model.startswith("gemini"):
        return "gemini"
    return primary
