"""Report Generator -- turns AI analysis JSON into Markdown and HTML reports.

Per ``docs/06_System_Design.md`` Module 4 and ``docs/07_Agent_Workflow.md``
Step 6, the report includes: health score, progress, risks, recommendations,
and the next task.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import resources
from string import Template
from typing import Any

from backend.utils.logger import get_logger

logger = get_logger(__name__)

_HEALTH_COLOR_THRESHOLDS = (
    (80, "#2ecc71"),   # healthy - green
    (50, "#f1c40f"),   # needs attention - amber
    (0, "#e74c3c"),    # at risk - red
)


@dataclass(frozen=True)
class Report:
    subject: str
    markdown_body: str
    html_body: str


def _health_color(project_health: Any) -> str:
    try:
        score = int(project_health)
    except (TypeError, ValueError):
        return "#9aa5b1"
    for threshold, color in _HEALTH_COLOR_THRESHOLDS:
        if score >= threshold:
            return color
    return "#9aa5b1"


def _bullet_list_markdown(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- None"


def _bullet_list_html(items: list[str]) -> str:
    if not items:
        return "<em>None</em>"
    return "<ul style=\"margin:0;padding-left:20px;\">" + "".join(
        f"<li>{item}</li>" for item in items
    ) + "</ul>"


def build_markdown_report(repository: str, analysis: dict[str, Any]) -> str:
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return (
        f"# ProjectPilot AI -- Daily Report\n\n"
        f"**Repository:** {repository}\n"
        f"**Generated:** {generated_at}\n\n"
        f"## Project Health: {analysis.get('project_health', 'N/A')}%\n\n"
        f"## Recommended Next Task\n"
        f"**{analysis.get('next_task', 'N/A')}**\n"
        f"Priority: {analysis.get('priority', 'N/A')} | "
        f"Estimated effort: {analysis.get('estimated_effort', 'N/A')}\n\n"
        f"## Completed Features\n{_bullet_list_markdown(analysis.get('completed_features', []))}\n\n"
        f"## Missing Features\n{_bullet_list_markdown(analysis.get('missing_features', []))}\n\n"
        f"## Risks\n{_bullet_list_markdown(analysis.get('risks', []))}\n"
    )


def build_html_report(repository: str, analysis: dict[str, Any]) -> str:
    template_text = (
        resources.files("backend.templates")
        .joinpath("email_template.html")
        .read_text(encoding="utf-8")
    )
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return Template(template_text).safe_substitute(
        subject=f"ProjectPilot AI - Daily Report ({repository})",
        repository=repository,
        project_health=analysis.get("project_health", "N/A"),
        health_color=_health_color(analysis.get("project_health")),
        next_task=analysis.get("next_task", "N/A"),
        priority=analysis.get("priority", "N/A"),
        estimated_effort=analysis.get("estimated_effort", "N/A"),
        completed_features_html=_bullet_list_html(analysis.get("completed_features", [])),
        missing_features_html=_bullet_list_html(analysis.get("missing_features", [])),
        risks_html=_bullet_list_html(analysis.get("risks", [])),
        generated_at=generated_at,
    )


def generate_report(repository: str, analysis: dict[str, Any]) -> Report:
    subject = f"ProjectPilot AI - Daily Report ({repository})"
    markdown_body = build_markdown_report(repository, analysis)
    html_body = build_html_report(repository, analysis)

    logger.info("report_generated", extra={"repository": repository})
    return Report(subject=subject, markdown_body=markdown_body, html_body=html_body)
