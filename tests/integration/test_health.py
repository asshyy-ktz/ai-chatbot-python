"""Integration tests for health endpoints."""

from __future__ import annotations


async def test_health_liveness(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
