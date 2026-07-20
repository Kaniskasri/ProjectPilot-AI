"""Credential resolution via AWS Secrets Manager (with local env fallback).

Per ``docs/08_Database_Design.md``, the secret payload is a JSON document
shaped like::

    {"github_token": "...", "sender_email": "...", "recipient_email": "..."}

Locally (``USE_SECRETS_MANAGER=false``) the equivalent values are read from
``GITHUB_TOKEN`` / ``SES_SENDER_EMAIL`` / ``SES_RECIPIENT_EMAIL`` so
developers never need a real AWS account to run the backend.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

import boto3
from botocore.exceptions import ClientError

from backend.config import get_settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class Credentials:
    github_token: str
    sender_email: str
    recipient_email: str


def _load_from_secrets_manager(secret_name: str, region: str) -> dict:
    client = boto3.client("secretsmanager", region_name=region)
    try:
        response = client.get_secret_value(SecretId=secret_name)
    except ClientError:
        logger.exception("secrets_manager_fetch_failed", extra={"secret_name": secret_name})
        raise

    raw = response.get("SecretString")
    if raw is None:
        raise ValueError(f"Secret '{secret_name}' has no SecretString payload")
    return json.loads(raw)


@lru_cache
def get_credentials() -> Credentials:
    """Return credentials from Secrets Manager or local environment variables."""

    settings = get_settings()

    if settings.use_secrets_manager:
        payload = _load_from_secrets_manager(
            settings.secrets_manager_secret_name, settings.aws_region
        )
        logger.info("credentials_loaded", extra={"source": "secrets_manager"})
        return Credentials(
            github_token=payload["github_token"],
            sender_email=payload.get("sender_email", settings.ses_sender_email),
            recipient_email=payload.get("recipient_email", settings.ses_recipient_email),
        )

    logger.info("credentials_loaded", extra={"source": "environment"})
    return Credentials(
        github_token=settings.github_token,
        sender_email=settings.ses_sender_email,
        recipient_email=settings.ses_recipient_email,
    )
