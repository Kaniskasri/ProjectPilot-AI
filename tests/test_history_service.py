from backend.services.history_service import HistoryService

ANALYSIS = {
    "project_health": 70,
    "next_task": "Add tests",
    "priority": "High",
    "estimated_effort": "1 hour",
    "risks": ["No CI"],
}


def test_record_and_list_recent(tmp_path, monkeypatch):
    history_file = tmp_path / "history.json"
    monkeypatch.setenv("REPORTS_HISTORY_FILE", str(history_file))
    monkeypatch.setenv("USE_DYNAMODB", "false")

    from backend.config import get_settings

    get_settings.cache_clear()

    service = HistoryService()
    service.record_report("octocat/Hello-World", ANALYSIS)
    service.record_report("octocat/Hello-World", {**ANALYSIS, "project_health": 90})
    service.record_report("other/repo", ANALYSIS)

    all_items = service.list_recent(limit=10)
    assert len(all_items) == 3

    scoped_items = service.list_recent(repository="octocat/Hello-World", limit=10)
    assert len(scoped_items) == 2
    # Most recent first.
    assert scoped_items[0].project_health == 90

    get_settings.cache_clear()
