import sqlite3
import time
from collections import deque
from datetime import datetime
from typing import List, Optional

from database import crud
from database.efi_bridge import EFISessionBridge
from models.monitoring import MonitoringSnapshot, SessionSummary
from models.session import ALERT_20_20_20, ALERT_FATIGUE, AlertRecord
from services.errors import ServiceError
from services.report_service import parse_timestamp

SNOOZE_MINUTES = 2
_SUPPORTED_ALERTS = (ALERT_20_20_20, ALERT_FATIGUE)

# --- alert policy: accurate and not annoying -------------------------------------------------
FATIGUE_SCORE = 65.0              # strain score (0-100) that counts as high fatigue
FATIGUE_SUSTAIN_SECONDS = 60.0    # ...it must be that high this long in total (ignores momentary spikes)...
FATIGUE_WINDOW_SECONDS = 90.0     # ...within this recent window. Not an unbroken streak: every blink resets
                                  # the staring time and briefly lowers the score, so a streak never completes.
FATIGUE_COOLDOWN_SECONDS = 20 * 60  # at most one fatigue alert per 20 minutes
BREAK_SETTLE_SECONDS = 5 * 60     # no fatigue alert right after the user took a break
BREAK_DUE_SOON_SECONDS = 3 * 60   # no fatigue alert when the regular 20-20-20 break is about to fire
PENDING_TIMEOUT_SECONDS = 3 * 60  # an alert nobody answers is closed as "Skip" so the cycle continues
AWAY_BREAK_SECONDS = 2 * 60       # stepping away from the screen this long counts as a natural break



class SessionService:
    def __init__(self, user_id: int, conn: Optional[sqlite3.Connection] = None):
        self._user_id = user_id
        self._conn = conn
        self._source = None
        self._bridge: Optional[EFISessionBridge] = None
        self._session_id: Optional[int] = None
        self._ear_threshold = 0.22
        self._latest: Optional[MonitoringSnapshot] = None
        self._pending_alert: Optional[str] = None
        self._started_at: Optional[float] = None
        self._break_interval_seconds = 0
        self._reset_policy_state()

    def _reset_policy_state(self) -> None:
        self._last_tick: Optional[float] = None
        self._pending_since: Optional[float] = None
        self._strain_log: deque = deque()  # (tick time, seconds of high strain in that tick)
        self._last_fatigue_at: Optional[float] = None
        self._last_break_at: Optional[float] = None
        self._absent_seconds = 0.0
        self._away_break_done = False
        self._expired_alert: Optional[str] = None

    @property
    def active(self) -> bool:
        return self._source is not None

    @property
    def is_demo(self) -> bool:
        return bool(self._source and self._source.is_demo)

    @property
    def latest(self) -> Optional[MonitoringSnapshot]:
        return self._latest

    @property
    def pending_alert(self) -> Optional[str]:
        return self._pending_alert

    def start(self, source, reminder_interval_minutes: int) -> None:
        if self.active:
            raise ServiceError("error.session_already_active")
        self._ear_threshold = getattr(source, "ear_threshold", 0.22)
        bridge = EFISessionBridge(
            self._user_id,
            ear_threshold=self._ear_threshold,
            work_minutes=reminder_interval_minutes,
            conn=self._conn,
        )
        try:
            self._session_id = bridge.start_session()
        except sqlite3.Error:
            try:
                source.stop()
            except Exception:
                pass
            raise ServiceError("error.database_unavailable")
        self._bridge = bridge
        self._source = source
        self._latest = None
        self._pending_alert = None
        self._started_at = time.monotonic()
        self._break_interval_seconds = reminder_interval_minutes * 60
        self._reset_policy_state()

    def elapsed_seconds(self) -> int:
        if self._started_at is None:
            return 0
        return int(time.monotonic() - self._started_at)

    def seconds_until_break(self) -> Optional[int]:
        if self._bridge is None:
            return None
        return self._bridge.seconds_until_break()

    def pop_expired_alert(self) -> Optional[str]:
        """The alert (if any) that was closed automatically because nobody answered it."""
        alert, self._expired_alert = self._expired_alert, None
        return alert

    def tick(self) -> Optional[str]:
        if not self.active:
            return None
        now = time.monotonic()
        dt = 1.0 if self._last_tick is None else min(now - self._last_tick, 5.0)
        self._last_tick = now
        reading = self._source.latest()
        calc_result = self._bridge.record_reading(reading)
        face_detected = calc_result["face_detected"]
        self._latest = MonitoringSnapshot(
            timestamp=datetime.now(),
            ear=calc_result["avg_ear"] if face_detected else None,
            eye_closed=(calc_result["avg_ear"] < self._ear_threshold) if face_detected else None,
            blink_count=calc_result["total_blinks"],
            blink_rate_per_min=calc_result["blinks_per_min"] if face_detected else None,
            efi=calc_result["average_efi"] if face_detected else None,
            fatigue_level=calc_result["fatigue_level"] if face_detected else None,
        )
        self._track_presence(face_detected, dt)
        self._expire_pending(now)
        if not face_detected:
            self._strain_log.clear()
            return None
        return self._next_alert(calc_result, dt, now)

    # ---------------- alert policy ----------------
    def _raise(self, alert_type: str, now: float) -> str:
        self._pending_alert = alert_type
        self._pending_since = now
        return alert_type

    def _next_alert(self, calc_result: dict, dt: float, now: float) -> Optional[str]:
        engine_alert = calc_result.get("alert_type")
        if engine_alert == ALERT_20_20_20:  # the regular break always wins
            return self._raise(ALERT_20_20_20, now)
        if self._pending_alert is not None:
            return None
        # "Fatigue" from the engine can also come from a 5 s squint (noisy), so it is not used directly:
        # we require the strain score itself to be high for most of the recent window.
        high = calc_result.get("strain_score", 0.0) >= FATIGUE_SCORE
        self._strain_log.append((now, dt if high else 0.0))
        while self._strain_log and self._strain_log[0][0] <= now - FATIGUE_WINDOW_SECONDS:
            self._strain_log.popleft()
        if sum(seconds for _, seconds in self._strain_log) < FATIGUE_SUSTAIN_SECONDS:
            return None
        if self._last_fatigue_at is not None and now - self._last_fatigue_at < FATIGUE_COOLDOWN_SECONDS:
            return None
        if self._last_break_at is not None and now - self._last_break_at < BREAK_SETTLE_SECONDS:
            return None
        if self._bridge.seconds_until_break() <= BREAK_DUE_SOON_SECONDS:
            return None
        self._last_fatigue_at = now
        self._strain_log.clear()
        return self._raise(ALERT_FATIGUE, now)

    def _track_presence(self, face_detected: bool, dt: float) -> None:
        if face_detected:
            self._absent_seconds = 0.0
            self._away_break_done = False
            return
        self._absent_seconds += dt
        if self._absent_seconds >= AWAY_BREAK_SECONDS and not self._away_break_done:
            self._away_break_done = True
            self._bridge.note_natural_break()
            self._pending_alert = None
            self._pending_since = None

    def _expire_pending(self, now: float) -> None:
        if self._pending_alert is None or self._pending_since is None:
            return
        if now - self._pending_since < PENDING_TIMEOUT_SECONDS:
            return
        alert, self._pending_alert, self._pending_since = self._pending_alert, None, None
        try:
            if alert == ALERT_20_20_20:
                self._bridge.record_break_action(alert, "Skip")  # logs it and restarts the work timer
            else:
                crud.log_alert(self._session_id, alert, "Skip", self._conn)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        self._expired_alert = alert

    def stop(self) -> Optional[SessionSummary]:
        if not self.active:
            return None
        source, self._source = self._source, None
        try:
            source.stop()
        except Exception:
            pass
        try:
            summary = self._bridge.end_session()
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._bridge = None
            self._session_id = None
            self._latest = None
            self._pending_alert = None
            self._started_at = None
        return SessionSummary(
            total_blinks=summary["total_blinks"],
            average_ear=summary["average_ear"],
            average_efi=summary["average_efi"],
            fatigue_level=summary["fatigue_level"],
            breaks_taken=summary["breaks_taken"],
        )

    def record_break_action(self, alert_type: str, action: str) -> bool:
        if not self.active:
            return False
        try:
            self._bridge.record_break_action(alert_type, action)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        self._pending_alert = None
        self._pending_since = None
        if action == "Completed":
            self._last_break_at = time.monotonic()
            self._strain_log.clear()
        return True

    def recent_alerts(self, limit: int = 8) -> List[AlertRecord]:
        if self._session_id is None:
            return []
        try:
            rows = crud.get_alerts_for_session(self._session_id, self._conn)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        records = [
            AlertRecord(
                id=row["id"],
                alert_type=row["alert_type"],
                timestamp=parse_timestamp(row["timestamp"]),
                user_action=row["user_action"],
            )
            for row in rows
        ]
        records.reverse()
        return records[:limit]
