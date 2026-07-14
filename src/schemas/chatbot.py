"""Chatbot request/response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from src.schemas.common import ORMModel


class ChatbotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    system_prompt: str = Field(default="You are a helpful assistant.", max_length=20_000)
    provider: str = Field(default="anthropic", pattern="^(openai|anthropic|gemini)$")
    model: str = Field(min_length=1, max_length=128)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1, le=32_000)


class ChatbotUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    system_prompt: str | None = Field(default=None, max_length=20_000)
    provider: str | None = Field(default=None, pattern="^(openai|anthropic|gemini)$")
    model: str | None = Field(default=None, min_length=1, max_length=128)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1, le=32_000)
    is_active: bool | None = None


class ChatbotResponse(ORMModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    system_prompt: str
    provider: str
    model: str
    temperature: float
    max_tokens: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
