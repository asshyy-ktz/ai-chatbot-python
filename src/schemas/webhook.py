"""Webhook config schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from src.models.webhook_config import WebhookEvent
from src.schemas.common import ORMModel


class WebhookCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2048, pattern=r"^https?://.+")
    event: WebhookEvent
    secret: str = Field(min_length=8, max_length=255)


class WebhookResponse(ORMModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    url: str
    event: WebhookEvent
    is_active: bool
    created_at: datetime
