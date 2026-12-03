from database import crud
from database.efi_bridge import EFISessionBridge


def test_record_reading_does_not_log_before_user_responds(conn):
    user_id = crud.create_user("sara", "secret123", "sara@example.com", conn)
    bridge = EFISessionBridge(user_id, conn=conn)
    session_id = bridge.start_session()

    for _ in range(40):
        bridge.record_reading({"avg_ear": 0.05, "distance_cm": 55.0}, distance_cm=55.0)

    assert crud.get_alerts_for_session(session_id, conn) == []


def test_record_break_action_logs_the_real_action(conn):
    user_id = crud.create_user("sara", "secret123", "sara@example.com", conn)
    bridge = EFISessionBridge(user_id, conn=conn)
    session_id = bridge.start_session()

    bridge.record_break_action("Fatigue", "Snooze")
    alerts = crud.get_alerts_for_session(session_id, conn)
    assert len(alerts) == 1
    assert alerts[0]["user_action"] == "Snooze"


def test_end_session_matches_crud_signature(conn):
    user_id = crud.create_user("sara", "secret123", "sara@example.com", conn)
    bridge = EFISessionBridge(user_id, conn=conn)
    bridge.start_session()
    bridge.record_reading({"avg_ear": 0.3}, distance_cm=55.0)

    summary = bridge.end_session()
    assert "total_blinks" in summary
    assert "average_efi" in summary
    assert "fatigue_level" in summary


def test_timers_use_real_elapsed_time(conn):
    user_id = crud.create_user("sara", "secret123", "sara@example.com", conn)
    bridge = EFISessionBridge(user_id, work_minutes=20, conn=conn)
    bridge.start_session()
    fired = None
    for i in range(1200):  # one reading per second for 20 minutes
        r = bridge.record_reading({"avg_ear": 0.30, "blink_detected": True, "blinks_per_minute": 15.0}, dt=1.0)
        if r["alert_type"] == "20-20-20" and fired is None:
            fired = i
    assert fired is not None and 1195 <= fired <= 1200


def test_file_database_persists_user_session_and_alert(tmp_path):
    from database.db import get_connection, init_db

    db_path = tmp_path / "smart_eye_test.db"
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        user_id = crud.create_user("persisted", "secret123", "persisted@example.com", conn)
        bridge = EFISessionBridge(user_id, conn=conn)
        session_id = bridge.start_session()
        bridge.record_reading(
            {
                "avg_ear": 0.30,
                "blink_detected": False,
                "blinks_per_minute": 15.0,
                "total_blinks": 0,
                "distance_cm": 50.0,
            },
            dt=1.0,
        )
        bridge.record_break_action("Fatigue", "Completed")
        bridge.end_session()
    finally:
        conn.close()

    reopened = get_connection(db_path)
    try:
        user = crud.get_user_by_id(user_id, reopened)
        session = crud.get_session(session_id, reopened)
        alerts = crud.get_alerts_for_session(session_id, reopened)
        assert user["username"] == "persisted"
        assert session["end_time"] is not None
        assert session["total_blinks"] == 0
        assert len(alerts) == 1
        assert alerts[0]["user_action"] == "Completed"
    finally:
        reopened.close()


def test_completed_break_resets_only_the_work_interval(conn):
    user_id = crud.create_user("sara2", "secret123", "sara2@example.com", conn)
    bridge = EFISessionBridge(user_id, conn=conn)
    bridge.start_session()
    bridge.record_reading({"avg_ear": 0.30, "blink_detected": False, "blinks_per_minute": 15.0, "distance_cm": 50.0}, dt=1.0)
    assert bridge._calc.get_20min_factors()["avg_total_20m"] is not None
    before = len(bridge._calc.session_scores)

    bridge.record_break_action("20-20-20", "Completed")

    assert bridge._calc.get_20min_factors()["avg_total_20m"] is None
    assert len(bridge._calc.session_scores) == before
