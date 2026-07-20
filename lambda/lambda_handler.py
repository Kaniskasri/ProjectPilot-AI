"""AWS Lambda entry point for ProjectPilot AI.

Implements the agent lifecycle from ``docs/07_Agent_Workflow.md``:
EventBridge triggers this handler on a daily schedule, which then loads
secrets, collects the GitHub repository context, runs the Bedrock
analysis, generates a report, and emails it via SES -- logging each step
to CloudWatch along the way.

The handler also accepts an explicit ``repository`` / ``branch`` /
``recipient`` payload (e.g. for manual/test invocations); when omitted it
falls back to the ``GITHUB_REPOSITORY`` / ``GITHUB_BRANCH`` /
``SES_RECIPIENT_EMAIL`` environment variables.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Lambda's deployment package places this file at the package root, so add
# the repository root to sys.path to import the sibling ``backend`` package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings  # noqa: E402
from backend.services.bedrock_service import BedrockService  # noqa: E402
from backend.services.email_service import EmailService, EmailServiceError  # noqa: E402
from backend.services.github_service import GitHubService, GitHubServiceError  # noqa: E402
from backend.services.history_service import HistoryService  # noqa: E402
from backend.services.report_service import generate_report  # noqa: E402
from backend.services.s3_service import S3ArchiveService  # noqa: E402
from backend.services.secrets_service import get_credentials  # noqa: E402
from backend.utils.logger import configure_logging, get_logger  # noqa: E402

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


def run_daily_workflow(repository: str, branch: str | None, recipient: str) -> dict[str, Any]:
    credentials = get_credentials()

    logger.info("workflow_started", extra={"repository": repository})

    try:
        context = GitHubService(token=credentials.github_token).build_repository_context(
            repository, branch
        )
    except GitHubServiceError:
        logger.exception("workflow_aborted_github_failure", extra={"repository": repository})
        return {"status": "failed", "stage": "github", "repository": repository}

    analysis = BedrockService().analyze(context.to_prompt_text())
    report = generate_report(context.repository, analysis)
    HistoryService().record_report(context.repository, analysis)
    S3ArchiveService().archive_report(
        context.repository, analysis, report.markdown_body, report.html_body
    )

    try:
        EmailService(sender_email=credentials.sender_email).send_report(
            recipient=recipient,
            subject=report.subject,
            html_body=report.html_body,
            text_body=report.markdown_body,
        )
    except EmailServiceError:
        logger.exception("workflow_email_failed", extra={"repository": repository})
        return {
            "status": "partial",
            "stage": "email",
            "repository": repository,
            "project_health": analysis.get("project_health"),
        }

    logger.info("workflow_completed", extra={"repository": repository})
    return {
        "status": "sent",
        "repository": repository,
        "project_health": analysis.get("project_health"),
        "next_task": analysis.get("next_task"),
    }


def handler(event: dict[str, Any] | None, context: Any = None) -> dict[str, Any]:
    """Lambda entry point. ``event`` may carry an override payload, e.g.::

        {"repository": "owner/repo", "branch": "main", "recipient": "dev@example.com"}
    """

    event = event or {}
    repository = event.get("repository") or settings.github_repository
    branch = event.get("branch") or settings.github_branch
    recipient = event.get("recipient") or settings.ses_recipient_email

    if not repository:
        logger.error("workflow_aborted_no_repository")
        return {"status": "failed", "stage": "config", "error": "No repository configured"}
    if not recipient:
        logger.error("workflow_aborted_no_recipient")
        return {"status": "failed", "stage": "config", "error": "No recipient email configured"}

    return run_daily_workflow(repository, branch, recipient)
