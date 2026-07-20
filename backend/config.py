"""Application configuration loaded from environment variables.

All runtime configuration flows through this single module so the rest of
the codebase never reads ``os.environ`` directly. Values map 1:1 to the
keys documented in ``.env.example``.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings.

    Populated from environment variables (and a local ``.env`` file when
    present). AWS deployments should set these as Lambda environment
    variables / ECS task definition variables rather than shipping a
    ``.env`` file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Runtime ---------------------------------------------------------
    environment: str = Field(default="local", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # --- AWS ---------------------------------------------------------------
    aws_region: str = Field(default="us-east-1", alias="AWS_REGION")
    use_secrets_manager: bool = Field(default=False, alias="USE_SECRETS_MANAGER")
    secrets_manager_secret_name: str = Field(
        default="projectpilot-ai/credentials", alias="SECRETS_MANAGER_SECRET_NAME"
    )

    # --- GitHub ------------------------------------------------------------
    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    github_api_base_url: str = Field(
        default="https://api.github.com", alias="GITHUB_API_BASE_URL"
    )
    github_repository: str = Field(default="", alias="GITHUB_REPOSITORY")
    github_branch: str = Field(default="main", alias="GITHUB_BRANCH")

    # --- Amazon Bedrock ------------------------------------------------------
    bedrock_model_id: str = Field(
        default="amazon.nova-lite-v1:0", alias="BEDROCK_MODEL_ID"
    )
    bedrock_max_tokens: int = Field(default=2000, alias="BEDROCK_MAX_TOKENS")
    bedrock_temperature: float = Field(default=0.3, alias="BEDROCK_TEMPERATURE")
    bedrock_top_p: float = Field(default=0.9, alias="BEDROCK_TOP_P")

    # --- Amazon SES ------------------------------------------------------------
    ses_sender_email: str = Field(default="", alias="SES_SENDER_EMAIL")
    ses_recipient_email: str = Field(default="", alias="SES_RECIPIENT_EMAIL")
    ses_configuration_set: str = Field(default="", alias="SES_CONFIGURATION_SET")

    # --- Optional storage --------------------------------------------------
    use_dynamodb: bool = Field(default=False, alias="USE_DYNAMODB")
    dynamodb_table_report_history: str = Field(
        default="ProjectPilotReportHistory", alias="DYNAMODB_TABLE_REPORT_HISTORY"
    )
    use_s3_archive: bool = Field(default=False, alias="USE_S3_ARCHIVE")
    s3_reports_bucket: str = Field(default="projectpilot-reports", alias="S3_REPORTS_BUCKET")

    # Local fallback store for report history when USE_DYNAMODB=false (dev/demo use).
    reports_history_file: str = Field(
        default="reports/history.json", alias="REPORTS_HISTORY_FILE"
    )

    # --- FastAPI server ------------------------------------------------------
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    # Comma-separated list of origins allowed to call the API from a browser
    # (the dashboard frontend's dev/prod URL). "*" disables credentialed CORS.
    cors_allowed_origins: str = Field(
        default="http://localhost:5173", alias="CORS_ALLOWED_ORIGINS"
    )

    # --- Analysis tuning -------------------------------------------------------
    max_files_to_analyze: int = Field(default=40, alias="MAX_FILES_TO_ANALYZE")
    max_commits_to_analyze: int = Field(default=15, alias="MAX_COMMITS_TO_ANALYZE")
    max_file_bytes: int = Field(default=20000, alias="MAX_FILE_BYTES")

    # --- Networking / resiliency -----------------------------------------------
    http_timeout_seconds: int = Field(default=15, alias="HTTP_TIMEOUT_SECONDS")
    retry_max_attempts: int = Field(default=3, alias="RETRY_MAX_ATTEMPTS")
    retry_backoff_seconds: float = Field(default=2.0, alias="RETRY_BACKOFF_SECONDS")

    # --- Internal API auth -------------------------------------------------------
    internal_api_key: str = Field(default="change-me-local-dev-key", alias="INTERNAL_API_KEY")

    @field_validator("environment")
    @classmethod
    def _normalize_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"local", "production", "staging", "test"}:
            raise ValueError(
                f"Invalid ENVIRONMENT '{value}'. Expected one of: local, staging, production, test"
            )
        return normalized

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide :class:`Settings` instance.

    ``lru_cache`` ensures environment variables are parsed once, giving the
    rest of the application a cheap, dependency-injectable singleton.
    """

    return Settings()
