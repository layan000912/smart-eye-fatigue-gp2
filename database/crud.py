import sqlite3
from typing import Optional

from database.db import get_connection
from database.security import hash_password, verify_password

# ---------- User ----------


def create_user(username: str, password: str, email: str, conn: Optional[sqlite3.Connection] = None) -> int:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO User (username, password_hash, email) VALUES (?, ?, ?)",
            (username, hash_password(password), email),
        )
        user_id = cursor.lastrowid
        conn.execute("INSERT INTO User_Settings (user_id) VALUES (?)", (user_id,))
        conn.commit()
        return user_id
    finally:
        if owns_conn:
            conn.close()


def get_user_by_username(username: str, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute("SELECT * FROM User WHERE username = ?", (username,)).fetchone()
    finally:
        if owns_conn:
            conn.close()


def get_user_by_id(user_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute("SELECT * FROM User WHERE id = ?", (user_id,)).fetchone()
    finally:
        if owns_conn:
            conn.close()


def verify_login(username: str, password: str, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        user = get_user_by_username(username, conn)
        if user is None or not verify_password(password, user["password_hash"]):
            return None
        return user
    finally:
        if owns_conn:
            conn.close()


# ---------- User_Settings ----------


def get_settings(user_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute("SELECT * FROM User_Settings WHERE user_id = ?", (user_id,)).fetchone()
    finally:
        if owns_conn:
            conn.close()


def update_settings(user_id: int, conn: Optional[sqlite3.Connection] = None, **fields) -> None:
    if not fields:
        return
    allowed = {"ear_threshold", "sound_enabled", "notification_mode", "reminder_interval"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"Unknown settings field(s): {unknown}")

    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        assignments = ", ".join(f"{key} = ?" for key in fields)
        conn.execute(
            f"UPDATE User_Settings SET {assignments} WHERE user_id = ?",
            (*fields.values(), user_id),
        )
        conn.commit()
    finally:
        if owns_conn:
            conn.close()


# ---------- Session ----------


def start_session(user_id: int, conn: Optional[sqlite3.Connection] = None) -> int:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        cursor = conn.execute("INSERT INTO Session (user_id) VALUES (?)", (user_id,))
        conn.commit()
        return cursor.lastrowid
    finally:
        if owns_conn:
            conn.close()


def end_session(
    session_id: int,
    total_blinks: int,
    average_ear: float,
    average_efi: float,
    fatigue_level: str,
    breaks_taken: int,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        conn.execute(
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
        conn.commit()
    finally:
        if owns_conn:
            conn.close()


def get_session_history(user_id: int, conn: Optional[sqlite3.Connection] = None) -> list[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute(
            "SELECT * FROM Session WHERE user_id = ? ORDER BY start_time DESC, id DESC",
            (user_id,),
        ).fetchall()
    finally:
        if owns_conn:
            conn.close()


def get_session(session_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute("SELECT * FROM Session WHERE id = ?", (session_id,)).fetchone()
    finally:
        if owns_conn:
            conn.close()


# ---------- Alert_Log ----------


def log_alert(session_id: int, alert_type: str, user_action: str, conn: Optional[sqlite3.Connection] = None) -> int:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO Alert_Log (session_id, alert_type, user_action) VALUES (?, ?, ?)",
            (session_id, alert_type, user_action),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        if owns_conn:
            conn.close()


def get_alerts_for_session(session_id: int, conn: Optional[sqlite3.Connection] = None) -> list[sqlite3.Row]:
    owns_conn = conn is None
    conn = conn or get_connection()
    try:
        return conn.execute(
            "SELECT * FROM Alert_Log WHERE session_id = ? ORDER BY timestamp ASC",
            (session_id,),
        ).fetchall()
    finally:
        if owns_conn:
            conn.close()
