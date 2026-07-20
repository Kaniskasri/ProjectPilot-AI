"""Pydantic request/response models for the FastAPI routes.

Shapes mirror the request/response bodies documented in
``docs/09_API_Design.md``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    repository: str = Field(..., description="'owner/repo' or a GitHub URL")
    branch: str | None = Field(default=None, description="Defaults to the repo's default branch")


class AnalyzeResponse(BaseModel):
    repository: str
    language: str
    recent_commits: int
    files_analyzed: int
    repository_context: str


class AIAnalyzeRequest(BaseModel):
    repository_context: str


class AIAnalyzeResponse(BaseModel):
    project_health: int
    completed_features: list[str] = Field(default_factory=list)
    missing_features: list[str] = Field(default_factory=list)
    next_task: str
    priority: str
    estimated_effort: str
    risks: list[str] = Field(default_factory=list)


class ReportRequest(BaseModel):
    repository: str = Field(default="repository")
    analysis: dict[str, Any]


class ReportResponse(BaseModel):
    subject: str
    markdown_body: str
    html_body: str


class NotifyEmailRequest(BaseModel):
    recipient: str
    subject: str
    body: str
    text_body: str | None = None


class NotifyEmailResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    error: str


class ReportHistoryEntry(BaseModel):
    report_id: str
    repository: str
    date: str
    project_health: int
    next_task: str
    priority: str
    summary: str


class ReportHistoryResponse(BaseModel):
    repository: str | None
    count: int
    reports: list[ReportHistoryEntry]


class DashboardMetricsResponse(BaseModel):
    repository: str | None
    latest_health: int | None
    latest_next_task: str | None
    latest_priority: str | None
    latest_date: str | None
    report_count: int
    health_trend: list[ReportHistoryEntry]
