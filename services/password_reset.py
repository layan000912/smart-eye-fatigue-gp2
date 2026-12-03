"""Forgot-password flow.

With email configured (SMTP) a 6-digit code is emailed and must be typed in. Without it the app
is fully offline, so a reset by account email is allowed on this device only (the database is a
local file on the same machine anyway).
"""
import hashlib
import secrets
import time
from typing import Callable, Dict, Optional

from services.auth_service import AuthService
from services.email_service import EmailConfigError, EmailService
from services.errors import ServiceError

CODE_TTL_SECONDS = 10 * 60
MAX_ATTEMPTS = 5
RESEND_SECONDS = 45

MODE_EMAILED = "emailed"
MODE_OFFLINE = "offline"


def _digest(email: str, code: str) -> str:
    return hashlib.sha256(f"{email.lower()}:{code}".encode("utf-8")).hexdigest()


class PasswordResetService:
    def __init__(
        self,
        auth: AuthService,
        email_factory: Callable[[], EmailService] = EmailService.from_environment,
        clock: Callable[[], float] = time.time,
    ):
        self._auth = auth
        self._email_factory = email_factory
        self._clock = clock
        self._pending: Dict[str, dict] = {}

    def _email_service(self) -> Optional[EmailService]:
        try:
            return self._email_factory()
        except EmailConfigError:
            return None

    def mode(self) -> str:
        return MODE_EMAILED if self._email_service() is not None else MODE_OFFLINE

    def request(self, email: str) -> str:
        email = (email or "").strip()
        if not email:
            from services.errors import ValidationError
            raise ValidationError("error.email_required", field="email")
        if not self._auth.user_exists(email):
            raise ServiceError("error.reset_unknown_email", field="email")
        service = self._email_service()
        if service is None:
            return MODE_OFFLINE
        key = email.lower()
        previous = self._pending.get(key)
        now = self._clock()
        if previous and now - previous["sent_at"] < RESEND_SECONDS:
            raise ServiceError("error.reset_wait", field="email")
        code = f"{secrets.randbelow(1_000_000):06d}"
        try:
            service.send_reset_code(email, code, CODE_TTL_SECONDS // 60)
        except Exception:
            raise ServiceError("error.reset_email_failed", field="email")
        self._pending[key] = {"digest": _digest(email, code), "sent_at": now, "attempts": 0}
        return MODE_EMAILED

    def reset_with_code(self, email: str, code: str, password: str, confirm: str) -> None:
        email = (email or "").strip()
        entry = self._pending.get(email.lower())
        if entry is None:
            raise ServiceError("error.reset_code_invalid", field="code")
        if self._clock() - entry["sent_at"] > CODE_TTL_SECONDS:
            self._pending.pop(email.lower(), None)
            raise ServiceError("error.reset_code_expired", field="code")
        if entry["attempts"] >= MAX_ATTEMPTS:
            self._pending.pop(email.lower(), None)
            raise ServiceError("error.reset_too_many", field="code")
        entry["attempts"] += 1
        if not secrets.compare_digest(entry["digest"], _digest(email, (code or "").strip())):
            raise ServiceError("error.reset_code_invalid", field="code")
        self._auth.set_new_password(email, password, confirm)
        self._pending.pop(email.lower(), None)

    def reset_offline(self, email: str, password: str, confirm: str) -> None:
        if self._email_service() is not None:
            raise ServiceError("error.reset_code_invalid", field="code")  # must use the emailed code
        self._auth.set_new_password(email, password, confirm)
