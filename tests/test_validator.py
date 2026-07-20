import pytest

from backend.utils.validator import (
    ValidationError,
    parse_github_repository,
    validate_ai_analysis,
    validate_email,
)


@pytest.mark.parametrize(
    "repository,expected",
    [
        ("owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo.git", ("owner", "repo")),
        ("https://github.com/owner/repo/", ("owner", "repo")),
    ],
)
def test_parse_github_repository_valid(repository, expected):
    assert parse_github_repository(repository) == expected


def test_parse_github_repository_invalid():
    with pytest.raises(ValidationError):
        parse_github_repository("not-a-valid-repository")


def test_validate_email_valid():
    assert validate_email(" dev@example.com ") == "dev@example.com"


def test_validate_email_invalid():
    with pytest.raises(ValidationError):
        validate_email("not-an-email")


def test_validate_ai_analysis_missing_fields():
    with pytest.raises(ValidationError):
        validate_ai_analysis({"project_health": 80})


def test_validate_ai_analysis_valid():
    analysis = {
        "project_health": 80,
        "next_task": "Do X",
        "priority": "High",
        "estimated_effort": "2 hours",
        "risks": [],
    }
    assert validate_ai_analysis(analysis) == analysis
