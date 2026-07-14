"""Chatbot model — a configured assistant (provider, model, prompt, params)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.models.conversation import Conversation
    from src.models.tenant import Tenant


class Chatbot(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "chatbots"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    system_prompt: Mapped[str] = mapped_column(
        Text, default="You are a helpful assistant.", nullable=False
    )
    provider: Mapped[str] = mapped_column(String(32), default="anthropic", nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    temperature: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=4096, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    tenant: Mapped[Tenant] = relationship(back_populates="chatbots")
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="chatbot", cascade="all, delete-orphan"
    )
