"""Conversation listing / retrieval / deletion."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import AuthContext, get_auth_context
from src.core.exceptions import NotFoundError
from src.db.session import get_session
from src.repositories.conversation_repo import ConversationRepository
from src.schemas.message import ConversationDetail, ConversationSummary, MessageResponse

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
async def list_conversations(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[ConversationSummary]:
    repo = ConversationRepository(session)
    conversations = await repo.list_for_tenant(auth.tenant_id, limit=limit, offset=offset)
    return [ConversationSummary.model_validate(c) for c in conversations]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> ConversationDetail:
    repo = ConversationRepository(session)
    conversation = await repo.get_for_tenant(conversation_id, auth.tenant_id, with_messages=True)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    detail = ConversationDetail.model_validate(conversation)
    detail.messages = [MessageResponse.model_validate(m) for m in conversation.messages]
    return detail


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    repo = ConversationRepository(session)
    conversation = await repo.get_for_tenant(conversation_id, auth.tenant_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    await repo.delete(conversation)
