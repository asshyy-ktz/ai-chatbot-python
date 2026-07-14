"""API-key repository — lookup by hash for authentication."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.models.api_key import ApiKey
from src.repositories.base import BaseRepository


class ApiKeyRepository(BaseRepository[ApiKey]):
    model = ApiKey

    async def get_by_hash(self, key_hash: str) -> ApiKey | None:
        result = await self.session.execute(
            select(ApiKey)
            .options(joinedload(ApiKey.tenant))
            .where(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True))
        )
        return result.scalar_one_or_none()
