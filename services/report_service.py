import sqlite3
from datetime import datetime
from typing import List, Optional

from database import crud
from database.db import get_connection
from models.session import AlertRecord, SessionRecord
from services.errors import ServiceError

_DB_FORMAT = "%Y-%m-%d %H:%M:%S"


def parse_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    return datetime.strptime(value, _DB_FORMAT)


class ReportService:
    def __init__(self, conn: Optional[sqlite3.Connection] = None):
        self._conn = conn

    def _connection(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    def _release(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def history(self, user_id: int) -> List[SessionRecord]:
        conn = self._connection()
        try:
            records = []
            for row in crud.get_session_history(user_id, conn):
                alerts = [
                    AlertRecord(
                        id=alert["id"],
                        alert_type=alert["alert_type"],
                        timestamp=parse_timestamp(alert["timestamp"]),
                        user_action=alert["user_action"],
                    )
                    for alert in crud.get_alerts_for_session(row["id"], conn)
                ]
                records.append(
                    SessionRecord(
                        id=row["id"],
                        started_at=parse_timestamp(row["start_time"]),
                        ended_at=parse_timestamp(row["end_time"]),
                        total_blinks=row["total_blinks"],
                        average_ear=row["average_ear"],
                        average_efi=row["average_efi"],
                        fatigue_level=row["fatigue_level"],
                        breaks_taken=row["breaks_taken"],
                        alerts=alerts,
                    )
                )
            return records
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)
