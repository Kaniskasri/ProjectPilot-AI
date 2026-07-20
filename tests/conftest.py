import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("GITHUB_TOKEN", "test-token")
os.environ.setdefault("SES_SENDER_EMAIL", "sender@example.com")
os.environ.setdefault("SES_RECIPIENT_EMAIL", "recipient@example.com")
os.environ.setdefault("INTERNAL_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def _isolated_history_file(tmp_path, monkeypatch):
    """Redirect the local report-history store so tests never touch reports/history.json."""

    from backend.config import get_settings

    monkeypatch.setenv("REPORTS_HISTORY_FILE", str(tmp_path / "history.json"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
