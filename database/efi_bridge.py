"""
Connects the EFI/Alerts engine (ear_calculation.py, alerts.py) to the
database layer. Does not modify those files — only imports and uses
their public classes exactly as written.
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ear_calculation import EFICalculator
from alerts import AlertManager

from database import crud


class EFISessionBridge:
    def __init__(self, user_id: int, ear_threshold: float = 0.22, work_minutes: int = 20, conn=None):
        self.user_id = user_id
        self._conn = conn
        self._calc = EFICalculator(ear_threshold=ear_threshold)
        self._alerts = AlertManager(work_minutes=work_minutes)
        self._session_id = None
        self._breaks_taken = 0

    def start_session(self) -> int:
        self._session_id = crud.start_session(self.user_id, self._conn)
        self._breaks_taken = 0
        return self._session_id

    def record_reading(self, eye_input, distance_cm: float = 55.0) -> dict:
        """Feed one reading (landmarks dict, EAR-analyzer dict, or raw EAR
        float) through EFICalculator, then AlertManager. Logs an alert to
        the database whenever one is triggered."""
        if self._session_id is None:
            raise RuntimeError("start_session() must be called first")

        calc_result = self._calc.process(eye_input, distance_cm=distance_cm)
        alert_type, alert_msg = self._alerts.evaluate(calc_result)

        if alert_type is not None:
            crud.log_alert(self._session_id, alert_type, "Snooze", self._conn)

        calc_result["alert_type"] = alert_type
        calc_result["alert_msg"] = alert_msg
        return calc_result

    def record_break_action(self, alert_type: str, action: str) -> None:
        """Call when the user responds to a break prompt (Snooze/Skip/Completed)."""
        crud.log_alert(self._session_id, alert_type, action, self._conn)
        if action == "Completed":
            self._alerts.confirm_break_completed()
            self._breaks_taken += 1
        elif action == "Snooze":
            self._alerts.snooze()
        elif action == "Skip":
            self._alerts.skip()

    def end_session(self) -> dict:
        if self._session_id is None:
            raise RuntimeError("start_session() must be called first")

        summary = self._calc.get_session_summary(breaks_taken=self._breaks_taken)
        crud.end_session(self._session_id, conn=self._conn, **summary)
        session_id, self._session_id = self._session_id, None
        return dict(summary, session_id=session_id)


if __name__ == "__main__":
    from database.db import init_db

    init_db()
    user_id = crud.create_user("bridge_demo", "pass1234", "bridge_demo@example.com")

    bridge = EFISessionBridge(user_id)
    bridge.start_session()

    sample_readings = [
        {"avg_ear": 0.28, "blink_detected": False, "blinks_per_minute": 10.0, "total_blinks": 4},
        {"avg_ear": 0.20, "blink_detected": False, "blinks_per_minute": 4.0, "total_blinks": 4},
        {"avg_ear": 0.28, "blink_detected": True, "blinks_per_minute": 4.0, "total_blinks": 5},
    ]
    for reading in sample_readings:
        result = bridge.record_reading(reading, distance_cm=45.0)
        print(f"strain_score={result['strain_score']} fatigue_level={result['fatigue_level']} "
              f"alert_type={result['alert_type']}")

    summary = bridge.end_session()
    print("\nSession saved to database:", summary)
