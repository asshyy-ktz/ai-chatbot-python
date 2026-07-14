"""Integration tests for admin usage/cost reporting."""

from __future__ import annotations


def _headers(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_usage_report_after_chat(client, seeded, patch_providers):
    await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "hello"},
        headers=_headers(seeded),
    )
    report = await client.get("/api/v1/admin/usage", headers=_headers(seeded))
    assert report.status_code == 200
    body = report.json()
    assert body["total_requests"] == 1
    assert body["total_tokens"] == 18
    assert len(body["breakdown"]) == 1


async def test_cost_breakdown(client, seeded, patch_providers):
    await client.post(
        "/api/v1/chat",
        json={"chatbot_id": str(seeded["chatbot_id"]), "message": "hello"},
        headers=_headers(seeded),
    )
    costs = await client.get("/api/v1/admin/costs", headers=_headers(seeded))
    assert costs.status_code == 200
    assert costs.json()[0]["provider"] == "anthropic"


async def test_usage_empty_when_no_activity(client, seeded):
    report = await client.get("/api/v1/admin/usage", headers=_headers(seeded))
    assert report.status_code == 200
    assert report.json()["total_requests"] == 0
