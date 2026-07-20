"""POST /notify/email -- Notification Module endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.models.schemas import NotifyEmailRequest, NotifyEmailResponse
from backend.services.email_service import EmailService, EmailServiceError
from backend.services.secrets_service import get_credentials
from backend.utils.logger import get_logger
from backend.utils.validator import ValidationError

logger = get_logger(__name__)
router = APIRouter()


@router.post("/notify/email", response_model=NotifyEmailResponse)
def send_email_notification(payload: NotifyEmailRequest) -> NotifyEmailResponse:
    try:
        credentials = get_credentials()
        EmailService(sender_email=credentials.sender_email).send_report(
            recipient=payload.recipient,
            subject=payload.subject,
            html_body=payload.body,
            text_body=payload.text_body or payload.body,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EmailServiceError as exc:
        logger.error("notify_email_failed", extra={"error": str(exc)})
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return NotifyEmailResponse(status="sent")
