"""Integration tests for API-key authentication."""

from __future__ import annotations


async def test_missing_api_key_rejected(client):
    response = await client.get("/api/v1/chatbots")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_error"


async def test_invalid_api_key_rejected(client, seeded):
    response = await client.get("/api/v1/chatbots", headers={"X-API-Key": "sk_chatbot_wrong"})
    assert response.status_code == 401


async def test_valid_api_key_accepted(client, seeded):
    response = await client.get("/api/v1/chatbots", headers={"X-API-Key": seeded["raw_key"]})
    assert response.status_code == 200
