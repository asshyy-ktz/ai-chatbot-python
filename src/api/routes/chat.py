"""Chat endpoints: synchronous, SSE streaming, and multipart with attachments."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from src.api.dependencies import AuthContext, get_auth_context
from src.core.config import settings
from src.core.exceptions import ValidationError
from src.db.session import get_session
from src.schemas.chat import ChatRequest, ChatResponse
from src.services.chat_service import ChatService
from src.services.llm.base import ChatMessage
from src.utils.file_parser import parse_attachment

router = APIRouter(prefix="/chat", tags=["chat"])


async def _read_attachments(files: list[UploadFile]) -> list[ChatMessage]:
    """Parse uploaded files into context messages (text and/or images)."""

    attachments: list[ChatMessage] = []
    for upload in files:
        data = await upload.read()
        if len(data) > settings.max_upload_bytes:
            raise ValidationError(
                f"Attachment {upload.filename} exceeds the size limit.",
                details={"max_bytes": settings.max_upload_bytes},
            )
        parsed = parse_attachment(data, upload.filename or "attachment", upload.content_type or "")
        images = (
            [{"media_type": parsed.content_type, "data": parsed.image_base64}]
            if parsed.image_base64
            else []
        )
        attachments.append(
            ChatMessage(
                role="user",
                content=parsed.extracted_text or "",
                images=images,
            )
        )
    return attachments


def _sse(data: str) -> bytes:
    return f"data: {data}\n\n".encode()


async def _stream_response(
    service: ChatService,
    tenant_id: uuid.UUID,
    request: ChatRequest,
    attachments: list[ChatMessage] | None = None,
) -> AsyncIterator[bytes]:
    async for chunk in service.stream_message(tenant_id, request, attachments):
        yield _sse(chunk.model_dump_json())
    yield b"data: [DONE]\n\n"


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
):
    """Send a message. If ``stream`` is true, responds with an SSE stream."""

    service = ChatService(session)
    if request.stream:
        return StreamingResponse(
            _stream_response(service, auth.tenant_id, request),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await service.send_message(auth.tenant_id, request)


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Dedicated SSE streaming endpoint."""

    request.stream = True
    service = ChatService(session)
    return StreamingResponse(
        _stream_response(service, auth.tenant_id, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/attachments", response_model=ChatResponse)
async def chat_with_attachments(
    chatbot_id: uuid.UUID = Form(...),
    message: str = Form(...),
    conversation_id: uuid.UUID | None = Form(None),
    files: list[UploadFile] = File(default_factory=list),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> ChatResponse:
    """Send a message with PDF/image attachments as additional context."""

    attachments = await _read_attachments(files)
    request = ChatRequest(
        chatbot_id=chatbot_id,
        message=message,
        conversation_id=conversation_id,
        stream=False,
    )
    service = ChatService(session)
    return await service.send_message(auth.tenant_id, request, attachments)
