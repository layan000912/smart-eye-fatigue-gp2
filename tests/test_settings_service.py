import pytest

from services.auth_service import AuthService
from services.errors import ValidationError
from services.settings_service import SettingsService


def _user(conn):
    return AuthService(conn).register("Sara Ahmed", "sara@example.com", "secret123", "secret123")


def test_load_returns_defaults(conn):
    user = _user(conn)
    settings = SettingsService(conn).load(user.id)
    assert settings.ear_threshold == pytest.approx(0.25)
    assert settings.reminder_interval == 20
    assert settings.sound_enabled is True
    assert settings.notification_mode == "Banner"  # app default for new accounts (quiet reminders)


def test_save_updates_fields(conn):
    user = _user(conn)
    service = SettingsService(conn)
    updated = service.save(user.id, ear_threshold=0.21, reminder_interval=15)
    assert updated.ear_threshold == pytest.approx(0.21)
    assert updated.reminder_interval == 15


def test_save_rejects_out_of_range_ear_threshold(conn):
    user = _user(conn)
    service = SettingsService(conn)
    with pytest.raises(ValidationError) as excinfo:
        service.save(user.id, ear_threshold=0.9)
    assert excinfo.value.code == "error.ear_threshold_range"


def test_save_rejects_invalid_notification_mode(conn):
    user = _user(conn)
    service = SettingsService(conn)
    with pytest.raises(ValidationError) as excinfo:
        service.save(user.id, notification_mode="Popup")
    assert excinfo.value.code == "error.notification_mode_invalid"
