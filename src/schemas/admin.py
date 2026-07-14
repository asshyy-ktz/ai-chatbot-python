"""Admin analytics / usage schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class UsageQuery(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    provider: str | None = None


class ProviderUsage(BaseModel):
    provider: str
    model: str
    requests: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost: float


class UsageReport(BaseModel):
    total_requests: int
    total_tokens: int
    total_cost: float
    breakdown: list[ProviderUsage]


class CostBreakdown(BaseModel):
    provider: str
    cost: float
    total_tokens: int
