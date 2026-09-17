import sqlite3
from contextlib import contextmanager
from typing import Optional

from database.db import get_connection
from database.security import hash_password, verify_password


@contextmanager
def _connection(conn: Optional[sqlite3.Connection] = None):
    owns_conn = conn is None
    connection = conn or get_connection()
    try:
        yield connection
    except Exception:
        connection.rollback()
        raise
    finally:
        if owns_conn:
            connection.close()


# ---------- User ----------


def create_user(username: str, password: str, email: str, conn: Optional[sqlite3.Connection] = None) -> int:
    if not username or not username.strip():
        raise ValueError("username is required")
    if not password:
        raise ValueError("password is required")
    if not email or not email.strip():
        raise ValueError("email is required")

    with _connection(conn) as c:
        cursor = c.execute(
            "INSERT INTO User (username, password_hash, email) VALUES (?, ?, ?)",
            (username, hash_password(password), email),
        )
        user_id = cursor.lastrowid
        c.execute("INSERT INTO User_Settings (user_id) VALUES (?)", (user_id,))
        c.commit()
        return user_id


def get_user_by_username(username: str, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute("SELECT * FROM User WHERE username = ?", (username,)).fetchone()


def get_user_by_id(user_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute("SELECT * FROM User WHERE id = ?", (user_id,)).fetchone()


def verify_login(username: str, password: str, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    with _connection(conn) as c:
        user = get_user_by_username(username, c)
        if user is None or not verify_password(password, user["password_hash"]):
            return None
        return user


# ---------- User_Settings ----------


def get_settings(user_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute("SELECT * FROM User_Settings WHERE user_id = ?", (user_id,)).fetchone()


def update_settings(user_id: int, conn: Optional[sqlite3.Connection] = None, **fields) -> None:
    if not fields:
        return
    allowed = {"ear_threshold", "sound_enabled", "notification_mode", "reminder_interval"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"Unknown settings field(s): {unknown}")

    with _connection(conn) as c:
        assignments = ", ".join(f"{key} = ?" for key in fields)
        c.execute(
            f"UPDATE User_Settings SET {assignments} WHERE user_id = ?",
            (*fields.values(), user_id),
        )
        c.commit()


# ---------- Session ----------


def start_session(user_id: int, conn: Optional[sqlite3.Connection] = None) -> int:
    with _connection(conn) as c:
        cursor = c.execute("INSERT INTO Session (user_id) VALUES (?)", (user_id,))
        c.commit()
        return cursor.lastrowid


def end_session(
    session_id: int,
    total_blinks: int,
    average_ear: float,
    average_efi: float,
    fatigue_level: str,
    breaks_taken: int,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    with _connection(conn) as c:
        c.execute(
            """
            UPDATE Session
            SET end_time = datetime('now'),
                total_blinks = ?,
                average_ear = ?,
                average_efi = ?,
                fatigue_level = ?,
                breaks_taken = ?
            WHERE id = ?
            """,
            (total_blinks, average_ear, average_efi, fatigue_level, breaks_taken, session_id),
        )
        c.commit()


def get_session_history(user_id: int, conn: Optional[sqlite3.Connection] = None) -> list[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute(
            "SELECT * FROM Session WHERE user_id = ? ORDER BY start_time DESC, id DESC",
            (user_id,),
        ).fetchall()


def get_session(session_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute("SELECT * FROM Session WHERE id = ?", (session_id,)).fetchone()


# ---------- Alert_Log ----------


def log_alert(session_id: int, alert_type: str, user_action: str, conn: Optional[sqlite3.Connection] = None) -> int:
    with _connection(conn) as c:
        cursor = c.execute(
            "INSERT INTO Alert_Log (session_id, alert_type, user_action) VALUES (?, ?, ?)",
            (session_id, alert_type, user_action),
        )
        c.commit()
        return cursor.lastrowid


def get_alerts_for_session(session_id: int, conn: Optional[sqlite3.Connection] = None) -> list[sqlite3.Row]:
    with _connection(conn) as c:
        return c.execute(
            "SELECT * FROM Alert_Log WHERE session_id = ? ORDER BY timestamp ASC",
            (session_id,),
        ).fetchall()
