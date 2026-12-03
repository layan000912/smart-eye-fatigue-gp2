from database import crud
from services.auth_service import AuthService
from services.report_service import ReportService


def test_history_includes_blink_rate_and_alerts(conn):
    user = AuthService(conn).register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    session_id = crud.start_session(user.id, conn)
    conn.execute("UPDATE Session SET start_time = '2026-01-01 09:00:00' WHERE id = ?", (session_id,))
    crud.log_alert(session_id, "20-20-20", "Completed", conn)
    crud.end_session(session_id, total_blinks=120, average_ear=0.27, average_efi=0.35, fatigue_level="Moderate", breaks_taken=1, conn=conn)
    conn.execute("UPDATE Session SET end_time = '2026-01-01 09:20:00' WHERE id = ?", (session_id,))
    conn.commit()

    records = ReportService(conn).history(user.id)
    assert len(records) == 1
    record = records[0]
    assert record.total_blinks == 120
    assert record.fatigue_level == "Moderate"
    assert len(record.alerts) == 1
    assert record.alerts[0].user_action == "Completed"
    assert record.blink_rate is not None
    assert record.duration_minutes is not None


def test_history_empty_for_new_user(conn):
    user = AuthService(conn).register("Omar Khaled", "omar@example.com", "secret123", "secret123")
    assert ReportService(conn).history(user.id) == []
