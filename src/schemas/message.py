"""Message + conversation response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from src.models.message import MessageRole
from src.schemas.common import ORMModel


class MessageResponse(ORMModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: MessageRole
    content: str
    provider: str | None = None
    model: str | None = None
    prompt_tokens: int
    completion_tokens: int
    tokens_used: int
    cost: float
    created_at: datetime


class ConversationSummary(ORMModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID
    title: str | None = None
    external_user_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageResponse] = []
