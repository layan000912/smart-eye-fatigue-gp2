import sqlite3
import sys
import time
from pathlib import Path

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QStackedWidget,
    QVBoxLayout, QWidget,
)

from database import crud
from models.session import ACTION_SNOOZE
from models.user import UserProfile
from services import autostart
from services.auth_service import AuthService
from services.email_service import EmailConfigError, EmailService
from services.preferences import Preferences
from services.report_service import ReportService
from services.settings_service import SettingsService
from ui.components.sidebar import Sidebar
from ui.components.ambient import AmbientStars
from ui.components.topbar import TopBar
from ui.break_popup import BreakPopup
from ui.context import AppContext
from ui.pages.break_page import BreakPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.help_page import HelpPage
from ui.pages.login_page import LoginPage
from ui.pages.register_page import RegisterPage
from ui.pages.report_page import ReportPage
from ui.pages.settings_page import SettingsPage
from ui.styles.theme import theme
from ui.translations.translator import t, translator
from ui.styles.typography import scale_signals, set_text_scale, set_ui_scale
from ui.tray import TrayController
from ui.weekly_controller import WeeklyReportController

APP_PAGES = ("dashboard", "reports", "break", "settings", "help")
WEEKLY_CHECK_MS = 10 * 60 * 1000
LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo.png"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(t("app.name"))
        # Start at a comfortable proportion of the usable display; never exceed it.
        from PyQt5.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry() if screen is not None else None
        screen_w = available.width() if available is not None else 1280
        screen_h = available.height() if available is not None else 800
        scale = min(1.0, screen_w / 1360.0, screen_h / 860.0)
        set_ui_scale(scale)
        min_w = min(720, max(560, screen_w - 24))
        min_h = min(520, max(440, screen_h - 24))
        target_w = min(1360, max(min_w, int(screen_w * 0.94)))
        target_h = min(860, max(min_h, int(screen_h * 0.92)))
        self.setMinimumSize(min_w, min_h)
        self.resize(target_w, target_h)
        self._last_email_at: dict[str, float] = {}
        self._quitting = False
        self._was_monitoring = False
        if LOGO_PATH.exists():
            self.setWindowIcon(QIcon(str(LOGO_PATH)))

        self.ctx = AppContext(
            auth=AuthService(),
            settings_service=SettingsService(),
            reports=ReportService(),
            preferences=Preferences(),
        )
        set_text_scale(self.ctx.preferences.text_scale)

        self.ctx.weekly = WeeklyReportController(self.ctx.reports, self.ctx.preferences, self)
        self.ctx.weekly.finished.connect(self._on_weekly_finished)
        self.ctx.weekly.pdf_created.connect(self._on_pdf_created)
        self.ctx.weekly.email_sent.connect(self._on_weekly_email_sent)
        self.tray = TrayController(self.windowIcon(), self)
        self.tray.open_requested.connect(self.show_and_raise)
        self.tray.toggle_monitoring_requested.connect(self._tray_toggle_monitoring)
        self.tray.autostart_toggled.connect(self._tray_autostart)
        self.tray.quit_requested.connect(self.quit_app)
        self.tray.notification_clicked.connect(self._open_break_page)
        self.break_popup = BreakPopup(self._alert_pending)
        self.break_popup.start_requested.connect(self._start_break_from_popup)
        self.break_popup.snooze_requested.connect(self._snooze_from_popup)
        self.tray.set_autostart_checked(autostart.is_enabled())
        self._weekly_timer = QTimer(self)
        self._weekly_timer.setInterval(WEEKLY_CHECK_MS)
        self._weekly_timer.timeout.connect(self._check_weekly_report)
        translator.language_changed.connect(lambda language: setattr(self.ctx.preferences, "language", language))

        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        # login / register
        self.login_page = LoginPage(self.ctx)
        self.login_page.authenticated.connect(self._on_authenticated)
        self.login_page.create_account_requested.connect(self._show_register)

        self.register_page = RegisterPage(self.ctx)
        self.register_page.registered.connect(self._on_registered)
        self.register_page.login_requested.connect(self._show_login)

        # main app
        self.app_shell = self._build_app_shell()

        self.root_stack.addWidget(self.login_page)
        self.root_stack.addWidget(self.register_page)
        self.root_stack.addWidget(self.app_shell)

        theme.set_palette(self.ctx.preferences.palette)
        theme.set_appearance(self.ctx.preferences.appearance)
        theme.changed.connect(self._apply_stylesheet)
        scale_signals.changed.connect(self._apply_stylesheet)
        self._apply_stylesheet()
        self._show_login()

    # ---------------- background / tray ----------------
    def show_and_raise(self) -> None:
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        self._quitting = True
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        keep_running = (
            not self._quitting
            and self.ctx.user is not None
            and self.ctx.preferences.run_in_background
            and self.tray.available
        )
        if keep_running:
            event.ignore()
            self.hide()
            if not self.ctx.preferences.tray_hint_shown:
                self.ctx.preferences.tray_hint_shown = True
                self.tray.notify(t("tray.hint_title"), t("tray.hint_body"))
            return
        self.tray.hide()
        event.accept()
        QApplication.quit()

    def _sync_tray(self) -> None:
        session = self.ctx.session
        active = bool(session is not None and session.service.active)
        self.tray.set_state(self.ctx.user is not None, active)
        if self._was_monitoring and not active and self.ctx.user is not None:
            self.notify(t("event.data_saved.title"), t("event.data_saved.body"), "success", force_desktop=True)
        self._was_monitoring = active

    def _tray_toggle_monitoring(self) -> None:
        if self.ctx.user is not None:
            self.dashboard_page._toggle_monitoring()

    def _tray_autostart(self, enabled: bool) -> None:
        if autostart.supported() and not autostart.set_enabled(enabled):
            self.tray.set_autostart_checked(autostart.is_enabled())

    # ---------------- notifications ----------------
    def _is_attended(self) -> bool:
        return self.isVisible() and not self.isMinimized() and self.isActiveWindow()

    def notify(self, title: str, message: str, kind: str = "info", force_desktop: bool = False) -> None:
        """One place for every on-screen message: an in-app banner while you look at the app,
        a Windows notification when the window is hidden or in the background."""
        if self._is_attended() and not force_desktop:
            self._show_toast(title, message, kind)
            return
        if self.isVisible():
            QApplication.alert(self, 0)  # make the taskbar button flash until you come back
        wants_desktop = force_desktop or self.ctx.user is None or self.ctx.preferences.desktop_notifications(self.ctx.user.id)
        shown = wants_desktop and self.tray.notify(title, message)
        if force_desktop or not shown:
            self._show_toast(title, message, kind)

    def _notify_desktop(self, title: str, message: str) -> None:  # kept for older callers
        self.notify(title, message, "info", force_desktop=True)

    def _on_weekly_finished(self, key: str, manual: bool) -> None:
        if key == "weekly.failed":
            self.notify(t("event.weekly_failed.title"), t("event.weekly_failed.body"), "error")
        elif key == "weekly.pdf_failed":
            self.notify(t("event.weekly_failed.title"), t("weekly.pdf_failed"), "error")
        elif manual and key == "weekly.no_data":
            self.notify(t("event.weekly_nodata.title"), t("event.weekly_nodata.body"), "info")
        elif manual and key == "weekly.not_configured":
            self.notify(t("event.weekly_setup.title"), t("event.weekly_setup.body"), "warning")

    def _on_break_completed(self) -> None:
        self.notify(t("event.break_done.title"), t("event.break_done.body"), "success")
        if self.ctx.settings.sound_enabled:
            self._play_sound()

    def _on_weekly_email_sent(self, email: str) -> None:
        self.notify(t("event.weekly_sent.title"), t("event.weekly_sent.body", email=email), "success")

    def _on_pdf_created(self, path: str) -> None:
        self.notify(t("event.pdf_created.title"), t("event.pdf_created.body", path=path), "success")

    def _check_weekly_report(self) -> None:
        if self.ctx.user is not None and self.ctx.weekly is not None:
            self.ctx.weekly.check_schedule(self.ctx.user)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._toast.move(max(18, self.width() - self._toast.width() - 28), 96)
        shell = self.app_shell if hasattr(self, "app_shell") else None
        if shell is not None and hasattr(shell, "_ambient_stars"):
            shell._ambient_stars.setGeometry(shell.rect())
        # Recover useful content width on smaller laptop screens.
        if hasattr(self, "sidebar"):
            self.sidebar.set_compact(self.width() < 1180)


    def _build_app_shell(self) -> QWidget:
        shell = QWidget()
        shell.setObjectName("Root")
        stars = AmbientStars(shell, 22)
        stars.setGeometry(shell.rect())
        stars.lower()
        shell._ambient_stars = stars
        outer = QHBoxLayout(shell)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.navigate.connect(self._navigate)
        self.sidebar.logout_requested.connect(self._logout)
        self.sidebar.help_requested.connect(lambda: self._navigate("help"))
        outer.addWidget(self.sidebar)

        column = QWidget()
        column_layout = QVBoxLayout(column)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.setSpacing(0)
        column_layout.addWidget(TopBar())

        self.page_stack = QStackedWidget()
        self._toast = self._build_toast(shell)
        self.dashboard_page = DashboardPage(self.ctx, self._navigate)
        self.report_page = ReportPage(self.ctx, self._navigate)
        self.break_page = BreakPage(self.ctx, self._navigate)
        self.settings_page = SettingsPage(self.ctx)
        self.help_page = HelpPage(self.ctx, self._navigate)
        self.break_page.break_completed.connect(self._on_break_completed)

        self._pages = {
            "dashboard": self.dashboard_page,
            "reports": self.report_page,
            "break": self.break_page,
            "settings": self.settings_page,
            "help": self.help_page,
        }
        for page in self._pages.values():
            self.page_stack.addWidget(page)
        column_layout.addWidget(self.page_stack, 1)
        outer.addWidget(column, 1)

        self.ctx_session_connected = False
        return shell

    def _connect_session_signals(self) -> None:
        if self.ctx_session_connected or self.ctx.session is None:
            return
        self.ctx.session.updated.connect(self.dashboard_page.refresh)
        self.ctx.session.state_changed.connect(self.dashboard_page.refresh)
        self.ctx.session.alerts_changed.connect(self.dashboard_page.refresh_alerts)
        self.ctx.session.alert_raised.connect(self._on_alert_raised)
        self.ctx.session.brightness_increased.connect(self._on_brightness_increased)
        self.ctx.session.failed.connect(self.dashboard_page.show_failure)
        self.ctx.session.failed.connect(lambda code: self.notify(t("event.camera.title"), t(code), "error"))
        self.ctx.session.alert_expired.connect(lambda _type: self.break_page.on_show())
        self.ctx.session.alert_expired.connect(lambda _type: self.break_popup.dismiss())
        self.ctx.session.state_changed.connect(self._sync_tray)
        self.ctx_session_connected = True

    def _on_alert_raised(self, alert_type: str) -> None:
        self.break_page.show_alert(alert_type)
        fatigue = alert_type == "Fatigue"
        title = t("alert.type.fatigue" if fatigue else "alert.type.20_20_20")
        message = t("notification.fatigue_body" if fatigue else "notification.scheduled_body")
        if self.ctx.settings.notification_mode == "Full Screen":
            self.notify(title, message, "warning")
            self.show_and_raise()
            self._navigate("break")
        else:
            # A card in the corner of the screen, on top of whatever program is in use, instead of
            # pulling the app forward. Its buttons start the break (opening the break page) or snooze it.
            if not self._is_attended():
                QApplication.alert(self, 0)
            self.break_popup.show_alert(title, message, self.ctx.break_minutes)
        if self.ctx.settings.sound_enabled:
            self._play_sound()
        self._send_email_alert(title, message)

    @staticmethod
    def _play_sound() -> None:
        if sys.platform == "win32":
            try:
                import winsound

                winsound.MessageBeep(winsound.MB_ICONASTERISK)
                return
            except Exception:
                pass
        QApplication.beep()

    def _open_break_page(self) -> None:
        self.break_popup.dismiss()
        self.show_and_raise()
        if self.ctx.user is not None:
            self._navigate("break")

    def _alert_pending(self) -> bool:
        session = self.ctx.session
        return bool(self.ctx.user is not None and session is not None and session.service.pending_alert)

    def _start_break_from_popup(self) -> None:
        self._open_break_page()
        if self.ctx.user is not None and not self.break_page._running:
            self.break_page._toggle_break()

    def _snooze_from_popup(self) -> None:
        if self.ctx.user is not None and self.ctx.session.service.pending_alert:
            self.break_page._respond(ACTION_SNOOZE)

    def _on_brightness_increased(self, value: int) -> None:
        title = t("notification.brightness_title")
        message = t("notification.brightness_body", value=value)
        self.notify(title, message, "warning")
        self._send_email_alert(title, message)

    def _send_email_alert(self, title: str, message: str) -> None:
        if self.ctx.user is None or not self.ctx.preferences.email_alerts(self.ctx.user.id):
            return
        now = time.monotonic()
        if now - self._last_email_at.get(title, 0.0) < 300:
            return
        try:
            service = EmailService.from_environment()
            recipient = service.alert_recipient or self.ctx.user.email
            service.send_alert(recipient, self.ctx.user.name, title, message)
            self._last_email_at[title] = now
        except (EmailConfigError, OSError, RuntimeError):
            # email is optional, the toast still shows
            return

    def _build_toast(self, parent: QWidget) -> QFrame:
        toast = QFrame(parent)
        toast.setObjectName("NotificationToast")
        toast.setMaximumWidth(390)
        toast.setMinimumWidth(240)
        toast.hide()
        layout = QVBoxLayout(toast)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(4)
        title = QLabel()
        title.setObjectName("ToastTitle")
        body = QLabel()
        body.setObjectName("ToastBody")
        body.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(body)
        toast._title, toast._body = title, body
        toast._hide_timer = QTimer(toast)
        toast._hide_timer.setSingleShot(True)
        toast._hide_timer.timeout.connect(toast.hide)
        return toast

    def _show_toast(self, title: str, message: str, kind: str = "info") -> None:
        toast = self._toast
        if toast.property("kind") != kind:
            toast.setProperty("kind", kind)
            toast.style().unpolish(toast)
            toast.style().polish(toast)
        toast._title.setText(title)
        toast._body.setText(message)
        toast.adjustSize()
        toast.move(max(18, self.width() - toast.width() - 28), 96)
        toast.show()
        toast.raise_()
        toast._hide_timer.start(7000)


    def _navigate(self, key: str) -> None:
        if key not in APP_PAGES:
            return
        self.root_stack.setCurrentWidget(self.app_shell)
        self.page_stack.setCurrentWidget(self._pages[key])
        self.sidebar.set_active(key)
        self._pages[key].on_show()

    def _show_login(self) -> None:
        self.login_page.prepare()
        self.root_stack.setCurrentWidget(self.login_page)

    def _show_register(self) -> None:
        self.register_page.prepare()
        self.root_stack.setCurrentWidget(self.register_page)

    def try_auto_sign_in(self) -> bool:
        """Open straight into the account that chose "Remember me" (needed for all-day background use)."""
        user_id = self.ctx.preferences.auto_sign_in_user_id
        if not user_id:
            return False
        try:
            conn = __import__("database.db", fromlist=["get_connection"]).get_connection()
            try:
                row = crud.get_user_by_id(user_id, conn)
            finally:
                conn.close()
        except sqlite3.Error:
            return False
        if row is None:
            self.ctx.preferences.forget_sign_in()
            return False
        self._on_authenticated(UserProfile(id=row["id"], name=row["username"], email=row["email"]), auto=True)
        return True

    def _on_registered(self, email: str) -> None:
        self._show_login()
        self.login_page.prepare(email=email, notice_key="register.submit")

    def _on_authenticated(self, user, auto: bool = False) -> None:
        self.ctx.sign_in(user)
        self._connect_session_signals()
        self.sidebar.set_user(user)
        self._navigate("dashboard")
        self._sync_tray()
        self._weekly_timer.start()
        QTimer.singleShot(45_000, self._check_weekly_report)
        if auto and self.ctx.preferences.auto_monitor(user.id) and not self.ctx.session.service.active:
            self.dashboard_page._toggle_monitoring()

    def _logout(self) -> None:
        self.ctx.sign_out()
        self.ctx.preferences.forget_sign_in()
        self._weekly_timer.stop()
        self.ctx_session_connected = False
        self._was_monitoring = False
        self._sync_tray()
        self._show_login()


    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(theme.stylesheet())
        if hasattr(self, "ctx"):
            self.ctx.preferences.palette = theme.palette_name
            self.ctx.preferences.appearance = theme.appearance
