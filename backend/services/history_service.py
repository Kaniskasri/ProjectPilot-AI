"""Report history storage -- backs the dashboard's trend view.

Per ``docs/08_Database_Design.md`` Table ``ReportHistory``, each item
records a report's id (the run date), repository, health score, and a
short summary. In AWS this lives in DynamoDB (``USE_DYNAMODB=true``); for
local development it falls back to a small JSON file so the dashboard
works without any AWS account.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3

from backend.config import get_settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_file_lock = threading.Lock()


@dataclass(frozen=True)
class ReportHistoryItem:
    report_id: str
    repository: str
    date: str
    project_health: int
    next_task: str
    priority: str
    summary: str


def _summarize(analysis: dict[str, Any]) -> str:
    risks = analysis.get("risks") or []
    if risks:
        return f"{len(risks)} risk(s) flagged; next: {analysis.get('next_task', 'N/A')}"
    return f"Next: {analysis.get('next_task', 'N/A')}"


def build_history_item(repository: str, analysis: dict[str, Any]) -> ReportHistoryItem:
    now = datetime.now(timezone.utc)
    return ReportHistoryItem(
        report_id=f"{repository}#{now.strftime('%Y-%m-%dT%H:%M:%S')}Z",
        repository=repository,
        date=now.isoformat(),
        project_health=int(analysis.get("project_health") or 0),
        next_task=str(analysis.get("next_task", "N/A")),
        priority=str(analysis.get("priority", "N/A")),
        summary=_summarize(analysis),
    )


class _LocalFileHistoryStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._path.write_text("[]", encoding="utf-8")

    def save(self, item: ReportHistoryItem) -> None:
        with _file_lock:
            items = self._read_all()
            items.append(asdict(item))
            self._path.write_text(json.dumps(items, indent=2), encoding="utf-8")

    def list_recent(self, repository: str | None, limit: int) -> list[ReportHistoryItem]:
        with _file_lock:
            items = self._read_all()
        if repository:
            items = [i for i in items if i.get("repository") == repository]
        items.sort(key=lambda i: i.get("date", ""), reverse=True)
        return [ReportHistoryItem(**item) for item in items[:limit]]

    def _read_all(self) -> list[dict[str, Any]]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, FileNotFoundError):
            return []


class _DynamoDBHistoryStore:
    def __init__(self, table_name: str, region: str) -> None:
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)

    def save(self, item: ReportHistoryItem) -> None:
        self._table.put_item(Item=asdict(item))

    def list_recent(self, repository: str | None, limit: int) -> list[ReportHistoryItem]:
        scan_kwargs: dict[str, Any] = {"Limit": max(limit * 3, limit)}
        if repository:
            scan_kwargs["FilterExpression"] = "repository = :repo"
            scan_kwargs["ExpressionAttributeValues"] = {":repo": repository}

        response = self._table.scan(**scan_kwargs)
        items = response.get("Items", [])
        items.sort(key=lambda i: i.get("date", ""), reverse=True)
        return [ReportHistoryItem(**item) for item in items[:limit]]


class HistoryService:
    def __init__(self) -> None:
        settings = get_settings()
        if settings.use_dynamodb:
            self._store = _DynamoDBHistoryStore(
                settings.dynamodb_table_report_history, settings.aws_region
            )
        else:
            self._store = _LocalFileHistoryStore(Path(settings.reports_history_file))

    def record_report(self, repository: str, analysis: dict[str, Any]) -> ReportHistoryItem:
        item = build_history_item(repository, analysis)
        try:
            self._store.save(item)
        except Exception:
            logger.exception("history_save_failed", extra={"repository": repository})
        else:
            logger.info("history_saved", extra={"report_id": item.report_id})
        return item

    def list_recent(
        self, repository: str | None = None, limit: int = 30
    ) -> list[ReportHistoryItem]:
        try:
            return self._store.list_recent(repository, limit)
        except Exception:
            logger.exception("history_list_failed", extra={"repository": repository})
            return []
