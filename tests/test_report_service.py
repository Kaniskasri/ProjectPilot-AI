from backend.services.report_service import build_markdown_report, generate_report

ANALYSIS = {
    "project_health": 84,
    "completed_features": ["Authentication", "Dashboard"],
    "missing_features": ["Calendar"],
    "next_task": "Implement Calendar Module",
    "priority": "High",
    "estimated_effort": "3 hours",
    "risks": ["README outdated", "No unit tests"],
}


def test_build_markdown_report_contains_key_sections():
    markdown = build_markdown_report("octocat/Hello-World", ANALYSIS)

    assert "octocat/Hello-World" in markdown
    assert "84%" in markdown
    assert "Implement Calendar Module" in markdown
    assert "README outdated" in markdown


def test_generate_report_html_and_markdown():
    report = generate_report("octocat/Hello-World", ANALYSIS)

    assert "octocat/Hello-World" in report.subject
    assert "Implement Calendar Module" in report.html_body
    assert "84" in report.html_body
    assert "No unit tests" in report.html_body
    assert "$" not in report.html_body  # all template placeholders substituted
