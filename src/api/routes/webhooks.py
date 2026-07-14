"""Webhook subscription management."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import AuthContext, get_auth_context
from src.core.exceptions import NotFoundError
from src.db.session import get_session
from src.models.webhook_config import WebhookConfig
from src.schemas.webhook import WebhookCreate, WebhookResponse

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    payload: WebhookCreate,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> WebhookResponse:
    webhook = WebhookConfig(tenant_id=auth.tenant_id, **payload.model_dump())
    session.add(webhook)
    await session.flush()
    await session.refresh(webhook)
    return WebhookResponse.model_validate(webhook)


@router.get("", response_model=list[WebhookResponse])
async def list_webhooks(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[WebhookResponse]:
    result = await session.execute(
        select(WebhookConfig)
        .where(WebhookConfig.tenant_id == auth.tenant_id)
        .limit(limit)
        .offset(offset)
    )
    return [WebhookResponse.model_validate(w) for w in result.scalars().all()]


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    webhook = await session.get(WebhookConfig, webhook_id)
    if webhook is None or webhook.tenant_id != auth.tenant_id:
        raise NotFoundError("Webhook not found.")
    await session.delete(webhook)
