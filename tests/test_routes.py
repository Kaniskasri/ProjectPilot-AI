from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.github_service import GitHubServiceError

client = TestClient(app)

ANALYSIS = {
    "project_health": 84,
    "completed_features": ["Authentication"],
    "missing_features": ["Calendar"],
    "next_task": "Implement Calendar Module",
    "priority": "High",
    "estimated_effort": "3 hours",
    "risks": ["No unit tests"],
}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "ProjectPilot API"}


def test_analyze_success(monkeypatch):
    fake_context = MagicMock()
    fake_context.repository = "Hello-World"
    fake_context.language = "Python"
    fake_context.recent_commits = ["a", "b"]
    fake_context.files_analyzed = 5
    fake_context.to_prompt_text.return_value = "context text"

    monkeypatch.setattr(
        "backend.routes.analyze.GitHubService.build_repository_context",
        lambda self, repository, branch: fake_context,
    )
    monkeypatch.setattr(
        "backend.routes.analyze.get_credentials",
        lambda: MagicMock(github_token="tok"),
    )

    response = client.post("/analyze", json={"repository": "octocat/Hello-World"})

    assert response.status_code == 200
    body = response.json()
    assert body["repository"] == "Hello-World"
    assert body["files_analyzed"] == 5


def test_analyze_invalid_repository():
    response = client.post("/analyze", json={"repository": "not-a-valid-repo!!"})
    assert response.status_code == 400


def test_analyze_repository_not_found(monkeypatch):
    def raise_not_found(self, repository, branch):
        raise GitHubServiceError("GitHub resource not found: /repos/x/y")

    monkeypatch.setattr(
        "backend.routes.analyze.GitHubService.build_repository_context", raise_not_found
    )
    monkeypatch.setattr(
        "backend.routes.analyze.get_credentials", lambda: MagicMock(github_token="tok")
    )

    response = client.post("/analyze", json={"repository": "octocat/missing"})
    assert response.status_code == 404


def test_ai_analyze(monkeypatch):
    monkeypatch.setattr(
        "backend.routes.analyze.BedrockService.analyze", lambda self, context: ANALYSIS
    )

    response = client.post("/ai/analyze", json={"repository_context": "some context"})

    assert response.status_code == 200
    assert response.json()["next_task"] == "Implement Calendar Module"


def test_report():
    response = client.post(
        "/report", json={"repository": "octocat/Hello-World", "analysis": ANALYSIS}
    )

    assert response.status_code == 200
    body = response.json()
    assert "Calendar" in body["markdown_body"]
    assert "octocat/Hello-World" in body["subject"]


def test_report_invalid_analysis():
    response = client.post(
        "/report", json={"repository": "octocat/Hello-World", "analysis": {"project_health": 10}}
    )
    assert response.status_code == 400


def test_notify_email_success(monkeypatch):
    monkeypatch.setattr(
        "backend.routes.notify.EmailService.send_report",
        lambda self, recipient, subject, html_body, text_body: None,
    )
    monkeypatch.setattr(
        "backend.routes.notify.get_credentials",
        lambda: MagicMock(sender_email="sender@example.com"),
    )

    response = client.post(
        "/notify/email",
        json={"recipient": "dev@example.com", "subject": "Report", "body": "<p>hi</p>"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "sent"}


def test_notify_email_invalid_address():
    response = client.post(
        "/notify/email",
        json={"recipient": "not-an-email", "subject": "Report", "body": "<p>hi</p>"},
    )
    assert response.status_code == 400


def _fake_history_item(repository="octocat/Hello-World", health=84, date="2026-07-19T00:00:00+00:00"):
    from backend.services.history_service import ReportHistoryItem

    return ReportHistoryItem(
        report_id=f"{repository}#{date}",
        repository=repository,
        date=date,
        project_health=health,
        next_task="Implement Calendar Module",
        priority="High",
        summary="1 risk(s) flagged; next: Implement Calendar Module",
    )


def test_reports_endpoint(monkeypatch):
    items = [_fake_history_item(health=70), _fake_history_item(health=84)]
    monkeypatch.setattr(
        "backend.routes.dashboard.HistoryService.list_recent",
        lambda self, repository, limit: items,
    )

    response = client.get("/reports", params={"repository": "octocat/Hello-World"})

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert body["reports"][0]["project_health"] == 70


def test_dashboard_metrics(monkeypatch):
    items = [_fake_history_item(health=90), _fake_history_item(health=70)]
    monkeypatch.setattr(
        "backend.routes.dashboard.HistoryService.list_recent",
        lambda self, repository, limit: items,
    )

    response = client.get("/dashboard/metrics")

    assert response.status_code == 200
    body = response.json()
    assert body["latest_health"] == 90
    assert body["report_count"] == 2
    # Trend is oldest-first for left-to-right charting.
    assert body["health_trend"][0]["project_health"] == 70


def test_dashboard_metrics_empty(monkeypatch):
    monkeypatch.setattr(
        "backend.routes.dashboard.HistoryService.list_recent",
        lambda self, repository, limit: [],
    )

    response = client.get("/dashboard/metrics")

    assert response.status_code == 200
    body = response.json()
    assert body["latest_health"] is None
    assert body["report_count"] == 0
