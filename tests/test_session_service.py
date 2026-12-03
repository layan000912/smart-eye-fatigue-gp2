from services.auth_service import AuthService
from services.demo_monitoring import DemoMonitoringSource
from services.session_service import SessionService
from services.errors import ServiceError
import pytest


def _user(conn):
    return AuthService(conn).register("Sara Ahmed", "sara@example.com", "secret123", "secret123")


def test_start_and_tick_produces_snapshot(conn):
    user = _user(conn)
    service = SessionService(user.id, conn)
    source = DemoMonitoringSource(0.22)
    source.start()
    service.start(source, reminder_interval_minutes=20)

    assert service.active
    assert service.is_demo

    for _ in range(3):
        service.tick()

    assert service.latest is not None
    assert service.latest.blink_count >= 0


def test_stop_returns_summary_and_persists_session(conn):
    user = _user(conn)
    service = SessionService(user.id, conn)
    source = DemoMonitoringSource(0.22)
    source.start()
    service.start(source, reminder_interval_minutes=20)
    service.tick()
    summary = service.stop()

    assert summary is not None
    assert not service.active

    from database import crud

    history = crud.get_session_history(user.id, conn)
    assert len(history) == 1
    assert history[0]["end_time"] is not None


def test_cannot_start_twice(conn):
    user = _user(conn)
    service = SessionService(user.id, conn)
    source = DemoMonitoringSource(0.22)
    source.start()
    service.start(source, reminder_interval_minutes=20)

    with pytest.raises(ServiceError) as excinfo:
        other_source = DemoMonitoringSource(0.22)
        other_source.start()
        service.start(other_source, reminder_interval_minutes=20)
    assert excinfo.value.code == "error.session_already_active"


def test_record_break_action_logs_real_action(conn):
    user = _user(conn)
    service = SessionService(user.id, conn)
    source = DemoMonitoringSource(0.22)
    source.start()
    service.start(source, reminder_interval_minutes=20)

    stored = service.record_break_action("20-20-20", "Skip")
    assert stored

    alerts = service.recent_alerts()
    assert len(alerts) == 1
    assert alerts[0].user_action == "Skip"
    assert service.pending_alert is None


def test_source_is_stopped_if_database_cannot_start_session(conn):
    source = DemoMonitoringSource(0.22)
    source.start()
    service = SessionService(user_id=999999, conn=conn)

    with pytest.raises(ServiceError) as excinfo:
        service.start(source, reminder_interval_minutes=20)

    assert excinfo.value.code == "error.database_unavailable"
    assert source._started_at is None
    assert not service.active
