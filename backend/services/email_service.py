"""Notification Module -- delivers reports via Amazon SES.

Per ``docs/06_System_Design.md`` error handling table: on SES failure, retry
the send and log the error rather than raising immediately.
"""

from __future__ import annotations

import time

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

from backend.config import get_settings
from backend.utils.logger import get_logger
from backend.utils.validator import validate_email

logger = get_logger(__name__)


class EmailServiceError(RuntimeError):
    """Raised when Amazon SES cannot deliver the report after retries."""


class EmailService:
    def __init__(self, sender_email: str | None = None) -> None:
        settings = get_settings()
        self._settings = settings
        self._sender_email = sender_email or settings.ses_sender_email
        self._client = boto3.client("ses", region_name=settings.aws_region)

    def send_report(self, recipient: str, subject: str, html_body: str, text_body: str) -> None:
        recipient = validate_email(recipient)
        settings = self._settings

        send_kwargs = dict(
            Source=self._sender_email,
            Destination={"ToAddresses": [recipient]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Html": {"Data": html_body, "Charset": "UTF-8"},
                    "Text": {"Data": text_body, "Charset": "UTF-8"},
                },
            },
        )
        if settings.ses_configuration_set:
            send_kwargs["ConfigurationSetName"] = settings.ses_configuration_set

        last_error: Exception | None = None
        for attempt in range(1, settings.retry_max_attempts + 1):
            try:
                self._client.send_email(**send_kwargs)
            except (ClientError, NoCredentialsError) as exc:
                last_error = exc
                logger.warning(
                    "ses_send_failed",
                    extra={"recipient": recipient, "attempt": attempt, "error": str(exc)},
                )
                if attempt < settings.retry_max_attempts:
                    time.sleep(settings.retry_backoff_seconds * attempt)
            else:
                logger.info("ses_send_succeeded", extra={"recipient": recipient})
                return

        raise EmailServiceError(
            f"Failed to send email to {recipient} after {settings.retry_max_attempts} attempts"
        ) from last_error
