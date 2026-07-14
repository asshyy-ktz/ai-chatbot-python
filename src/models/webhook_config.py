"""Webhook configuration model — per-tenant event callbacks."""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, UUIDMixin


class WebhookEvent(enum.StrEnum):
    MESSAGE_CREATED = "message.created"
    MESSAGE_COMPLETED = "message.completed"
    CONVERSATION_CREATED = "conversation.created"
    MODERATION_BLOCKED = "moderation.blocked"


class WebhookConfig(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "webhook_configs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    # Secret used to HMAC-sign delivered payloads.
    secret: Mapped[str] = mapped_column(String(255), nullable=False)
    event: Mapped[WebhookEvent] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
