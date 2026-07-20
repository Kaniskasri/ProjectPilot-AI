import base64
from unittest.mock import MagicMock

import pytest

from backend.services.github_service import GitHubService, GitHubServiceError


def _mock_response(status_code=200, json_data=None, text=""):
    response = MagicMock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 300
    response.json.return_value = json_data or {}
    response.text = text
    return response


def test_build_repository_context(monkeypatch):
    readme_content = base64.b64encode(b"# Demo project\nA sample repo.").decode()

    responses = {
        "/repos/octocat/Hello-World": _mock_response(
            json_data={"default_branch": "main", "description": "demo", "language": "Python", "topics": ["ai"]}
        ),
        "/repos/octocat/Hello-World/commits": _mock_response(
            json_data=[{"commit": {"message": "Add feature\n\nDetails"}}]
        ),
        "/repos/octocat/Hello-World/readme": _mock_response(json_data={"content": readme_content}),
        "/repos/octocat/Hello-World/git/trees/main": _mock_response(
            json_data={"tree": [{"type": "blob", "path": "backend/main.py"}]}
        ),
    }

    def fake_get(self, url, timeout=None, **kwargs):
        for path, response in responses.items():
            if url.endswith(path):
                return response
        raise AssertionError(f"Unexpected URL requested: {url}")

    monkeypatch.setattr("requests.Session.get", fake_get)

    service = GitHubService(token="test-token")
    context = service.build_repository_context("octocat/Hello-World")

    assert context.repository == "Hello-World"
    assert context.language == "Python"
    assert context.recent_commits == ["Add feature"]
    assert "Demo project" in context.readme_excerpt
    assert context.file_paths == ["backend/main.py"]
    assert context.files_analyzed == 1
    assert "Recent commits" in context.to_prompt_text()


def test_build_repository_context_repo_not_found(monkeypatch):
    def fake_get(self, url, timeout=None, **kwargs):
        return _mock_response(status_code=404)

    monkeypatch.setattr("requests.Session.get", fake_get)

    service = GitHubService(token="test-token")
    with pytest.raises(GitHubServiceError):
        service.build_repository_context("octocat/does-not-exist")
