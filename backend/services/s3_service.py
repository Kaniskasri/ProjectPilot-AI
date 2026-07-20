"""S3 report archive -- optional long-term storage for generated reports.

Per ``docs/05_AWS_Services.md`` Section 8, S3 storage is optional for the
MVP: enabled via ``USE_S3_ARCHIVE=true`` (``backend/config.py``). When
enabled, each run's Markdown report, HTML report, and raw AI analysis JSON
are written to ``S3_REPORTS_BUCKET`` so historical snapshots survive
independently of the DynamoDB/local report-history index. Archiving is
best-effort: failures are logged, not raised, so a bucket/permissions
problem never breaks report generation or email delivery.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

from backend.config import get_settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class ArchivedReport:
    bucket: str
    markdown_key: str
    html_key: str
    analysis_key: str


class S3ArchiveService:
    def __init__(self) -> None:
        settings = get_settings()
        self._enabled = settings.use_s3_archive
        self._bucket = settings.s3_reports_bucket
        self._client = (
            boto3.client("s3", region_name=settings.aws_region) if self._enabled else None
        )

    @property
    def enabled(self) -> bool:
        return self._enabled

    def archive_report(
        self,
        repository: str,
        analysis: dict[str, Any],
        markdown_body: str,
        html_body: str,
    ) -> ArchivedReport | None:
        if not self._enabled:
            return None

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
        prefix = f"{repository}/{timestamp}"
        markdown_key = f"{prefix}/report.md"
        html_key = f"{prefix}/report.html"
        analysis_key = f"{prefix}/analysis.json"

        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=markdown_key,
                Body=markdown_body.encode("utf-8"),
                ContentType="text/markdown",
            )
            self._client.put_object(
                Bucket=self._bucket,
                Key=html_key,
                Body=html_body.encode("utf-8"),
                ContentType="text/html",
            )
            self._client.put_object(
                Bucket=self._bucket,
                Key=analysis_key,
                Body=json.dumps(analysis, indent=2).encode("utf-8"),
                ContentType="application/json",
            )
        except ClientError:
            logger.exception(
                "s3_archive_failed", extra={"repository": repository, "bucket": self._bucket}
            )
            return None

        logger.info(
            "s3_archive_succeeded",
            extra={"repository": repository, "bucket": self._bucket, "prefix": prefix},
        )
        return ArchivedReport(
            bucket=self._bucket,
            markdown_key=markdown_key,
            html_key=html_key,
            analysis_key=analysis_key,
        )
