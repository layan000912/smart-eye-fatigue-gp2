import pytest

from services.email_service import EmailConfigError, EmailService


def test_from_environment_requires_smtp_settings(monkeypatch):
    for key in ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr("services.email_service.load_env", lambda: None)
    with pytest.raises(EmailConfigError):
        EmailService.from_environment()


def test_from_environment_builds_service(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "bot@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setattr("services.email_service.load_env", lambda: None)

    service = EmailService.from_environment()
    assert service._host == "smtp.example.com"
    assert service._port == 587
    assert service._sender == "bot@example.com"


def test_from_environment_rejects_non_numeric_port(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "not-a-number")
    monkeypatch.setenv("SMTP_USERNAME", "bot@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setattr("services.email_service.load_env", lambda: None)

    with pytest.raises(EmailConfigError):
        EmailService.from_environment()


def test_from_environment_supports_project_recipient_and_gmail_app_password(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "project@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("SMTP_ALERT_TO", "alerts@example.com")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USE_SSL", "false")
    monkeypatch.setattr("services.email_service.load_env", lambda: None)

    service = EmailService.from_environment()
    assert service._password == "abcdefghijklmnop"
    assert service.alert_recipient == "alerts@example.com"
    assert service._use_tls is True
    assert service._use_ssl is False


def test_from_environment_rejects_both_tls_modes(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "project@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USE_SSL", "true")
    monkeypatch.setattr("services.email_service.load_env", lambda: None)
    with pytest.raises(EmailConfigError):
        EmailService.from_environment()


def test_save_env_values_preserves_other_settings_and_updates_process_env(tmp_path, monkeypatch):
    from services import env

    env_file = tmp_path / ".env"
    env_file.write_text("# keep this comment\nSMART_EYE_DEMO_MODE=false\nSMTP_HOST=old.example.com\n", encoding="utf-8")
    monkeypatch.setattr(env, "_ENV_PATH", env_file)
    monkeypatch.setattr(env, "_loaded", True)
    monkeypatch.delenv("SMTP_HOST", raising=False)

    env.save_env_values({"SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": "587"})

    saved = env_file.read_text(encoding="utf-8")
    assert "# keep this comment" in saved
    assert "SMART_EYE_DEMO_MODE=false" in saved
    assert "SMTP_HOST=smtp.gmail.com" in saved
    assert "SMTP_PORT=587" in saved
    assert __import__("os").environ["SMTP_HOST"] == "smtp.gmail.com"
