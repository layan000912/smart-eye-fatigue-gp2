import sqlite3
from typing import Optional

from database import crud
from database.db import get_connection
from models.user import UserSettings
from services.errors import ServiceError, ValidationError

EAR_THRESHOLD_RANGE = (0.10, 0.40)
REMINDER_INTERVAL_RANGE = (1, 120)
NOTIFICATION_MODES = ("Full Screen", "Banner")


def _settings(row: sqlite3.Row) -> UserSettings:
    return UserSettings(
        user_id=row["user_id"],
        ear_threshold=row["ear_threshold"],
        sound_enabled=bool(row["sound_enabled"]),
        notification_mode=row["notification_mode"],
        reminder_interval=row["reminder_interval"],
    )


class SettingsService:
    def __init__(self, conn: Optional[sqlite3.Connection] = None):
        self._conn = conn

    def _connection(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    def _release(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def load(self, user_id: int) -> UserSettings:
        conn = self._connection()
        try:
            row = crud.get_settings(user_id, conn)
            if row is None:
                raise ServiceError("error.settings_missing")
            return _settings(row)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)

    def save(self, user_id: int, **fields) -> UserSettings:
        if "ear_threshold" in fields:
            low, high = EAR_THRESHOLD_RANGE
            if not (low <= fields["ear_threshold"] <= high):
                raise ValidationError("error.ear_threshold_range")
        if "reminder_interval" in fields:
            low, high = REMINDER_INTERVAL_RANGE
            if not (low <= fields["reminder_interval"] <= high):
                raise ValidationError("error.reminder_interval_range")
        if "notification_mode" in fields and fields["notification_mode"] not in NOTIFICATION_MODES:
            raise ValidationError("error.notification_mode_invalid")

        conn = self._connection()
        try:
            crud.update_settings(user_id, conn, **fields)
            row = crud.get_settings(user_id, conn)
            return _settings(row)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)
