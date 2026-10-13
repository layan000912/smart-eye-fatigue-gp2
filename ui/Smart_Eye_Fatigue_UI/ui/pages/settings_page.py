from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from services.errors import ServiceError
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
from ui.styles.typography import font_for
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


class SettingsPage(ScrollPage):
    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self._tab_buttons: dict[str, Button] = {}
        self._tab_index: dict[str, int] = {}

        self.body.addWidget(PageHeader("settings.eyebrow", "settings.title", "settings.subtitle"))

        row = QHBoxLayout()
        row.setSpacing(28)
        tabs = QVBoxLayout()
        tabs.setSpacing(6)
        for key, label_key in TABS:
            button = Button(label_key, "tab")
            button.clicked.connect(lambda _checked=False, k=key: self._select_tab(k))
            self._tab_buttons[key] = button
            tabs.addWidget(button)
        tabs.addStretch(1)
        tab_holder = QWidget()
        tab_holder.setFixedWidth(210)
        tab_holder.setLayout(tabs)
        row.addWidget(tab_holder, 0, Qt.AlignTop)

        card = Card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 28, 30, 30)
        self.stack = QStackedWidget()
        card_layout.addWidget(self.stack)
        row.addWidget(card, 1, Qt.AlignTop)
        self.body.addLayout(row)
        self.body.addSpacing(18)
        self.body.addWidget(self._build_comfort_card())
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
        translator.language_changed.connect(self._on_language_changed)
        ctx.user_changed.connect(self._load_values)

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


    def _build_comfort_card(self) -> QWidget:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(14)
        layout.addWidget(Text("settings.comfort.title", role="heading"))
        layout.addWidget(Text("settings.comfort.description", role="body", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(12)
        for key, icon in (("settings.comfort.focus", "eye"), ("settings.comfort.motion", "settings"), ("settings.comfort.reminders", "bell")):
            row.addWidget(self._option_button(key, icon, lambda: None), 1)
        layout.addLayout(row)
        return card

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
        self.mode_combo.setMinimumWidth(160)
        for mode in NOTIFICATION_MODES:
            self.mode_combo.addItem(t(MODE_KEYS[mode]), mode)
        layout.addLayout(self._setting_row("settings.notifications.sound", "settings.notifications.sound_hint", self.sound_toggle))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.mode", "settings.notifications.mode_hint", self.mode_combo))
        layout.addWidget(Divider())
        layout.addLayout(self._setting_row("settings.notifications.email", "settings.notifications.email_hint", self.email_toggle))
        self.notifications_status = self._status_label()
        layout.addWidget(self.notifications_status)
        save = Button("settings.save", "primary")
        save.clicked.connect(self._save_notifications)
        layout.addWidget(save, 0, Qt.AlignLeading)
        layout.addStretch(1)
        return panel

    def _build_privacy(self) -> QWidget:
        panel, layout = self._panel("settings.privacy.title", "settings.privacy.description")
        for body_key in ("settings.privacy.local", "settings.privacy.passwords"):
            row = QHBoxLayout()
            row.setSpacing(14)
            row.addWidget(Icon("shield-check", "accent", 20), 0, Qt.AlignTop)
            row.addWidget(Text(body_key, role="body", wrap=True), 1)
            layout.addLayout(row)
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
        self.brightness_toggle.setChecked(self._ctx.preferences.brightness_alerts(user.id))
        self._sync_options()

    def _sync_options(self) -> None:
        if not hasattr(self, "theme_buttons"):
            return
        for mode, button in self.theme_buttons.items():
            self._set_active(button, mode == theme.palette_name)
        for mode, button in self.appearance_buttons.items():
            self._set_active(button, mode == theme.appearance)
        for code, button in self.language_buttons.items():
            self._set_active(button, code == translator.language)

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
        self._flash(self.monitoring_status, "settings.saved")

    def _save_notifications(self) -> None:
        try:
            self._ctx.update_settings(
                sound_enabled=self.sound_toggle.isChecked(),
                notification_mode=self.mode_combo.currentData(),
            )
            self._ctx.preferences.set_email_alerts(self._ctx.user.id, self.email_toggle.isChecked())
        except ServiceError as exc:
            self._flash(self.notifications_status, exc.code, "danger")
            return
        self._flash(self.notifications_status, "settings.saved")
