"""End-to-end flow: create chatbot -> chat -> inspect conversation -> usage."""

from __future__ import annotations


def _headers(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_end_to_end_conversation(client, seeded, patch_providers):
    # 1. Create a fresh chatbot.
    created = await client.post(
        "/api/v1/chatbots",
        json={"name": "E2E Bot", "model": "claude-sonnet-4-20250514"},
        headers=_headers(seeded),
    )
    chatbot_id = created.json()["id"]

    # 2. Send a message.
    chat = await client.post(
        "/api/v1/chat",
        json={"chatbot_id": chatbot_id, "message": "Hello end to end"},
        headers=_headers(seeded),
    )
    assert chat.status_code == 200
    conv_id = chat.json()["conversation_id"]

    # 3. Read the conversation back.
    detail = await client.get(f"/api/v1/conversations/{conv_id}", headers=_headers(seeded))
    assert len(detail.json()["messages"]) == 2

    # 4. Verify usage was recorded.
    usage = await client.get("/api/v1/admin/usage", headers=_headers(seeded))
    assert usage.json()["total_requests"] == 1
