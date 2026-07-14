"""Usage log model — append-only ledger for analytics and cost reporting."""

from __future__ import annotations

import uuid

from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, UUIDMixin


class UsageLog(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "usage_logs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID | None] = mapped_column(index=True, nullable=True)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(index=True, nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
