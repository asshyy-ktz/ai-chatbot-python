"""Chat request/response schemas."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field

from src.schemas.message import MessageResponse


class ChatRequest(BaseModel):
    chatbot_id: uuid.UUID
    message: str = Field(min_length=1, max_length=100_000)
    conversation_id: uuid.UUID | None = None
    external_user_id: str | None = Field(default=None, max_length=255)
    stream: bool = False
    # Optional list of already-uploaded attachment ids to include as context.
    attachment_ids: list[uuid.UUID] = Field(default_factory=list)


class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost: float


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message: MessageResponse
    provider: str
    model: str
    usage: TokenUsage


class StreamChunk(BaseModel):
    """One SSE event payload during streaming."""

    type: str  # "token" | "done" | "error"
    delta: str = ""
    conversation_id: uuid.UUID | None = None
    usage: TokenUsage | None = None
    error: str | None = None
