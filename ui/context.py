import sqlite3
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal

from models.user import UserProfile, UserSettings
from services.auth_service import AuthService
from services.password_reset import PasswordResetService
from services.preferences import Preferences
from services.report_service import ReportService
from services.session_service import SessionService
from services.settings_service import SettingsService
from ui.session_controller import SessionController


class AppContext(QObject):
    user_changed = pyqtSignal()
    settings_changed = pyqtSignal()

    def __init__(
        self,
        auth: AuthService,
        settings_service: SettingsService,
        reports: ReportService,
        preferences: Preferences,
        conn: Optional[sqlite3.Connection] = None,
    ):
        super().__init__()
        self._conn = conn
        self.auth = auth
        self.password_reset = PasswordResetService(auth)
        self.settings_service = settings_service
        self.reports = reports
        self.preferences = preferences
        self.user: Optional[UserProfile] = None
        self.settings: Optional[UserSettings] = None
        self.session: Optional[SessionController] = None
        self.weekly = None  # WeeklyReportController, attached by the main window

    def sign_in(self, user: UserProfile) -> None:
        self.user = user
        self.settings = self.settings_service.load(user.id)
        self.session = SessionController(SessionService(user.id, self._conn))
        self.user_changed.emit()

    def sign_out(self) -> None:
        if self.session is not None:
            self.session.stop()
            self.session.deleteLater()
        self.user = self.settings = self.session = None

    def update_user(self, user: UserProfile) -> None:
        self.user = user
        self.user_changed.emit()

    def update_settings(self, **fields) -> UserSettings:
        self.settings = self.settings_service.save(self.user.id, **fields)
        self.settings_changed.emit()
        return self.settings

    @property
    def break_minutes(self) -> int:
        return self.preferences.break_minutes(self.user.id)
