"""
Connects the EFI/Alerts engine (ear_calculation.py, alerts.py) to the
database layer. Does not modify those files — only imports and uses
their public classes exactly as written.
"""

import sys
import time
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
        self._last_reading_at = None

    def start_session(self) -> int:
        self._session_id = crud.start_session(self.user_id, self._conn)
        self._breaks_taken = 0
        self._last_reading_at = None
        return self._session_id

    def record_reading(self, eye_input, distance_cm: float = None, dt: float = None) -> dict:
        """Feed one reading (landmarks dict, EAR-analyzer dict, or raw EAR
        float) through EFICalculator, then AlertManager. Only flags the
        alert on the result; it is logged once the user actually responds,
        via record_break_action(), so the database never records a user
        action that hasn't happened yet."""
        if self._session_id is None:
            raise RuntimeError("start_session() must be called first")

        # The engine's timers (stare, 20-minute work limit, drowsiness) advance by `dt` per
        # reading. Its default (0.033 s) assumes ~30 readings per second, but the UI feeds
        # one reading per second, so we pass the real elapsed time instead.
        now = time.monotonic()
        if dt is None:
            dt = 0.033 if self._last_reading_at is None else min(now - self._last_reading_at, 5.0)
        self._last_reading_at = now

        calc_result = self._calc.process(eye_input, distance_cm=distance_cm, dt=dt)
        alert_type, alert_msg = self._alerts.evaluate(calc_result, dt=dt)

        calc_result["alert_type"] = alert_type
        calc_result["alert_msg"] = alert_msg
        return calc_result

    def record_break_action(self, alert_type: str, action: str) -> None:
        """Call when the user responds to a break prompt (Snooze/Skip/Completed)."""
        crud.log_alert(self._session_id, alert_type, action, self._conn)
        if action == "Completed":
            self._alerts.confirm_break_completed()
            self._calc.reset_interval()
            self._breaks_taken += 1
        elif action == "Snooze":
            self._alerts.snooze()
        elif action == "Skip":
            self._alerts.skip()
            self._calc.reset_interval()

    def seconds_until_break(self) -> int:
        """Face-present time left before the next 20-20-20 break (the timer pauses while away)."""
        if self._alerts.break_active:
            return 0
        return max(0, int(self._alerts.work_limit - self._alerts.work_time))

    def note_natural_break(self) -> None:
        """The user was away from the screen long enough: that already was a break, restart the timer."""
        self._alerts.work_time = 0.0
        self._alerts.sitting_time = 0.0
        self._alerts.break_active = False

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
