"""POST /report -- Report Generator endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.models.schemas import ReportRequest, ReportResponse
from backend.services.history_service import HistoryService
from backend.services.report_service import generate_report
from backend.services.s3_service import S3ArchiveService
from backend.utils.logger import get_logger
from backend.utils.validator import ValidationError, validate_ai_analysis

logger = get_logger(__name__)
router = APIRouter()


@router.post("/report", response_model=ReportResponse)
def create_report(payload: ReportRequest) -> ReportResponse:
    try:
        analysis = validate_ai_analysis(payload.analysis)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report = generate_report(payload.repository, analysis)
    HistoryService().record_report(payload.repository, analysis)
    S3ArchiveService().archive_report(
        payload.repository, analysis, report.markdown_body, report.html_body
    )

    return ReportResponse(
        subject=report.subject,
        markdown_body=report.markdown_body,
        html_body=report.html_body,
    )
