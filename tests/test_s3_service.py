from unittest.mock import MagicMock

from botocore.exceptions import ClientError

ANALYSIS = {
    "project_health": 84,
    "next_task": "Implement Calendar Module",
    "priority": "High",
    "estimated_effort": "3 hours",
    "risks": ["No unit tests"],
}


def test_archive_report_noop_when_disabled(monkeypatch):
    monkeypatch.setenv("USE_S3_ARCHIVE", "false")

    from backend.config import get_settings

    get_settings.cache_clear()

    from backend.services.s3_service import S3ArchiveService

    service = S3ArchiveService()
    assert service.enabled is False
    assert service.archive_report("octocat/Hello-World", ANALYSIS, "md", "<html></html>") is None

    get_settings.cache_clear()


def test_archive_report_writes_three_objects_when_enabled(monkeypatch):
    monkeypatch.setenv("USE_S3_ARCHIVE", "true")
    monkeypatch.setenv("S3_REPORTS_BUCKET", "projectpilot-reports")

    from backend.config import get_settings

    get_settings.cache_clear()

    fake_client = MagicMock()
    monkeypatch.setattr(
        "backend.services.s3_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.s3_service import S3ArchiveService

    service = S3ArchiveService()
    result = service.archive_report("octocat/Hello-World", ANALYSIS, "md body", "<html></html>")

    assert result is not None
    assert result.bucket == "projectpilot-reports"
    assert result.markdown_key.endswith("report.md")
    assert result.html_key.endswith("report.html")
    assert result.analysis_key.endswith("analysis.json")
    assert fake_client.put_object.call_count == 3

    get_settings.cache_clear()


def test_archive_report_returns_none_on_client_error(monkeypatch):
    monkeypatch.setenv("USE_S3_ARCHIVE", "true")

    from backend.config import get_settings

    get_settings.cache_clear()

    fake_client = MagicMock()
    fake_client.put_object.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "denied"}}, "PutObject"
    )
    monkeypatch.setattr(
        "backend.services.s3_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.s3_service import S3ArchiveService

    service = S3ArchiveService()
    result = service.archive_report("octocat/Hello-World", ANALYSIS, "md body", "<html></html>")

    assert result is None

    get_settings.cache_clear()
