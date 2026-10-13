from PyQt5.QtCore import QTimer, Qt
import time
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from services.auth_service import AuthService
from services.email_service import EmailConfigError, EmailService
from services.preferences import Preferences
from services.report_service import ReportService
from services.settings_service import SettingsService
from ui.components.sidebar import Sidebar
from ui.components.ambient import AmbientStars
from ui.components.topbar import TopBar
from ui.context import AppContext
from ui.pages.break_page import BreakPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.login_page import LoginPage
from ui.pages.register_page import RegisterPage
from ui.pages.report_page import ReportPage
from ui.pages.settings_page import SettingsPage
from ui.styles.theme import theme
from ui.translations.translator import t

APP_PAGES = ("dashboard", "reports", "break", "settings")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(t("app.name"))
        self.resize(1360, 860)
        self.setMinimumSize(1080, 700)
        self._last_email_at: dict[str, float] = {}

        self.ctx = AppContext(
            auth=AuthService(),
            settings_service=SettingsService(),
            reports=ReportService(),
            preferences=Preferences(),
        )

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
        self._apply_stylesheet()
        self._show_login()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._toast.move(max(18, self.width() - self._toast.width() - 28), 96)
        shell = self.app_shell if hasattr(self, "app_shell") else None
        if shell is not None and hasattr(shell, "_ambient_stars"):
            shell._ambient_stars.setGeometry(shell.rect())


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
        self.sidebar.help_requested.connect(self._show_help)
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

        self._pages = {
            "dashboard": self.dashboard_page,
            "reports": self.report_page,
            "break": self.break_page,
            "settings": self.settings_page,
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
        self.ctx_session_connected = True

    def _on_alert_raised(self, alert_type: str) -> None:
        self.break_page.show_alert(alert_type)
        title = t("alert.type.fatigue") if alert_type == "Fatigue" else t("alert.type.20_20_20")
        message = t("notification.break_body")
        self._show_toast(title, message)
        self._send_email_alert(title, message)
        self._navigate("break")

    def _on_brightness_increased(self, value: int) -> None:
        title = t("notification.brightness_title")
        message = t("notification.brightness_body", value=value)
        self._show_toast(title, message)
        self._send_email_alert(title, message)

    def _send_email_alert(self, title: str, message: str) -> None:
        if self.ctx.user is None or not self.ctx.preferences.email_alerts(self.ctx.user.id):
            return
        now = time.monotonic()
        if now - self._last_email_at.get(title, 0.0) < 300:
            return
        try:
            EmailService.from_environment().send_alert(self.ctx.user.email, self.ctx.user.name, title, message)
            self._last_email_at[title] = now
        except (EmailConfigError, OSError, RuntimeError):
            # email is optional, the toast still shows
            return

    def _build_toast(self, parent: QWidget) -> QFrame:
        toast = QFrame(parent)
        toast.setObjectName("NotificationToast")
        toast.setFixedWidth(390)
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

    def _show_toast(self, title: str, message: str) -> None:
        toast = self._toast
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

    def _show_help(self) -> None:
        QMessageBox.information(self, t("nav.help"), t("login.forgot_unavailable"))


    def _on_registered(self, email: str) -> None:
        self._show_login()
        self.login_page.prepare(email=email, notice_key="register.submit")

    def _on_authenticated(self, user) -> None:
        self.ctx.sign_in(user)
        self._connect_session_signals()
        self.sidebar.set_user(user)
        self._navigate("dashboard")

    def _logout(self) -> None:
        self.ctx.sign_out()
        self.ctx_session_connected = False
        self._show_login()


    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(theme.stylesheet())
        if hasattr(self, "ctx"):
            self.ctx.preferences.palette = theme.palette_name
            self.ctx.preferences.appearance = theme.appearance
