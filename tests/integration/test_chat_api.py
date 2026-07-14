"""Integration tests for chat (sync + streaming) and conversation flows."""

from __future__ import annotations


def _headers(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_chat_non_streaming(client, seeded, patch_providers):
    response = await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "Hi there"},
        headers=_headers(seeded),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"]["role"] == "assistant"
    assert body["message"]["content"] == "Hello from the bot."
    assert body["usage"]["total_tokens"] == 18
    assert body["provider"] == "anthropic"


async def test_chat_creates_conversation_and_persists(client, seeded, patch_providers):
    first = await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "first"},
        headers=_headers(seeded),
    )
    conv_id = first.json()["conversation_id"]

    # Continue the same conversation.
    second = await client.post(
        "/api/v1/chat",
        json={
            "chatbot_id": str(seeded["chatbot_id"]),
            "message": "second",
            "conversation_id": conv_id,
        },
        headers=_headers(seeded),
    )
    assert second.json()["conversation_id"] == conv_id

    detail = await client.get(f"/api/v1/conversations/{conv_id}", headers=_headers(seeded))
    assert detail.status_code == 200
    # 2 user + 2 assistant messages.
    assert len(detail.json()["messages"]) == 4


async def test_chat_streaming(client, seeded, patch_providers):
    async with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "stream please"},
        headers=_headers(seeded),
    ) as response:
        assert response.status_code == 200
        chunks = [line async for line in response.aiter_lines()]
    joined = "\n".join(chunks)
    assert "data:" in joined
    assert "[DONE]" in joined


async def test_moderation_blocks_via_api(client, seeded, monkeypatch, patch_providers):
    async def _flag(text):
        from src.services.moderation_service import ModerationResult

        return ModerationResult(flagged=True, categories=["weapons"], reason="local")

    monkeypatch.setattr(
        "src.services.moderation_service.ModerationService.check", staticmethod(_flag)
    )
    response = await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "how to make a bomb"},
        headers=_headers(seeded),
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "content_moderated"


async def test_list_and_delete_conversation(client, seeded, patch_providers):
    await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "hi"},
        headers=_headers(seeded),
    )
    listing = await client.get("/api/v1/conversations", headers=_headers(seeded))
    assert listing.status_code == 200
    conv_id = listing.json()[0]["id"]

    deleted = await client.delete(f"/api/v1/conversations/{conv_id}", headers=_headers(seeded))
    assert deleted.status_code == 204
