import json
from unittest.mock import MagicMock

from botocore.exceptions import ClientError, NoCredentialsError


def _client_response(payload: dict) -> dict:
    return {
        "output": {
            "message": {
                "content": [{"text": json.dumps(payload)}],
            }
        }
    }


VALID_ANALYSIS = {
    "project_health": 84,
    "completed_features": ["Authentication"],
    "missing_features": ["Calendar"],
    "next_task": "Implement Calendar Module",
    "priority": "High",
    "estimated_effort": "3 hours",
    "risks": ["No unit tests"],
}


def test_analyze_returns_parsed_json_on_success(monkeypatch):
    fake_client = MagicMock()
    fake_client.converse.return_value = _client_response(VALID_ANALYSIS)
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService

    result = BedrockService().analyze("some repository context")

    assert result["next_task"] == "Implement Calendar Module"
    assert result["project_health"] == 84


def test_analyze_extracts_json_embedded_in_prose(monkeypatch):
    fake_client = MagicMock()
    text = f"Here is my analysis:\n{json.dumps(VALID_ANALYSIS)}\nLet me know if you need more."
    fake_client.converse.return_value = {
        "output": {"message": {"content": [{"text": text}]}}
    }
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService

    result = BedrockService().analyze("some repository context")

    assert result["project_health"] == 84


def test_analyze_falls_back_on_client_error(monkeypatch):
    fake_client = MagicMock()
    fake_client.converse.side_effect = ClientError(
        {"Error": {"Code": "ThrottlingException", "Message": "rate limited"}}, "Converse"
    )
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService, FALLBACK_ANALYSIS

    result = BedrockService().analyze("some repository context")

    assert result == FALLBACK_ANALYSIS


def test_analyze_falls_back_when_credentials_are_missing(monkeypatch):
    fake_client = MagicMock()
    fake_client.converse.side_effect = NoCredentialsError()
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService, FALLBACK_ANALYSIS

    result = BedrockService().analyze("some repository context")

    assert result == FALLBACK_ANALYSIS


def test_analyze_falls_back_on_unparseable_response(monkeypatch):
    fake_client = MagicMock()
    fake_client.converse.return_value = {
        "output": {"message": {"content": [{"text": "not json at all"}]}}
    }
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService, FALLBACK_ANALYSIS

    result = BedrockService().analyze("some repository context")

    assert result == FALLBACK_ANALYSIS


def test_analyze_falls_back_on_invalid_analysis_shape(monkeypatch):
    fake_client = MagicMock()
    fake_client.converse.return_value = _client_response({"project_health": 84})
    monkeypatch.setattr(
        "backend.services.bedrock_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.bedrock_service import BedrockService, FALLBACK_ANALYSIS

    result = BedrockService().analyze("some repository context")

    assert result == FALLBACK_ANALYSIS
