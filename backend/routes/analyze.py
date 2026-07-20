"""POST /analyze -- Repository Collector endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.models.schemas import (
    AIAnalyzeRequest,
    AIAnalyzeResponse,
    AnalyzeRequest,
    AnalyzeResponse,
)
from backend.services.bedrock_service import BedrockService
from backend.services.github_service import GitHubService, GitHubServiceError
from backend.services.secrets_service import get_credentials
from backend.utils.logger import get_logger
from backend.utils.validator import ValidationError

logger = get_logger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_repository(payload: AnalyzeRequest) -> AnalyzeResponse:
    try:
        credentials = get_credentials()
        context = GitHubService(token=credentials.github_token).build_repository_context(
            payload.repository, payload.branch
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GitHubServiceError as exc:
        logger.error("analyze_failed", extra={"error": str(exc)})
        status_code = 404 if "not found" in str(exc).lower() else 502
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    return AnalyzeResponse(
        repository=context.repository,
        language=context.language,
        recent_commits=len(context.recent_commits),
        files_analyzed=context.files_analyzed,
        repository_context=context.to_prompt_text(),
    )


@router.post("/ai/analyze", response_model=AIAnalyzeResponse)
def ai_analyze(payload: AIAnalyzeRequest) -> AIAnalyzeResponse:
    analysis = BedrockService().analyze(payload.repository_context)
    return AIAnalyzeResponse(**analysis)
