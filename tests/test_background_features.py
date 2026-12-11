import time
from datetime import datetime, timedelta

import pytest

from database import crud
from models.session import AlertRecord, SessionRecord
from services import autostart, weekly_report
from services.auth_service import AuthService
from services.email_service import EmailConfigError
from services.errors import ServiceError
from services.password_reset import MODE_EMAILED, MODE_OFFLINE, PasswordResetService
from services.session_service import (
    AWAY_BREAK_SECONDS, FATIGUE_COOLDOWN_SECONDS, FATIGUE_SUSTAIN_SECONDS, FATIGUE_WINDOW_SECONDS,
    PENDING_TIMEOUT_SECONDS, SessionService,
)
from ui import scaling


# ------------------------------------------------------------------ password reset
class FakeMail:
    def __init__(self):
        self.codes = []

    def send_reset_code(self, to, code, minutes):
        self.codes.append((to, code))


def _user(conn):
    crud.create_user("sara", "oldpassword1", "sara@example.com", conn)
    return AuthService(conn)


def test_reset_with_emailed_code(conn):
    auth, mail, clock = _user(conn), FakeMail(), [1000.0]
    service = PasswordResetService(auth, lambda: mail, lambda: clock[0])
    assert service.request("sara@example.com") == MODE_EMAILED
    code = mail.codes[0][1]
    with pytest.raises(ServiceError):
        service.reset_with_code("sara@example.com", "000000" if code != "000000" else "111111", "newpassword1", "newpassword1")
    service.reset_with_code("sara@example.com", code, "newpassword1", "newpassword1")
    assert auth.login("sara@example.com", "newpassword1").name == "sara"
    with pytest.raises(ServiceError):  # a code works once
        service.reset_with_code("sara@example.com", code, "another12345", "another12345")


def test_reset_code_expires_and_unknown_email_rejected(conn):
    auth, mail, clock = _user(conn), FakeMail(), [0.0]
    service = PasswordResetService(auth, lambda: mail, lambda: clock[0])
    with pytest.raises(ServiceError) as unknown:
        service.request("nobody@example.com")
    assert unknown.value.code == "error.reset_unknown_email"
    service.request("sara@example.com")
    clock[0] += 11 * 60
    with pytest.raises(ServiceError) as expired:
        service.reset_with_code("sara@example.com", mail.codes[0][1], "newpassword1", "newpassword1")
    assert expired.value.code == "error.reset_code_expired"


def test_offline_reset_only_when_email_is_not_configured(conn):
    auth = _user(conn)

    def not_configured():
        raise EmailConfigError("no smtp")

    service = PasswordResetService(auth, not_configured)
    assert service.request("sara@example.com") == MODE_OFFLINE
    service.reset_offline("sara@example.com", "newpassword1", "newpassword1")
    assert auth.login("sara@example.com", "newpassword1")
    with pytest.raises(ServiceError):  # too short
        service.reset_offline("sara@example.com", "short", "short")
    with pytest.raises(ServiceError):  # emailed code is mandatory once email works
        PasswordResetService(auth, lambda: FakeMail()).reset_offline("sara@example.com", "newpassword1", "newpassword1")


# ------------------------------------------------------------------ weekly report
def _record(i, days_ago, efi=0.4, hours=2.0, breaks=4, blinks=600):
    end = datetime(2026, 11, 22, 10, 0) - timedelta(days=days_ago)
    return SessionRecord(i, end - timedelta(hours=hours), end, blinks, 0.3, efi, "Low", breaks, [AlertRecord(1, "20-20-20", end, "Completed")])


def test_weekly_summary_numbers_and_trend():
    now = datetime(2026, 11, 22, 10, 0)
    records = [_record(1, 1), _record(2, 2, efi=0.6), _record(3, 9, efi=0.8)]
    summary = weekly_report.build_summary(records, now)
    assert summary.sessions == 2 and round(summary.hours) == 4 and summary.avg_efi == 50
    assert summary.previous_avg_efi == 80 and summary.breaks == 8
    subject, text, html = weekly_report.render(summary, "Sara", "en")
    assert "Sara" in text and "<table" in html and "30 points lower" in text
    assert weekly_report.render(summary, "سارة", "ar")[2].startswith("<!doctype html><html dir=\"rtl\"")
    assert weekly_report.build_summary([], now) is None


def test_weekly_schedule_is_sunday_9am():
    thursday = datetime(2026, 11, 19, 12, 0)
    assert weekly_report.last_due_moment(thursday) == datetime(2026, 11, 15, 9, 0)
    assert weekly_report.is_due(datetime(2026, 11, 10), thursday)
    assert not weekly_report.is_due(datetime(2026, 11, 16), thursday)
    sunday_early = datetime(2026, 11, 22, 8, 0)
    assert weekly_report.last_due_moment(sunday_early) == datetime(2026, 11, 15, 9, 0)
    assert weekly_report.is_due(datetime(2026, 11, 20), datetime(2026, 11, 22, 9, 30))


# ------------------------------------------------------------------ smart alerts
class StubSource:
    is_demo = False
    ear_threshold = 0.22

    def __init__(self):
        self.reading = {"avg_ear": 0.3, "blink_detected": False, "blinks_per_minute": 15.0, "total_blinks": 1,
                        "distance_cm": 60.0}

    def latest(self):
        return self.reading

    def stop(self):
        pass


@pytest.fixture
def clocked(conn, monkeypatch):
    crud.create_user("sara", "oldpassword1", "sara@example.com", conn)
    now = [1000.0]
    monkeypatch.setattr("services.session_service.time.monotonic", lambda: now[0])
    monkeypatch.setattr("database.efi_bridge.time.monotonic", lambda: now[0])
    service = SessionService(1, conn)
    source = StubSource()
    service.start(source, 20)

    def run(seconds, reading=None):
        raised = []
        for _ in range(int(seconds)):
            now[0] += 1.0
            if reading is not None:
                source.reading = reading
            alert = service.tick()
            if alert:
                raised.append(alert)
        return raised

    return service, source, run


STRAINED = {"avg_ear": 0.3, "blink_detected": False, "blinks_per_minute": 2.0, "total_blinks": 1, "distance_cm": 25.0}
RELAXED = {**STRAINED, "blinks_per_minute": 15.0, "distance_cm": 60.0}


def test_regular_break_fires_once_after_20_minutes(clocked):
    service, _source, run = clocked
    assert run(19 * 60) == []
    assert run(2 * 60) == ["20-20-20"]
    assert run(60) == []  # not repeated while it waits for an answer


def test_fatigue_needs_sustained_strain_and_respects_cooldown(clocked):
    service, _source, run = clocked
    assert run(FATIGUE_SUSTAIN_SECONDS - 20, STRAINED) == []  # short strain is ignored
    run(FATIGUE_WINDOW_SECONDS, RELAXED)  # a long relaxed period clears the strain history
    assert run(FATIGUE_SUSTAIN_SECONDS - 20, STRAINED) == []
    run(5, RELAXED)  # a brief dip (a blink resets the staring time) must not restart the count
    assert run(25, STRAINED) == ["Fatigue"]
    service.record_break_action("Fatigue", "Skip")
    assert run(FATIGUE_COOLDOWN_SECONDS - 400, STRAINED) == []  # no second fatigue alert inside 20 minutes


def test_fatigue_alert_fires_when_strain_keeps_dipping(clocked):
    _service, _source, run = clocked
    raised = []
    for _ in range(12):  # high strain broken by a short relaxed moment every 10 seconds
        raised += run(8, STRAINED)
        raised += run(2, RELAXED)
    assert raised == ["Fatigue"]


def test_unanswered_alert_closes_itself_and_work_timer_restarts(clocked):
    service, _source, run = clocked
    run(20 * 60 + 5)
    assert service.pending_alert == "20-20-20"
    run(PENDING_TIMEOUT_SECONDS + 2)
    assert service.pending_alert is None and service.pop_expired_alert() == "20-20-20"
    assert service.seconds_until_break() > 19 * 60


def test_stepping_away_counts_as_a_break(clocked):
    service, _source, run = clocked
    run(15 * 60)
    assert service.seconds_until_break() < 6 * 60
    run(AWAY_BREAK_SECONDS + 5, None)  # no face
    service._source.reading = None
    run(AWAY_BREAK_SECONDS + 5)
    assert service.seconds_until_break() > 19 * 60


# ------------------------------------------------------------------ autostart (Windows registry, faked)
def test_autostart_registry_roundtrip(monkeypatch):
    import sys
    import types

    store = {}

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    fake = types.SimpleNamespace(
        HKEY_CURRENT_USER=1, KEY_READ=1, KEY_SET_VALUE=2, REG_SZ=1,
        OpenKey=lambda *a, **k: Key(),
        SetValueEx=lambda key, name, _r, _t, value: store.__setitem__(name, value),
        QueryValueEx=lambda key, name: (store[name], 1) if name in store else (_ for _ in ()).throw(FileNotFoundError()),
        DeleteValue=lambda key, name: store.pop(name),
    )
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr(autostart, "supported", lambda: True)
    assert autostart.set_enabled(True) and autostart.is_enabled()
    assert "--background" in store[autostart.VALUE_NAME]
    assert autostart.set_enabled(False) and not autostart.is_enabled()


# ------------------------------------------------------------------ screen fitting
def test_fit_scale_shrinks_for_small_screens_only():
    assert scaling.fit_scale(1920, 1040) == 1.0                 # full HD at 100 %
    assert scaling.fit_scale(1536, 816) < 1.0                   # full HD at 125 %
    laptop = scaling.fit_scale(1280, 672)                       # full HD at 150 %
    assert 0.7 <= laptop <= 0.8
    assert scaling.fit_scale(800, 400) == scaling.MIN_SCALE     # never unreadably small
    # once the factor is applied Qt reports a bigger logical screen; the answer stays the same
    assert scaling.fit_scale(1280 / laptop, 672 / laptop, laptop) == laptop


# ------------------------------------------------------------------ change password / CSV export
def test_change_password_requires_the_current_one(conn):
    auth = _user(conn)
    with pytest.raises(ServiceError):
        auth.change_password("sara@example.com", "wrong-password", "newpassword1", "newpassword1")
    with pytest.raises(ServiceError):
        auth.change_password("sara@example.com", "oldpassword1", "short", "short")
    auth.change_password("sara@example.com", "oldpassword1", "newpassword1", "newpassword1")
    assert auth.login("sara@example.com", "newpassword1").name == "sara"
    with pytest.raises(ServiceError):
        auth.login("sara@example.com", "oldpassword1")
