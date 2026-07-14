"""Chatbot repository — tenant-scoped queries."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from src.models.chatbot import Chatbot
from src.repositories.base import BaseRepository


class ChatbotRepository(BaseRepository[Chatbot]):
    model = Chatbot

    async def get_for_tenant(self, chatbot_id: uuid.UUID, tenant_id: uuid.UUID) -> Chatbot | None:
        result = await self.session.execute(
            select(Chatbot).where(Chatbot.id == chatbot_id, Chatbot.tenant_id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def list_for_tenant(
        self, tenant_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> list[Chatbot]:
        result = await self.session.execute(
            select(Chatbot)
            .where(Chatbot.tenant_id == tenant_id)
            .order_by(Chatbot.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
