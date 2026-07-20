"""Shared validation helpers used by routes and services.

Centralizing these rules keeps the ``/analyze``, ``/ai/analyze``, and
``/notify/email`` endpoints consistent with the validation rules documented
in ``docs/09_API_Design.md``.
"""

from __future__ import annotations

import re

_GITHUB_URL_RE = re.compile(
    r"^(?:https?://github\.com/)?(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

REQUIRED_AI_ANALYSIS_FIELDS = (
    "project_health",
    "next_task",
    "priority",
    "estimated_effort",
    "risks",
)


class ValidationError(ValueError):
    """Raised when caller-supplied input fails validation."""


def parse_github_repository(repository: str) -> tuple[str, str]:
    """Parse an ``owner/repo`` string or GitHub URL into ``(owner, repo)``.

    Accepts ``owner/repo`` as well as ``https://github.com/owner/repo``.
    """

    match = _GITHUB_URL_RE.match(repository.strip())
    if not match:
        raise ValidationError(f"Invalid GitHub repository reference: '{repository}'")
    return match.group("owner"), match.group("repo")


def validate_email(email: str) -> str:
    email = email.strip()
    if not _EMAIL_RE.match(email):
        raise ValidationError(f"Invalid email address: '{email}'")
    return email


def validate_ai_analysis(analysis: dict) -> dict:
    """Ensure the AI (Bedrock) response contains the fields the report needs."""

    missing = [field for field in REQUIRED_AI_ANALYSIS_FIELDS if field not in analysis]
    if missing:
        raise ValidationError(f"AI analysis response missing required fields: {missing}")
    return analysis
