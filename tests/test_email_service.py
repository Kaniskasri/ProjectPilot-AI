from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError, NoCredentialsError


def _throttled_error() -> ClientError:
    return ClientError(
        {"Error": {"Code": "Throttling", "Message": "rate limited"}}, "SendEmail"
    )


def test_send_report_success(monkeypatch):
    fake_client = MagicMock()
    monkeypatch.setattr(
        "backend.services.email_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.services.email_service import EmailService

    service = EmailService(sender_email="sender@example.com")
    service.send_report(
        recipient="dev@example.com", subject="Report", html_body="<p>hi</p>", text_body="hi"
    )

    fake_client.send_email.assert_called_once()
    kwargs = fake_client.send_email.call_args.kwargs
    assert kwargs["Source"] == "sender@example.com"
    assert kwargs["Destination"] == {"ToAddresses": ["dev@example.com"]}


def test_send_report_rejects_invalid_email(monkeypatch):
    fake_client = MagicMock()
    monkeypatch.setattr(
        "backend.services.email_service.boto3.client", lambda service, region_name: fake_client
    )

    from backend.utils.validator import ValidationError
    from backend.services.email_service import EmailService

    service = EmailService(sender_email="sender@example.com")
    with pytest.raises(ValidationError):
        service.send_report(
            recipient="not-an-email", subject="Report", html_body="<p>hi</p>", text_body="hi"
        )

    fake_client.send_email.assert_not_called()


def test_send_report_retries_then_succeeds(monkeypatch):
    monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("RETRY_BACKOFF_SECONDS", "0")

    from backend.config import get_settings

    get_settings.cache_clear()

    fake_client = MagicMock()
    fake_client.send_email.side_effect = [_throttled_error(), None]
    monkeypatch.setattr(
        "backend.services.email_service.boto3.client", lambda service, region_name: fake_client
    )
    monkeypatch.setattr("backend.services.email_service.time.sleep", lambda seconds: None)

    from backend.services.email_service import EmailService

    service = EmailService(sender_email="sender@example.com")
    service.send_report(
        recipient="dev@example.com", subject="Report", html_body="<p>hi</p>", text_body="hi"
    )

    assert fake_client.send_email.call_count == 2

    get_settings.cache_clear()


def test_send_report_raises_email_service_error_when_credentials_are_missing(monkeypatch):
    monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "1")
    monkeypatch.setenv("RETRY_BACKOFF_SECONDS", "0")

    from backend.config import get_settings

    get_settings.cache_clear()

    fake_client = MagicMock()
    fake_client.send_email.side_effect = NoCredentialsError()
    monkeypatch.setattr(
        "backend.services.email_service.boto3.client", lambda service, region_name: fake_client
    )
    monkeypatch.setattr("backend.services.email_service.time.sleep", lambda seconds: None)

    from backend.services.email_service import EmailService, EmailServiceError

    service = EmailService(sender_email="sender@example.com")
    with pytest.raises(EmailServiceError):
        service.send_report(
            recipient="dev@example.com", subject="Report", html_body="<p>hi</p>", text_body="hi"
        )

    get_settings.cache_clear()


def test_send_report_raises_after_exhausting_retries(monkeypatch):
    monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "2")
    monkeypatch.setenv("RETRY_BACKOFF_SECONDS", "0")

    from backend.config import get_settings

    get_settings.cache_clear()

    fake_client = MagicMock()
    fake_client.send_email.side_effect = _throttled_error()
    monkeypatch.setattr(
        "backend.services.email_service.boto3.client", lambda service, region_name: fake_client
    )
    monkeypatch.setattr("backend.services.email_service.time.sleep", lambda seconds: None)

    from backend.services.email_service import EmailService, EmailServiceError

    service = EmailService(sender_email="sender@example.com")
    with pytest.raises(EmailServiceError):
        service.send_report(
            recipient="dev@example.com", subject="Report", html_body="<p>hi</p>", text_body="hi"
        )

    assert fake_client.send_email.call_count == 2

    get_settings.cache_clear()
