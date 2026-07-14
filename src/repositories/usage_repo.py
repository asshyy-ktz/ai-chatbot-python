"""Usage-log repository with aggregation for admin reporting."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

from sqlalchemy import func, select

from src.models.usage_log import UsageLog
from src.repositories.base import BaseRepository


class UsageRepository(BaseRepository[UsageLog]):
    model = UsageLog

    def _apply_filters(
        self,
        stmt,
        tenant_id: uuid.UUID,
        start_date: date | None,
        end_date: date | None,
        provider: str | None,
    ):
        stmt = stmt.where(UsageLog.tenant_id == tenant_id)
        if start_date is not None:
            stmt = stmt.where(UsageLog.created_at >= datetime.combine(start_date, time.min))
        if end_date is not None:
            stmt = stmt.where(UsageLog.created_at <= datetime.combine(end_date, time.max))
        if provider is not None:
            stmt = stmt.where(UsageLog.provider == provider)
        return stmt

    async def aggregate_by_model(
        self,
        tenant_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
        provider: str | None = None,
    ) -> list[dict]:
        stmt = select(
            UsageLog.provider,
            UsageLog.model,
            func.count(UsageLog.id).label("requests"),
            func.coalesce(func.sum(UsageLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(UsageLog.completion_tokens), 0).label("completion_tokens"),
            func.coalesce(func.sum(UsageLog.total_tokens), 0).label("total_tokens"),
            func.coalesce(func.sum(UsageLog.cost), 0.0).label("cost"),
        ).group_by(UsageLog.provider, UsageLog.model)
        stmt = self._apply_filters(stmt, tenant_id, start_date, end_date, provider)
        result = await self.session.execute(stmt)
        return [dict(row._mapping) for row in result.all()]

    async def aggregate_by_provider(
        self,
        tenant_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict]:
        stmt = select(
            UsageLog.provider,
            func.coalesce(func.sum(UsageLog.cost), 0.0).label("cost"),
            func.coalesce(func.sum(UsageLog.total_tokens), 0).label("total_tokens"),
        ).group_by(UsageLog.provider)
        stmt = self._apply_filters(stmt, tenant_id, start_date, end_date, None)
        result = await self.session.execute(stmt)
        return [dict(row._mapping) for row in result.all()]
