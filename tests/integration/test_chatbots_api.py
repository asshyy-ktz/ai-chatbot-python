"""Integration tests for chatbot CRUD."""

from __future__ import annotations


def _headers(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_create_and_get_chatbot(client, seeded):
    payload = {
        "name": "Sales Bot",
        "system_prompt": "You sell things.",
        "provider": "openai",
        "model": "gpt-4o",
        "temperature": 0.3,
        "max_tokens": 512,
    }
    created = await client.post("/api/v1/chatbots", json=payload, headers=_headers(seeded))
    assert created.status_code == 201
    bot_id = created.json()["id"]

    fetched = await client.get(f"/api/v1/chatbots/{bot_id}", headers=_headers(seeded))
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Sales Bot"


async def test_update_chatbot(client, seeded):
    updated = await client.put(
        f"/api/v1/chatbots/{seeded['chatbot_id']}",
        json={"temperature": 0.9},
        headers=_headers(seeded),
    )
    assert updated.status_code == 200
    assert updated.json()["temperature"] == 0.9


async def test_list_chatbots(client, seeded):
    response = await client.get("/api/v1/chatbots", headers=_headers(seeded))
    assert response.status_code == 200
    assert len(response.json()) >= 1


async def test_delete_chatbot(client, seeded):
    created = await client.post(
        "/api/v1/chatbots",
        json={"name": "Temp", "model": "gpt-4o"},
        headers=_headers(seeded),
    )
    bot_id = created.json()["id"]
    deleted = await client.delete(f"/api/v1/chatbots/{bot_id}", headers=_headers(seeded))
    assert deleted.status_code == 204

    missing = await client.get(f"/api/v1/chatbots/{bot_id}", headers=_headers(seeded))
    assert missing.status_code == 404


async def test_invalid_provider_rejected(client, seeded):
    response = await client.post(
        "/api/v1/chatbots",
        json={"name": "Bad", "model": "x", "provider": "invalid"},
        headers=_headers(seeded),
    )
    assert response.status_code == 422
