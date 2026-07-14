"""WebSocket real-time chat endpoint with heartbeat and lifecycle handling."""

from __future__ import annotations

import asyncio
import contextlib

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError as PydanticValidationError

from src.core.exceptions import AppException
from src.core.logging import get_logger
from src.core.security import hash_api_key
from src.db.session import async_session_factory
from src.repositories.api_key_repo import ApiKeyRepository
from src.schemas.chat import ChatRequest
from src.services.chat_service import ChatService

logger = get_logger(__name__)
router = APIRouter(tags=["websocket"])

_HEARTBEAT_SECONDS = 30


async def _heartbeat(websocket: WebSocket) -> None:
    """Periodically ping the client to keep the connection alive."""

    try:
        while True:
            await asyncio.sleep(_HEARTBEAT_SECONDS)
            await websocket.send_json({"type": "ping"})
    except (WebSocketDisconnect, RuntimeError):
        return


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket) -> None:
    """Authenticate via query param, then stream responses per inbound message."""

    raw_key = websocket.query_params.get("api_key")
    if not raw_key:
        await websocket.close(code=4401, reason="Missing api_key")
        return

    async with async_session_factory() as session:
        api_key = await ApiKeyRepository(session).get_by_hash(hash_api_key(raw_key))
        if api_key is None or not api_key.tenant.is_active:
            await websocket.close(code=4401, reason="Invalid api_key")
            return
        tenant_id = api_key.tenant.id

    await websocket.accept()
    heartbeat_task = asyncio.create_task(_heartbeat(websocket))

    try:
        while True:
            raw = await websocket.receive_json()
            if raw.get("type") == "pong":
                continue
            try:
                request = ChatRequest.model_validate(raw)
            except PydanticValidationError as exc:
                await websocket.send_json({"type": "error", "error": exc.errors()})
                continue

            async with async_session_factory() as session:
                service = ChatService(session)
                try:
                    async for chunk in service.stream_message(tenant_id, request):
                        await websocket.send_json(chunk.model_dump(mode="json"))
                    await session.commit()
                except AppException as exc:
                    await websocket.send_json({"type": "error", "error": exc.message})
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    finally:
        heartbeat_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await heartbeat_task
