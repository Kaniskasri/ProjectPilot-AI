"""AI Analysis Engine -- sends repository context to Amazon Bedrock.

Per ``docs/07_Agent_Workflow.md`` Step 5, this is the reasoning core of the
agent: it loads the system prompt, sends the repository context, and parses
the model's JSON response into the structure the report service expects.
"""

from __future__ import annotations

import json
import re
from importlib import resources
from typing import Any

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

from backend.config import get_settings
from backend.utils.logger import get_logger
from backend.utils.validator import validate_ai_analysis

logger = get_logger(__name__)

_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)

# Returned when Bedrock is unavailable so the workflow can still send a
# (degraded) report rather than failing outright, per docs/06_System_Design.md.
FALLBACK_ANALYSIS: dict[str, Any] = {
    "project_health": 0,
    "completed_features": [],
    "missing_features": [],
    "next_task": "Unable to generate a recommendation -- Bedrock analysis failed",
    "priority": "Unknown",
    "estimated_effort": "Unknown",
    "risks": ["AI analysis unavailable this run; see logs for details"],
}


def _load_system_prompt() -> str:
    return (
        resources.files("backend.prompts")
        .joinpath("system_prompt.txt")
        .read_text(encoding="utf-8")
    )


def _extract_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = _JSON_BLOCK_RE.search(text)
    if not match:
        raise ValueError(f"No JSON object found in Bedrock response: {text[:300]!r}")
    return json.loads(match.group(0))


class BedrockService:
    def __init__(self) -> None:
        settings = get_settings()
        self._settings = settings
        self._client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        self._system_prompt = _load_system_prompt()

    def analyze(self, repository_context: str) -> dict[str, Any]:
        settings = self._settings
        try:
            response = self._client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": self._system_prompt}],
                messages=[
                    {"role": "user", "content": [{"text": repository_context}]}
                ],
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": settings.bedrock_temperature,
                    "topP": settings.bedrock_top_p,
                },
            )
        except (ClientError, NoCredentialsError):
            logger.exception("bedrock_invoke_failed")
            return FALLBACK_ANALYSIS

        try:
            content_blocks = response["output"]["message"]["content"]
            text = "".join(block.get("text", "") for block in content_blocks)
            analysis = _extract_json(text)
            validate_ai_analysis(analysis)
        except Exception:
            logger.exception("bedrock_response_parse_failed")
            return FALLBACK_ANALYSIS

        logger.info(
            "bedrock_analysis_complete",
            extra={"project_health": analysis.get("project_health")},
        )
        return analysis
