from typing import Optional

from PyQt5.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)

from database.db import DB_PATH
from services import autostart
from services.errors import ServiceError
from services.env import save_env_values
from services.email_service import EmailConfigError, EmailService
from services.preferences import BREAK_MINUTES_RANGE
from services.settings_service import EAR_THRESHOLD_RANGE, NOTIFICATION_MODES, REMINDER_INTERVAL_RANGE
from ui.components.buttons import Button
from ui.components.cards import Card, Divider
from ui.components.icons import Icon
from ui.components.inputs import Toggle
from ui.components.page import PageHeader, ScrollPage
from ui.components.text import Text
from ui.context import AppContext
from ui.styles.theme import THEME_NAMES, theme
from ui.styles.typography import TEXT_SCALE_PERCENT_RANGE, TEXT_SCALE_PERCENT_STEP, font_for, scale_signals, set_text_scale, text_scale
from ui.translations.translator import LANGUAGE_NAMES, t, translator

TABS = (
    ("account", "settings.tab.account"),
    ("appearance", "settings.tab.appearance"),
    ("language", "settings.tab.language"),
    ("monitoring", "settings.tab.monitoring"),
    ("notifications", "settings.tab.notifications"),
    ("privacy", "settings.tab.privacy"),
)
MODE_KEYS = {"Full Screen": "notify.mode.full_screen", "Banner": "notify.mode.banner"}



class _AutoHeightStack(QWidget):
    """Shows one settings page at a time and is exactly as tall as that page.

    A QStackedWidget is as tall as its TALLEST page (its layout also answers height-for-width with the
    maximum over all pages), which left a huge empty area under the short tabs. Here the pages that are not
    shown are simply hidden, and Qt layouts ignore hidden widgets."""

    currentChanged = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages = []
        self._index = -1
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)

    def addWidget(self, page) -> int:
        self._pages.append(page)
        self._layout.addWidget(page)
        page.setVisible(len(self._pages) == 1)
        if len(self._pages) == 1:
            self._index = 0
        return len(self._pages) - 1

    def count(self) -> int:
        return len(self._pages)

    def widget(self, index: int):
        return self._pages[index]

    def currentIndex(self) -> int:
        return self._index

    def currentWidget(self):
        return self._pages[self._index] if 0 <= self._index < len(self._pages) else None

    def setCurrentIndex(self, index: int) -> None:
        if index == self._index or not 0 <= index < len(self._pages):
            return
        if self._index >= 0:
            self._pages[self._index].setVisible(False)
        self._index = index
        self._pages[index].setVisible(True)
        self.updateGeometry()
        self.currentChanged.emit(index)


class SettingsPage(ScrollPage):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self._tab_buttons: dict[str, Button] = {}
        self._tab_index: dict[str, int] = {}

        self.body.addWidget(PageHeader("settings.eyebrow", "settings.title", "settings.subtitle"))
        if getattr(ctx, "weekly", None) is not None:
            ctx.weekly.finished.connect(self._on_weekly_finished)
            ctx.weekly.csv_created.connect(lambda path: self._notify("success", t("event.csv_created.title"), t("event.csv_created.body", path=path)))

        row = QHBoxLayout()
        row.setSpacing(14)
        tabs = QVBoxLayout()
        tabs.setSpacing(6)
        for key, label_key in TABS:
            button = Button(label_key, "tab")
            button.clicked.connect(lambda _checked=False, k=key: self._select_tab(k))
            self._tab_buttons[key] = button
            tabs.addWidget(button)
        tabs.addStretch(1)
        tab_holder = QWidget()
        tab_holder.setFixedWidth(150)
        tab_holder.setLayout(tabs)
        self._tab_holder = tab_holder
        row.addWidget(tab_holder, 0, Qt.AlignTop)

        card = Card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 20)
        self.stack = _AutoHeightStack()
        card_layout.addWidget(self.stack)
        row.addWidget(card, 1, Qt.AlignTop)
        self.body.addLayout(row)
        self.body.addSpacing(18)
        self.body.addStretch(1)

        for key, builder in (
            ("account", self._build_account),
            ("appearance", self._build_appearance),
            ("language", self._build_language),
            ("monitoring", self._build_monitoring),
            ("notifications", self._build_notifications),
            ("privacy", self._build_privacy),
        ):
            self._tab_index[key] = self.stack.addWidget(builder())
        self._select_tab("account")

        theme.changed.connect(self._sync_options)
        scale_signals.changed.connect(self._update_tab_width)
        translator.language_changed.connect(self._on_language_changed)
        ctx.user_changed.connect(self._load_values)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = event.size().width()
        if hasattr(self, "stack"):
            holder = self.stack.parentWidget()
            card_layout = holder.layout() if holder is not None else None
            if card_layout is not None:
                pad = 12 if width < 900 else 18
                card_layout.setContentsMargins(pad, pad, pad, pad)
            self._page_width = width
            self._update_tab_width()

    def _update_tab_width(self) -> None:
        base = 118 if getattr(self, "_page_width", 1000) < 760 else 150
        self._tab_holder.setFixedWidth(round(base * max(1.0, text_scale())))

    def _select_tab(self, key: str) -> None:
        self.stack.setCurrentIndex(self._tab_index[key])
        for tab_key, button in self._tab_buttons.items():
            button.setProperty("active", tab_key == key)
            button.style().unpolish(button)
            button.style().polish(button)

    def on_show(self) -> None:
        self._load_values()

    @staticmethod
    def _panel(title_key: str, description_key: str) -> tuple[QWidget, QVBoxLayout]:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(Text(title_key, role="heading"))
        layout.addWidget(Text(description_key, role="small", wrap=True))
        layout.addSpacing(6)
        return panel, layout

    @staticmethod
    def _setting_row(label_key: str, hint_key: str, control: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(24)
        text = QVBoxLayout()
        text.setSpacing(4)
        text.addWidget(Text(label_key, role="body_strong"))
        text.addWidget(Text(hint_key, role="small", wrap=True))
        row.addLayout(text, 1)
        row.addWidget(control, 0, Qt.AlignVCenter)
        return row

    def _status_label(self) -> Text:
        status = Text(role="small_strong", tone="success", wrap=True, text="")
        status.hide()
        return status

    @staticmethod
    def _flash(status: Text, key: Optional[str], tone: str = "success") -> None:
        if key is None:
            status.hide()
            return
        status.set_tone(tone)
        status.set_key(key)
        status.show()

    def _build_account(self) -> QWidget:
        panel, layout = self._panel("settings.account.title", "settings.account.description")
        head = panel.layout().itemAt(0).widget()
        avatar = QFrame()
        avatar.setObjectName("AvatarLight")
        avatar.setFixedSize(44, 34)
        avatar_layout = QVBoxLayout(avatar)
        avatar_layout.setContentsMargins(0, 0, 0, 0)
        self.avatar_text = Text(role="small_strong", tone="accent", text="")
        avatar_layout.addWidget(self.avatar_text, 0, Qt.AlignCenter)
        head_row = QHBoxLayout()
        head_row.addWidget(head, 1)
        head_row.addWidget(avatar)
        layout.insertLayout(0, head_row)

        self.name_edit = QLineEdit()
        self.name_edit.setProperty("plain", True)
        self.name_edit.setFont(font_for("body"))
        self.name_edit.returnPressed.connect(self._save_name)
        save = Button("settings.save", "secondary")
        save.clicked.connect(self._save_name)
        name_text = QVBoxLayout()
        name_text.setSpacing(4)
        name_text.addWidget(Text("settings.account.name", role="body_strong"))
        name_text.addWidget(self.name_edit)
        name_row = QHBoxLayout()
        name_row.setSpacing(24)
        name_row.addLayout(name_text, 1)
        name_row.addWidget(save, 0, Qt.AlignVCenter)
        layout.addLayout(name_row)
        layout.addWidget(Divider())

        self.email_label = Text(role="small", text="")
        email_text = QVBoxLayout()
        email_text.setSpacing(4)
        email_text.addWidget(Text("settings.account.email", role="body_strong"))
        email_text.addWidget(self.email_label)
        email_row = QHBoxLayout()
        email_row.addLayout(email_text, 1)
        email_row.addWidget(Icon("shield-check", "accent", 20))
        layout.addLayout(email_row)
        self.account_status = self._status_label()
        layout.addWidget(self.account_status)
        layout.addStretch(1)

        layout.addWidget(Divider())
        layout.addWidget(Text("settings.password.title", role="body_strong"))
        self.current_password = QLineEdit()
        self.new_password = QLineEdit()
        self.confirm_password = QLineEdit()
        for field, hint in ((self.current_password, "settings.password.current"), (self.new_password, "settings.password.new"),
                            (self.confirm_password, "settings.password.confirm")):
            field.setObjectName("FormInput")
            field.setEchoMode(QLineEdit.Password)
            field.setPlaceholderText(t(hint))
            field.setLayoutDirection(Qt.LeftToRight)
            layout.addWidget(field)
        self.password_status = self._status_label()
        layout.addWidget(self.password_status)
        update_password = Button("settings.password.update", "secondary")
        update_password.clicked.connect(self._change_password)
        layout.addWidget(update_password, 0, Qt.AlignLeading)
        return panel

    def _option_button(self, label_key: str, icon: str, on_click) -> Button:
        button = Button(label_key, "option", icon=icon)
        button.clicked.connect(on_click)
        return button

    def _build_appearance(self) -> QWidget:
        panel, layout = self._panel("settings.appearance.title", "settings.appearance.description")

        layout.addWidget(Text("settings.appearance.mode_title", role="body_strong"))
        self.appearance_buttons = {
            "light": self._option_button("settings.appearance.light", "sun", lambda: theme.set_appearance("light")),
            "dark": self._option_button("settings.appearance.dark", "moon", lambda: theme.set_appearance("dark")),
        }
        mode_row = QHBoxLayout()
        mode_row.setSpacing(10)
        for button in self.appearance_buttons.values():
            mode_row.addWidget(button, 1)
        layout.addLayout(mode_row)
        layout.addSpacing(14)
        layout.addWidget(Text("settings.appearance.text_title", role="body_strong"))
        low, high = TEXT_SCALE_PERCENT_RANGE
        self.text_size_slider = QSlider(Qt.Horizontal)
        self.text_size_slider.setObjectName("TextSizeSlider")
        self.text_size_slider.setLayoutDirection(Qt.LeftToRight)  # small on the left, large on the right, in both languages
        self.text_size_slider.setRange(low, high)
        self.text_size_slider.setSingleStep(TEXT_SCALE_PERCENT_STEP)
        self.text_size_slider.setPageStep(TEXT_SCALE_PERCENT_STEP)
        self.text_size_slider.setTickPosition(QSlider.NoTicks)
        self.text_size_slider.setValue(round(text_scale() * 100))
        self.text_size_slider.valueChanged.connect(self._on_text_slider_moved)
        self.text_size_value = Text(role="small_strong", tone="accent", text=f"{self.text_size_slider.value()}%")
        self.text_size_value.setMinimumWidth(48)
        self.text_size_value.setAlignment(Qt.AlignCenter)
        reset_button = Button("settings.appearance.text_default", "secondary")
        reset_button.clicked.connect(lambda: self.text_size_slider.setValue(100))
        small_a = Text(role="small", tone="text_muted", text="A")
        large_a = Text(role="heading", tone="text_muted", text="A")
        slider_box = QWidget()
        slider_box.setLayoutDirection(Qt.LeftToRight)
        slider_row = QHBoxLayout(slider_box)
        slider_row.setContentsMargins(0, 0, 0, 0)
        slider_row.setSpacing(12)
        slider_row.addWidget(small_a)
        slider_row.addWidget(self.text_size_slider, 1)
        slider_row.addWidget(large_a)
        slider_row.addWidget(self.text_size_value)
        layout.addWidget(slider_box)
        layout.addWidget(reset_button, 0, Qt.AlignLeading)
        # Apply the new size shortly after the slider settles, so dragging stays smooth
        # (changing the size restyles the whole app) while the app still follows the handle live.
        self._text_scale_timer = QTimer(self)
        self._text_scale_timer.setSingleShot(True)
        self._text_scale_timer.setInterval(30)
        self._text_scale_timer.timeout.connect(self._apply_text_slider)
        layout.addWidget(Text("settings.appearance.text_hint", role="small", wrap=True))
        layout.addSpacing(14)
        layout.addWidget(Text("settings.appearance.colors_title", role="body_strong"))
        self.theme_buttons = {
            "ocean": self._option_button("settings.theme.ocean", "sun", lambda: theme.set_palette("ocean")),
            "sage": self._option_button("settings.theme.sage", "sun", lambda: theme.set_palette("sage")),
            "lavender": self._option_button("settings.theme.lavender", "sun", lambda: theme.set_palette("lavender")),
            "rose": self._option_button("settings.theme.rose", "sun", lambda: theme.set_palette("rose")),
            "sand": self._option_button("settings.theme.sand", "sun", lambda: theme.set_palette("sand")),
        }
        for name, button in self.theme_buttons.items():
            button.setProperty("palette_key", name)
            layout.addWidget(button)
        layout.addWidget(Text("settings.appearance.palette_hint", role="small", wrap=True))
        layout.addStretch(1)
        return panel


    def _build_language(self) -> QWidget:
        panel, layout = self._panel("settings.language.title", "settings.language.description")
        self.language_buttons = {}
        for code, name in LANGUAGE_NAMES.items():
            button = self._option_button("", "help", lambda _checked=False, c=code: translator.set_language(c))
            button.set_icon_name(None)
            button.setText(name)
            self.language_buttons[code] = button
            layout.addWidget(button)
        layout.addStretch(1)
        return panel

    def _build_monitoring(self) -> QWidget:
        panel, layout = self._panel("settings.monitoring.title", "settings.monitoring.description")
        self.ear_spin = QDoubleSpinBox()
        self.ear_spin.setRange(*EAR_THRESHOLD_RANGE)
        self.ear_spin.setSingleStep(0.01)
        self.ear_spin.setDecimals(2)
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(*REMINDER_INTERVAL_RANGE)
        self.break_spin = QSpinBox()
        self.brightness_toggle = Toggle()
        self.break_spin.setRange(*BREAK_MINUTES_RANGE)
        for spin in (self.ear_spin, self.interval_spin, self.break_spin):
            spin.setFixedWidth(130)
            spin.setAlignment(Qt.AlignCenter)
            spin.setButtonSymbols(QSpinBox.NoButtons)
        layout.addLayout(self._setting_row("settings.monitoring.ear", "settings.monitoring.ear_hint", self.ear_spin))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.monitoring.interval", "settings.monitoring.interval_hint", self.interval_spin))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.monitoring.break", "settings.monitoring.break_hint", self.break_spin))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.monitoring.brightness", "settings.monitoring.brightness_hint", self.brightness_toggle))
        self.background_toggle = Toggle()
        self.automonitor_toggle = Toggle()
        self.autostart_toggle = Toggle()
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.monitoring.background", "settings.monitoring.background_hint", self.background_toggle))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.monitoring.automonitor", "settings.monitoring.automonitor_hint", self.automonitor_toggle))
        if autostart.supported():
            layout.addWidget(Divider())
            layout.addLayout(self._setting_row("settings.monitoring.autostart", "settings.monitoring.autostart_hint", self.autostart_toggle))
        self.monitoring_status = self._status_label()
        layout.addWidget(self.monitoring_status)
        save = Button("settings.save", "primary")
        save.clicked.connect(self._save_monitoring)
        layout.addWidget(save, 0, Qt.AlignLeading)
        layout.addStretch(1)
        return panel

    def _build_notifications(self) -> QWidget:
        panel, layout = self._panel("settings.notifications.title", "settings.notifications.description")
        self.sound_toggle = Toggle()
        self.mode_combo = QComboBox()
        self.email_toggle = Toggle()
        self.mode_combo.setView(QListView())
        self.mode_combo.setMinimumWidth(130)
        for mode in NOTIFICATION_MODES:
            self.mode_combo.addItem(t(MODE_KEYS[mode]), mode)
        layout.addLayout(self._setting_row("settings.notifications.sound", "settings.notifications.sound_hint", self.sound_toggle))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.mode", "settings.notifications.mode_hint", self.mode_combo))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.email", "settings.notifications.email_hint", self.email_toggle))
        self.desktop_toggle = Toggle()
        self.weekly_toggle = Toggle()
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.desktop", "settings.notifications.desktop_hint", self.desktop_toggle))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.weekly", "settings.notifications.weekly_hint", self.weekly_toggle))
        weekly_actions = QHBoxLayout()
        weekly_actions.setSpacing(12)
        self.send_weekly_button = Button("settings.notifications.send_weekly_now", "primary", icon="mail")
        self.send_weekly_button.clicked.connect(self._send_weekly_now)
        self.pdf_button = Button("settings.notifications.create_pdf", "secondary", icon="reports")
        self.pdf_button.clicked.connect(self._create_pdf_now)
        weekly_actions.addWidget(self.send_weekly_button)
        weekly_actions.addWidget(self.pdf_button)
        weekly_actions.addStretch(1)
        layout.addLayout(weekly_actions)
        advanced = QVBoxLayout()
        advanced.setSpacing(8)
        advanced.addWidget(Text("smtp.title", role="subheading"))
        advanced.addWidget(Text("smtp.hint", role="small", wrap=True))
        self.smtp_host = QLineEdit("smtp.gmail.com")
        self.smtp_port = QLineEdit("587")
        self.smtp_username = QLineEdit()
        self.smtp_password = QLineEdit()
        self.smtp_password.setEchoMode(QLineEdit.Password)
        self.smtp_from = QLineEdit()
        self.smtp_recipient = QLineEdit()
        placeholders = ("smtp.gmail.com", "587", "name@gmail.com", "xxxx xxxx xxxx xxxx", "name@gmail.com", "")
        for field, hint in zip((self.smtp_host, self.smtp_port, self.smtp_username, self.smtp_password, self.smtp_from, self.smtp_recipient), placeholders):
            field.setObjectName("SmtpInput")
            field.setLayoutDirection(Qt.LeftToRight)
            field.setPlaceholderText(hint)
        self._add_mail_field(advanced, "smtp.host", self.smtp_host)
        self._add_mail_field(advanced, "smtp.port", self.smtp_port)
        self._add_mail_field(advanced, "smtp.user", self.smtp_username)
        self._add_mail_field(advanced, "smtp.password", self.smtp_password)
        self._add_mail_field(advanced, "smtp.from", self.smtp_from)
        self._add_mail_field(advanced, "smtp.recipient", self.smtp_recipient)
        mail_actions = QHBoxLayout()
        save_mail = Button("smtp.save", "secondary")
        save_mail.clicked.connect(self._save_email_settings)
        test_mail = Button("smtp.test", "primary", icon="mail")
        test_mail.clicked.connect(self._test_email_settings)
        mail_actions.addWidget(save_mail)
        mail_actions.addWidget(test_mail)
        mail_actions.addStretch(1)
        advanced.addLayout(mail_actions)
        self.smtp_box = QWidget()
        self.smtp_box.setLayout(advanced)
        self.smtp_box.setVisible(False)
        self.email_status = Text(role="small_strong", wrap=True, text="")
        self.email_toggle_button = Button("smtp.advanced_show", "secondary", icon="settings")
        self.email_toggle_button.clicked.connect(self._toggle_email_section)
        layout.addWidget(Divider())
        layout.addWidget(self.email_status)
        layout.addWidget(self.email_toggle_button, 0, Qt.AlignLeading)
        layout.addWidget(self.smtp_box)
        self.notifications_status = self._status_label()
        layout.addWidget(self.notifications_status)
        actions = QHBoxLayout()
        save = Button("settings.save", "primary")
        save.clicked.connect(self._save_notifications)
        test_desktop = Button("notif.test_button", "secondary", icon="bell")
        test_desktop.clicked.connect(self._test_desktop_notification)
        actions.addWidget(save)
        actions.addWidget(test_desktop)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        return panel

    @staticmethod
    def _add_mail_field(layout, label, field):
        row = QVBoxLayout()
        row.setSpacing(4)
        row.addWidget(Text(label, role="small_strong"))
        row.addWidget(field)
        layout.addLayout(row)

    def _change_password(self) -> None:
        user = self._ctx.user
        if user is None:
            return
        try:
            self._ctx.auth.change_password(user.email, self.current_password.text(), self.new_password.text(), self.confirm_password.text())
        except ServiceError as exc:
            self._flash(self.password_status, exc.code, "danger")
            return
        for field in (self.current_password, self.new_password, self.confirm_password):
            field.clear()
        self._flash(self.password_status, "settings.password.done", "success")

    def _export_csv(self) -> None:
        weekly = getattr(self._ctx, "weekly", None)
        if weekly is not None and self._ctx.user is not None:
            weekly.export_csv(self._ctx.user)

    def _toggle_email_section(self) -> None:
        show = not self.smtp_box.isVisible()
        self.smtp_box.setVisible(show)
        self.email_toggle_button.bind("smtp.advanced_hide" if show else "smtp.advanced_show")
        self.stack.updateGeometry()

    def _refresh_email_status(self) -> None:
        import os

        if EmailService.is_configured():
            self.email_status.set_tone("success")
            self.email_status.set_key("smtp.status_ready", sender=os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USERNAME", ""))
        else:
            self.email_status.set_tone(None)
            self.email_status.set_key("smtp.status_missing")

    def _save_email_settings(self, show_message=True):
        values = {
            "SMTP_HOST": self.smtp_host.text().strip(),
            "SMTP_PORT": self.smtp_port.text().strip(),
            "SMTP_USERNAME": self.smtp_username.text().strip(),
            "SMTP_PASSWORD": "".join(self.smtp_password.text().split()),
            "SMTP_FROM": self.smtp_from.text().strip() or self.smtp_username.text().strip(),
            "SMTP_ALERT_TO": self.smtp_recipient.text().strip(),
            "SMTP_USE_TLS": "true",
            "SMTP_USE_SSL": "false",
        }
        title = t("smtp.title_box")
        if not values["SMTP_HOST"] or not values["SMTP_USERNAME"] or not values["SMTP_PASSWORD"]:
            QMessageBox.warning(self, title, t("smtp.fill_required"))
            return False
        try:
            port = int(values["SMTP_PORT"])
            if not 1 <= port <= 65535:
                raise ValueError("SMTP port must be between 1 and 65535.")
            save_env_values(values)
            EmailService.from_environment()
        except (ValueError, OSError, EmailConfigError) as exc:
            QMessageBox.warning(self, title, t("smtp.save_failed", detail=str(exc)))
            return False
        self._refresh_email_status()
        if show_message:
            QMessageBox.information(self, title, t("smtp.saved"))
        return True

    def _test_email_settings(self):
        if not self._save_email_settings(show_message=False):
            return
        user = self._ctx.user
        try:
            EmailService.from_environment().send_test_email(user.email)  # to the signed-in user's own address
        except (EmailConfigError, OSError, RuntimeError, ValueError) as exc:
            self._notify("error", t("smtp.test_failed_title"), t("smtp.test_failed", detail=str(exc)))
            QMessageBox.critical(self, t("smtp.test_failed_title"), t("smtp.test_failed", detail=str(exc)))
        else:
            self._notify("success", t("smtp.title_box"), t("smtp.test_ok", email=user.email))
            QMessageBox.information(self, t("smtp.title_box"), t("smtp.test_ok", email=user.email))

    def _notify(self, kind: str, title: str, message: str) -> None:
        window = self.window()
        if hasattr(window, "notify"):
            window.notify(title, message, kind)

    def _test_desktop_notification(self):
        window = self.window()
        if hasattr(window, "notify"):
            window.notify(t("notif.test_title"), t("notif.test_body"), "info", force_desktop=True)
            QMessageBox.information(self, t("notif.test_title"), t("notif.test_requested"))
        else:
            QMessageBox.warning(self, t("notif.test_title"), t("notif.test_unavailable"))

    def _send_weekly_now(self) -> None:
        weekly = getattr(self._ctx, "weekly", None)
        if weekly is None or self._ctx.user is None or weekly.busy:
            return
        self._flash(self.notifications_status, "weekly.sending", "warn")
        weekly.send(self._ctx.user, manual=True)

    def _create_pdf_now(self) -> None:
        weekly = getattr(self._ctx, "weekly", None)
        if weekly is None or self._ctx.user is None:
            return
        weekly.create_pdf(self._ctx.user)

    def _on_weekly_finished(self, key: str, manual: bool) -> None:
        if manual:
            self._flash(self.notifications_status, key, "success" if key in ("weekly.sent", "weekly.pdf_created") else "danger")

    def _build_privacy(self) -> QWidget:
        panel, layout = self._panel("settings.privacy.title", "settings.privacy.description")
        for body_key in ("settings.privacy.local", "settings.privacy.passwords"):
            row = QHBoxLayout()
            row.setSpacing(14)
            row.addWidget(Icon("shield-check", "accent", 20), 0, Qt.AlignTop)
            row.addWidget(Text(body_key, role="body", wrap=True), 1)
            layout.addLayout(row)
        layout.addWidget(Text("settings.privacy.location", role="body_strong", wrap=True))
        path_label = Text(role="small", wrap=True, text=str(DB_PATH.parent))
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(path_label)
        open_button = Button("settings.privacy.open_folder", "secondary", icon="settings")
        open_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(DB_PATH.parent))))
        export_button = Button("settings.privacy.export", "secondary", icon="reports")
        export_button.clicked.connect(self._export_csv)
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        buttons.addWidget(open_button)
        buttons.addWidget(export_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addStretch(1)
        return panel

    def _load_values(self) -> None:
        user, settings = self._ctx.user, self._ctx.settings
        if user is None or settings is None:
            return
        self.avatar_text.set_plain(user.initials)
        self.name_edit.setText(user.name)
        self.email_label.set_plain(user.email)
        self.ear_spin.setValue(settings.ear_threshold)
        self.interval_spin.setValue(settings.reminder_interval)
        self.break_spin.setValue(self._ctx.break_minutes)
        self.sound_toggle.setChecked(settings.sound_enabled)
        self.mode_combo.setCurrentIndex(max(self.mode_combo.findData(settings.notification_mode), 0))
        self.email_toggle.setChecked(self._ctx.preferences.email_alerts(user.id))
        from services.env import load_env
        import os
        load_env()
        self.smtp_host.setText(os.environ.get("SMTP_HOST", "smtp.gmail.com"))
        self.smtp_port.setText(os.environ.get("SMTP_PORT", "587"))
        self.smtp_username.setText(os.environ.get("SMTP_USERNAME", ""))
        self.smtp_password.setText(os.environ.get("SMTP_PASSWORD", ""))
        self.smtp_from.setText(os.environ.get("SMTP_FROM", ""))
        self.smtp_recipient.setText(os.environ.get("SMTP_ALERT_TO", ""))
        self.brightness_toggle.setChecked(self._ctx.preferences.brightness_alerts(user.id))
        self.desktop_toggle.setChecked(self._ctx.preferences.desktop_notifications(user.id))
        self.weekly_toggle.setChecked(self._ctx.preferences.weekly_report(user.id))
        self.automonitor_toggle.setChecked(self._ctx.preferences.auto_monitor(user.id))
        self._load_device_toggles()
        self._sync_options()

    def _load_device_toggles(self) -> None:
        self._refresh_email_status()
        self.background_toggle.setChecked(self._ctx.preferences.run_in_background)
        self.autostart_toggle.setChecked(autostart.is_enabled())

    def _sync_options(self) -> None:
        if not hasattr(self, "theme_buttons"):
            return
        for mode, button in self.theme_buttons.items():
            self._set_active(button, mode == theme.palette_name)
        for mode, button in self.appearance_buttons.items():
            self._set_active(button, mode == theme.appearance)
        for code, button in self.language_buttons.items():
            self._set_active(button, code == translator.language)
        percent = round(text_scale() * 100)
        if self.text_size_slider.value() != percent:
            self.text_size_slider.blockSignals(True)
            self.text_size_slider.setValue(percent)
            self.text_size_slider.blockSignals(False)
        self.text_size_value.set_plain(f"{percent}%")

    def _on_text_slider_moved(self, percent: int) -> None:
        self.text_size_value.set_plain(f"{percent}%")
        self._text_scale_timer.start()

    def _apply_text_slider(self) -> None:
        value = self.text_size_slider.value() / 100
        self._ctx.preferences.text_scale = value
        set_text_scale(value)

    @staticmethod
    def _set_active(button: Button, active: bool) -> None:
        button.setProperty("active", active)
        button.style().unpolish(button)
        button.style().polish(button)

    def _on_language_changed(self, _language: str) -> None:
        for index, mode in enumerate(NOTIFICATION_MODES):
            self.mode_combo.setItemText(index, t(MODE_KEYS[mode]))
        self._sync_options()

    def _save_name(self) -> None:
        try:
            profile = self._ctx.auth.rename(self._ctx.user.id, self.name_edit.text())
        except ServiceError as exc:
            self._flash(self.account_status, exc.code, "danger")
            return
        self._ctx.update_user(profile)
        self._flash(self.account_status, "settings.saved")

    def _save_monitoring(self) -> None:
        try:
            self._ctx.update_settings(ear_threshold=self.ear_spin.value(), reminder_interval=self.interval_spin.value())
        except ServiceError as exc:
            self._flash(self.monitoring_status, exc.code, "danger")
            return
        self._ctx.preferences.set_break_minutes(self._ctx.user.id, self.break_spin.value())
        self._ctx.preferences.set_brightness_alerts(self._ctx.user.id, self.brightness_toggle.isChecked())
        self._ctx.preferences.set_auto_monitor(self._ctx.user.id, self.automonitor_toggle.isChecked())
        self._ctx.preferences.run_in_background = self.background_toggle.isChecked()
        if autostart.supported():
            autostart.set_enabled(self.autostart_toggle.isChecked())
        self._flash(self.monitoring_status, "settings.saved")

    def _save_notifications(self) -> None:
        try:
            self._ctx.update_settings(
                sound_enabled=self.sound_toggle.isChecked(),
                notification_mode=self.mode_combo.currentData(),
            )
            self._ctx.preferences.set_email_alerts(self._ctx.user.id, self.email_toggle.isChecked())
            self._ctx.preferences.set_desktop_notifications(self._ctx.user.id, self.desktop_toggle.isChecked())
            self._ctx.preferences.set_weekly_report(self._ctx.user.id, self.weekly_toggle.isChecked())
        except ServiceError as exc:
            self._flash(self.notifications_status, exc.code, "danger")
            return
        self._flash(self.notifications_status, "settings.saved")
