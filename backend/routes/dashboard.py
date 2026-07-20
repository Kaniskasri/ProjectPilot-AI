"""GET /dashboard/metrics and GET /reports -- dashboard/history endpoints.

Listed as future APIs in ``docs/09_API_Design.md`` (``/dashboard/metrics``);
pulled forward to back the ProjectPilot AI dashboard frontend.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.models.schemas import (
    DashboardMetricsResponse,
    ReportHistoryEntry,
    ReportHistoryResponse,
)
from backend.services.history_service import HistoryService

router = APIRouter()


def _to_entry(item) -> ReportHistoryEntry:
    return ReportHistoryEntry(
        report_id=item.report_id,
        repository=item.repository,
        date=item.date,
        project_health=item.project_health,
        next_task=item.next_task,
        priority=item.priority,
        summary=item.summary,
    )


@router.get("/reports", response_model=ReportHistoryResponse)
def list_reports(
    repository: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> ReportHistoryResponse:
    items = HistoryService().list_recent(repository, limit)
    return ReportHistoryResponse(
        repository=repository,
        count=len(items),
        reports=[_to_entry(item) for item in items],
    )


@router.get("/dashboard/metrics", response_model=DashboardMetricsResponse)
def dashboard_metrics(
    repository: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
) -> DashboardMetricsResponse:
    items = HistoryService().list_recent(repository, limit)
    latest = items[0] if items else None

    # Oldest-first for a left-to-right trend line on the dashboard.
    trend = list(reversed(items))

    return DashboardMetricsResponse(
        repository=repository,
        latest_health=latest.project_health if latest else None,
        latest_next_task=latest.next_task if latest else None,
        latest_priority=latest.priority if latest else None,
        latest_date=latest.date if latest else None,
        report_count=len(items),
        health_trend=[_to_entry(item) for item in trend],
    )
