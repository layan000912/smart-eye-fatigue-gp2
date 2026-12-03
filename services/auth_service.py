import re
import sqlite3
from typing import Optional

from database import crud
from database.db import get_connection
from database.security import hash_password, verify_password
from models.user import UserProfile
from services.errors import InvalidCredentialsError, ServiceError, ValidationError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _profile(row: sqlite3.Row) -> UserProfile:
    return UserProfile(id=row["id"], name=row["username"], email=row["email"])


class AuthService:
    def __init__(self, conn: Optional[sqlite3.Connection] = None):
        self._conn = conn

    def _connection(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    def _release(self, conn: sqlite3.Connection) -> None:
        if self._conn is None:
            conn.close()

    def register(self, name: str, email: str, password: str, confirm: str) -> UserProfile:
        name = (name or "").strip()
        email = (email or "").strip()
        if not name:
            raise ValidationError("error.name_required", field="name")
        if not email:
            raise ValidationError("error.email_required", field="email")
        if not _EMAIL_RE.match(email):
            raise ValidationError("error.email_invalid", field="email")
        if not password:
            raise ValidationError("error.password_required", field="password")
        if len(password) < 8:
            raise ValidationError("error.password_short", field="password")
        if password != confirm:
            raise ValidationError("error.password_mismatch", field="confirm")

        conn = self._connection()
        try:
            if crud.get_user_by_username(name, conn) is not None:
                raise ServiceError("error.duplicate_name", field="name")
            try:
                user_id = crud.create_user(name, password, email, conn)
            except sqlite3.IntegrityError:
                raise ServiceError("error.duplicate_email", field="email")
            # App-level default (the database schema is untouched): new accounts get the quiet "Banner"
            # reminders instead of a window that jumps in front of whatever you are doing.
            conn.execute("UPDATE User_Settings SET notification_mode = 'Banner' WHERE user_id = ?", (user_id,))
            conn.commit()
            return _profile(crud.get_user_by_id(user_id, conn))
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)

    def change_password(self, email: str, current: str, new: str, confirm: str) -> None:
        self.login(email, current)  # raises InvalidCredentialsError when the current password is wrong
        self.set_new_password(email, new, confirm)

    def user_exists(self, email: str) -> bool:
        conn = self._connection()
        try:
            return conn.execute("SELECT 1 FROM User WHERE email = ?", ((email or "").strip(),)).fetchone() is not None
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)

    def set_new_password(self, email: str, password: str, confirm: str) -> UserProfile:
        email = (email or "").strip()
        if not password:
            raise ValidationError("error.password_required", field="password")
        if len(password) < 8:
            raise ValidationError("error.password_short", field="password")
        if password != confirm:
            raise ValidationError("error.password_mismatch", field="confirm")
        conn = self._connection()
        try:
            row = conn.execute("SELECT * FROM User WHERE email = ?", (email,)).fetchone()
            if row is None:
                raise ServiceError("error.reset_unknown_email", field="email")
            conn.execute("UPDATE User SET password_hash = ? WHERE id = ?", (hash_password(password), row["id"]))
            conn.commit()
            return _profile(row)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)

    def login(self, email: str, password: str) -> UserProfile:
        email = (email or "").strip()
        if not email:
            raise ValidationError("error.email_required", field="email")
        if not password:
            raise ValidationError("error.password_required", field="password")

        conn = self._connection()
        try:
            row = conn.execute("SELECT * FROM User WHERE email = ?", (email,)).fetchone()
            if row is None or not verify_password(password, row["password_hash"]):
                raise InvalidCredentialsError()
            return _profile(row)
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)

    def rename(self, user_id: int, name: str) -> UserProfile:
        name = (name or "").strip()
        if not name:
            raise ValidationError("error.name_required", field="name")

        conn = self._connection()
        try:
            existing = crud.get_user_by_username(name, conn)
            if existing is not None and existing["id"] != user_id:
                raise ServiceError("error.duplicate_name", field="name")
            conn.execute("UPDATE User SET username = ? WHERE id = ?", (name, user_id))
            conn.commit()
            return _profile(crud.get_user_by_id(user_id, conn))
        except sqlite3.Error:
            raise ServiceError("error.database_unavailable")
        finally:
            self._release(conn)
