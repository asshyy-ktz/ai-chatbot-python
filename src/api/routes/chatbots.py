"""Chatbot configuration CRUD."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import AuthContext, get_auth_context
from src.core.exceptions import NotFoundError
from src.db.session import get_session
from src.models.chatbot import Chatbot
from src.repositories.chatbot_repo import ChatbotRepository
from src.schemas.chatbot import ChatbotCreate, ChatbotResponse, ChatbotUpdate

router = APIRouter(prefix="/chatbots", tags=["chatbots"])


@router.post("", response_model=ChatbotResponse, status_code=status.HTTP_201_CREATED)
async def create_chatbot(
    payload: ChatbotCreate,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> ChatbotResponse:
    repo = ChatbotRepository(session)
    chatbot = await repo.add(Chatbot(tenant_id=auth.tenant_id, **payload.model_dump()))
    return ChatbotResponse.model_validate(chatbot)


@router.get("", response_model=list[ChatbotResponse])
async def list_chatbots(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[ChatbotResponse]:
    repo = ChatbotRepository(session)
    chatbots = await repo.list_for_tenant(auth.tenant_id, limit=limit, offset=offset)
    return [ChatbotResponse.model_validate(c) for c in chatbots]


@router.get("/{chatbot_id}", response_model=ChatbotResponse)
async def get_chatbot(
    chatbot_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> ChatbotResponse:
    repo = ChatbotRepository(session)
    chatbot = await repo.get_for_tenant(chatbot_id, auth.tenant_id)
    if chatbot is None:
        raise NotFoundError("Chatbot not found.")
    return ChatbotResponse.model_validate(chatbot)


@router.put("/{chatbot_id}", response_model=ChatbotResponse)
async def update_chatbot(
    chatbot_id: uuid.UUID,
    payload: ChatbotUpdate,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> ChatbotResponse:
    repo = ChatbotRepository(session)
    chatbot = await repo.get_for_tenant(chatbot_id, auth.tenant_id)
    if chatbot is None:
        raise NotFoundError("Chatbot not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(chatbot, field, value)
    await session.flush()
    await session.refresh(chatbot)
    return ChatbotResponse.model_validate(chatbot)


@router.delete("/{chatbot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chatbot(
    chatbot_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    repo = ChatbotRepository(session)
    chatbot = await repo.get_for_tenant(chatbot_id, auth.tenant_id)
    if chatbot is None:
        raise NotFoundError("Chatbot not found.")
    await repo.delete(chatbot)
