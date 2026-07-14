"""Admin analytics: usage reports and cost breakdowns."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import AuthContext, require_admin
from src.db.session import get_session
from src.repositories.usage_repo import UsageRepository
from src.schemas.admin import CostBreakdown, ProviderUsage, UsageReport

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/usage", response_model=UsageReport)
async def usage_report(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    provider: str | None = Query(None),
    auth: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> UsageReport:
    """Aggregate usage for the tenant, optionally filtered by date/provider."""

    repo = UsageRepository(session)
    rows = await repo.aggregate_by_model(
        auth.tenant_id, start_date=start_date, end_date=end_date, provider=provider
    )
    breakdown = [ProviderUsage(**row) for row in rows]
    return UsageReport(
        total_requests=sum(r.requests for r in breakdown),
        total_tokens=sum(r.total_tokens for r in breakdown),
        total_cost=round(sum(r.cost for r in breakdown), 6),
        breakdown=breakdown,
    )


@router.get("/costs", response_model=list[CostBreakdown])
async def cost_breakdown(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    auth: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> list[CostBreakdown]:
    """Cost totals grouped by provider."""

    repo = UsageRepository(session)
    rows = await repo.aggregate_by_provider(
        auth.tenant_id, start_date=start_date, end_date=end_date
    )
    return [CostBreakdown(**row) for row in rows]
