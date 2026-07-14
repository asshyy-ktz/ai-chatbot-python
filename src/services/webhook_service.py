"""Deliver signed webhook callbacks for message/conversation events."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.logging import get_logger
from src.models.webhook_config import WebhookConfig, WebhookEvent

logger = get_logger(__name__)


class WebhookService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _targets(self, tenant_id: uuid.UUID, event: WebhookEvent) -> list[WebhookConfig]:
        result = await self.session.execute(
            select(WebhookConfig).where(
                WebhookConfig.tenant_id == tenant_id,
                WebhookConfig.event == event,
                WebhookConfig.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    @staticmethod
    def _sign(secret: str, body: bytes) -> str:
        return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    async def dispatch(
        self, tenant_id: uuid.UUID, event: WebhookEvent, payload: dict[str, Any]
    ) -> None:
        """Best-effort delivery to all subscribers; failures are logged, not raised."""

        targets = await self._targets(tenant_id, event)
        if not targets:
            return

        body = json.dumps({"event": event.value, "data": payload}, default=str).encode()
        async with httpx.AsyncClient(timeout=10.0) as client:
            for target in targets:
                signature = self._sign(target.secret, body)
                try:
                    await client.post(
                        target.url,
                        content=body,
                        headers={
                            "Content-Type": "application/json",
                            "X-Webhook-Event": event.value,
                            "X-Webhook-Signature": f"sha256={signature}",
                        },
                    )
                except httpx.HTTPError:
                    logger.warning(
                        "Webhook delivery failed",
                        extra={"url": target.url, "event": event.value},
                        exc_info=True,
                    )
