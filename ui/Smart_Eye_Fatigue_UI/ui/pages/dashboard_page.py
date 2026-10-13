from typing import Callable, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from models.monitoring import FATIGUE_LEVELS, LEVEL_HIGH, LEVEL_LOW, LEVEL_MODERATE, efi_percent
from models.session import ACTION_COMPLETED, ACTION_SKIP, ACTION_SNOOZE, AlertRecord
from services.errors import ServiceError
from ui.components.buttons import Button
from ui.components.cards import Card, Divider, StatCard
from ui.components.charts import EyeStateIcon, LineChart
from ui.components.icons import Icon
from ui.components.page import PageHeader, ScrollPage
from ui.components.text import Text
from ui.context import AppContext
from ui.formatting import clock_text, duration_text, time_of_day_key
from ui.translations.translator import t, translator

LEVEL_TONE = {LEVEL_LOW: "success", LEVEL_MODERATE: "warn", LEVEL_HIGH: "danger"}
ACTION_KEYS = {ACTION_COMPLETED: "alert.action.completed", ACTION_SNOOZE: "alert.action.snoozed", ACTION_SKIP: "alert.action.skipped"}
ALERT_KEYS = {"20-20-20": "alert.type.20_20_20", "Fatigue": "alert.type.fatigue"}


class StatusOption(Card):
    def __init__(self, level: str, parent=None):
        super().__init__(parent=parent)
        self.level = level
        self.setMinimumHeight(74)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 16, 10)
        layout.setSpacing(14)
        layout.addWidget(EyeStateIcon(level))
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(Text(f"level.{level}.title", role="body_strong", tone=LEVEL_TONE[level]))
        text.addWidget(Text(f"level.{level}.hint", role="small", wrap=True))
        layout.addLayout(text, 1)
        self._marker = Icon("chevron-right", "text_faint", 16)
        layout.addWidget(self._marker)

    def set_active(self, active: bool) -> None:
        self.set_tone(LEVEL_TONE[self.level] if active else None)
        self._marker.set_icon("check" if active else "chevron-right", LEVEL_TONE[self.level] if active else "text_faint")


class CheckInOption(Card):
    clicked = pyqtSignal(str)

    def __init__(self, key: str, level: str, parent=None):
        super().__init__(parent=parent)
        self.key = key
        self.level = level
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(74)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 16, 10)
        layout.setSpacing(14)
        layout.addWidget(EyeStateIcon(level))
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(Text(f"checkin.{key}.title", role="body_strong", tone=LEVEL_TONE[level]))
        text.addWidget(Text(f"checkin.{key}.body", role="small", wrap=True))
        layout.addLayout(text, 1)

    def set_active(self, active: bool) -> None:
        self.set_tone(LEVEL_TONE[self.level] if active else None)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)


class DashboardPage(ScrollPage):
    def __init__(self, ctx: AppContext, navigate: Callable[[str], None], parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self._navigate = navigate
        self._last_level: Optional[str] = None
        self._alert_rows: list[QWidget] = []
        self._trend_efi: list[float] = []
        self._trend_blinks: list[float] = []
        self._trend_labels: list[str] = []

        self.toggle = Button("dash.start", "primary", icon="play")
        self.toggle.clicked.connect(self._toggle_monitoring)
        self.demo_badge = Text("dash.demo_badge", role="small_strong", tone="warn")
        action = QWidget()
        action_layout = QVBoxLayout(action)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(8)
        action_layout.addWidget(self.toggle)
        action_layout.addWidget(self.demo_badge, 0, Qt.AlignHCenter)
        self.header = PageHeader("dash.eyebrow", "app.name", "dash.subtitle", action)
        self.body.addWidget(self.header)

        self.error = Text(role="small_strong", tone="danger", wrap=True, text="")
        self.error.hide()
        self.body.addWidget(self.error)

        self.banner = Card(tone="warn")
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(22, 16, 22, 16)
        banner_layout.setSpacing(16)
        banner_layout.addWidget(Icon("bell", "warn", 22))
        self.banner_text = Text(role="body_strong", wrap=True, text="")
        banner_layout.addWidget(self.banner_text, 1)
        banner_button = Button("dash.banner_action", "primary", icon="break")
        banner_button.clicked.connect(lambda: self._navigate("break"))
        banner_layout.addWidget(banner_button)
        self.banner.hide()
        self.body.addWidget(self.banner)

        self.session_card = StatCard("dash.card.session")
        self.fatigue_card = StatCard("dash.card.fatigue")
        self.blink_card = StatCard("dash.card.blink")
        self.break_card = StatCard("dash.card.break")
        self.body.addLayout(self._row(self.session_card, self.fatigue_card, self.blink_card, self.break_card))

        self.body.addWidget(self._build_status_panel())
        self.body.addWidget(self._build_checkin_card())

        self.score_card = StatCard("dash.signal.score")
        self.eye_card = StatCard("dash.signal.eye")
        self.ear_card = StatCard("dash.signal.ear")
        self.blinks_card = StatCard("dash.signal.blinks")
        self.body.addLayout(self._row(self.score_card, self.eye_card, self.ear_card, self.blinks_card))
        self.body.addWidget(self._build_analytics_card())
        self.body.addWidget(self._build_alerts_card())
        self.body.addStretch(1)

        ctx.user_changed.connect(self._refresh_header)
        translator.language_changed.connect(lambda *_: self.refresh())

    @staticmethod
    def _row(*cards: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(18)
        for card in cards:
            row.addWidget(card, 1)
        return row

    def _build_status_panel(self) -> Card:
        panel = Card()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(28, 26, 28, 26)
        layout.setSpacing(18)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(6)
        titles.addWidget(Text("dash.status.eyebrow", role="eyebrow"))
        titles.addWidget(Text("dash.status.title", role="heading"))
        head.addLayout(titles, 1)
        self.state_pill = Text(role="small_strong", tone="text_muted", text="")
        head.addWidget(self.state_pill, 0, Qt.AlignTop)
        layout.addLayout(head)

        options = QHBoxLayout()
        options.setSpacing(16)
        self.options = {level: StatusOption(level) for level in FATIGUE_LEVELS}
        for option in self.options.values():
            options.addWidget(option, 1)
        layout.addLayout(options)

        self.selected = Card(tone="warn")
        selected_layout = QHBoxLayout(self.selected)
        selected_layout.setContentsMargins(24, 18, 24, 18)
        selected_text = QVBoxLayout()
        selected_text.setSpacing(4)
        self.selected_eyebrow = Text("dash.status.selected", role="eyebrow", tone="warn")
        self.selected_title = Text(role="subheading", text="")
        self.selected_hint = Text(role="small", wrap=True, text="")
        for widget in (self.selected_eyebrow, self.selected_title, self.selected_hint):
            selected_text.addWidget(widget)
        selected_layout.addLayout(selected_text, 1)
        reports = Button("dash.status.reports", "outline", icon="reports")
        reports.clicked.connect(lambda: self._navigate("reports"))
        selected_layout.addWidget(reports)
        layout.addWidget(self.selected)
        return panel

    def _build_checkin_card(self) -> Card:
        card = Card()
        layout = QHBoxLayout(card)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(24)
        titles = QVBoxLayout()
        titles.setSpacing(6)
        titles.addWidget(Text("dash.checkin.eyebrow", role="eyebrow"))
        titles.addWidget(Text("dash.checkin.title", role="heading", wrap=True))
        titles.addWidget(Text("dash.checkin.subtitle", role="small", wrap=True))
        titles.addStretch(1)
        holder = QWidget()
        holder.setLayout(titles)
        holder.setMaximumWidth(330)
        layout.addWidget(holder, 1)
        self.checkin_options = {}
        for key, level in (("comfortable", LEVEL_LOW), ("tired", LEVEL_MODERATE), ("strained", LEVEL_HIGH)):
            option = CheckInOption(key, level)
            option.clicked.connect(self._select_checkin)
            self.checkin_options[key] = option
            layout.addWidget(option, 1)
        return card

    def _select_checkin(self, key: str) -> None:
        for option_key, option in self.checkin_options.items():
            option.set_active(option_key == key)

    def _build_analytics_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        layout.addWidget(Text("dash.analytics.title", role="heading"))
        layout.addWidget(Text("dash.analytics.subtitle", role="small", wrap=True))
        charts = QHBoxLayout()
        charts.setSpacing(18)
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(Text("dash.analytics.fatigue", role="body_strong"))
        self.fatigue_chart = LineChart("danger")
        left.addWidget(self.fatigue_chart)
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(Text("dash.analytics.blinks", role="body_strong"))
        self.blink_chart = LineChart("accent")
        right.addWidget(self.blink_chart)
        charts.addLayout(left, 1)
        charts.addLayout(right, 1)
        layout.addLayout(charts)
        return card

    def _build_alerts_card(self) -> Card:
        card = Card()
        self._alerts_layout = QVBoxLayout(card)
        self._alerts_layout.setContentsMargins(28, 24, 28, 24)
        self._alerts_layout.setSpacing(14)
        self._alerts_layout.addWidget(Text("dash.alerts.title", role="heading"))
        return card

    def on_show(self) -> None:
        self._load_last_level()
        self._refresh_header()
        self.refresh()
        self.refresh_alerts()

    def _load_last_level(self) -> None:
        try:
            history = self._ctx.reports.history(self._ctx.user.id)
        except ServiceError:
            self._last_level = None
            return
        finished = [record for record in history if record.fatigue_level]
        self._last_level = finished[0].fatigue_level if finished else None

    def _refresh_header(self, *_args) -> None:
        if self._ctx.user is None:
            return
        self.header.title.set_key(time_of_day_key(), name=self._ctx.user.name)

    def _toggle_monitoring(self) -> None:
        controller = self._ctx.session
        if controller.service.active:
            controller.stop()
            self._load_last_level()
        else:
            self._show_error(None)
            settings = self._ctx.settings
            controller.start(
                settings.ear_threshold,
                settings.reminder_interval,
                brightness_alerts=self._ctx.preferences.brightness_alerts(self._ctx.user.id),
            )

    def show_failure(self, key: str) -> None:
        self._show_error(key)

    def _show_error(self, key: Optional[str]) -> None:
        if key is None:
            self.error.hide()
            return
        self.error.set_key(key)
        self.error.show()

    def refresh(self) -> None:
        if self._ctx.session is None:
            return
        service = self._ctx.session.service
        snapshot = service.latest
        active = service.active
        interval = self._ctx.settings.reminder_interval

        self.toggle.bind("dash.stop" if active else "dash.start")
        self.toggle.set_variant("secondary" if active else "primary")
        self.toggle.set_icon_name("stop" if active else "play")
        self.demo_badge.setVisible(service.is_demo)

        self._refresh_cards(service, snapshot, active, interval)
        self._refresh_trends(snapshot)
        self._refresh_status(snapshot, active)
        self._refresh_banner(service.pending_alert)

    def _refresh_cards(self, service, snapshot, active: bool, interval: int) -> None:
        if active:
            self.session_card.set_value(duration_text(service.elapsed_seconds()))
            self.session_card.set_caption("dash.card.session.caption_active")
            remaining = service.seconds_until_break()
            self.break_card.set_value(clock_text(remaining), "warn")
            self.break_card.set_caption("dash.card.break.caption_active", minutes=((remaining or 0) + 59) // 60)
        else:
            self.session_card.set_value("—")
            self.session_card.set_caption("dash.card.session.caption_idle")
            self.break_card.set_value("—")
            self.break_card.set_caption("dash.card.break.caption_idle", minutes=interval)

        rate = snapshot.blink_rate_per_min if snapshot else None
        self.blink_card.set_value("—" if rate is None else f"{rate:.1f} / {t('unit.min')}", "accent" if rate is not None else None)
        self.blink_card.set_caption("dash.card.blink.caption")

        level = snapshot.fatigue_level if snapshot else None
        if level:
            self.fatigue_card.set_value(t(f"level.{level}.title"), LEVEL_TONE[level])
            self.fatigue_card.set_caption(f"level.{level}.hint")
        elif not active and self._last_level:
            self.fatigue_card.set_value("—")
            self.fatigue_card.set_caption("dash.card.fatigue.last", level=t(f"level.{self._last_level}.title"))
        else:
            self.fatigue_card.set_value("—")
            self.fatigue_card.set_caption("dash.card.fatigue.idle")

        efi = snapshot.efi if snapshot else None
        self.score_card.set_value("—" if efi is None else f"{efi_percent(efi)} / 100", LEVEL_TONE.get(level or ""))
        self.score_card.set_caption("dash.signal.score.caption")
        closed = snapshot.eye_closed if snapshot else None
        self.eye_card.set_value("—" if closed is None else t("eye.closed" if closed else "eye.open"), None if closed is None else ("warn" if closed else "success"))
        self.eye_card.set_caption("dash.signal.eye.caption")
        ear = snapshot.ear if snapshot else None
        self.ear_card.set_value("—" if ear is None else f"{ear:.2f}")
        self.ear_card.set_caption("dash.signal.ear.caption")
        blinks = snapshot.blink_count if snapshot else None
        self.blinks_card.set_value("—" if blinks is None else str(blinks))
        self.blinks_card.set_caption("dash.signal.blinks.caption")

    def _refresh_trends(self, snapshot) -> None:
        if snapshot is not None:
            efi = max(0.0, min(float(snapshot.efi or 0.0), 1.0)) * 100.0
            blink = float(snapshot.blink_rate_per_min or 0.0)
            self._trend_efi.append(efi)
            self._trend_blinks.append(blink)
            self._trend_labels.append(snapshot.timestamp.strftime("%H:%M:%S"))
            self._trend_efi = self._trend_efi[-24:]
            self._trend_blinks = self._trend_blinks[-24:]
            self._trend_labels = self._trend_labels[-24:]
        self.fatigue_chart.set_data(self._trend_efi, self._trend_labels, (0, 100))
        self.blink_chart.set_data(self._trend_blinks, self._trend_labels, (0, 40))

    def _refresh_status(self, snapshot, active: bool) -> None:
        level = snapshot.fatigue_level if snapshot else None
        for option_level, option in self.options.items():
            option.set_active(option_level == level)

        if not active:
            pill_key, tone = "dash.pill.idle", "text_muted"
        elif self._ctx.session.service.is_demo:
            pill_key, tone = "dash.pill.demo", "warn"
        else:
            pill_key, tone = "dash.pill.live", "accent"
        self.state_pill.set_key(pill_key)
        self.state_pill.set_tone(tone)

        if level:
            self.selected.set_tone(LEVEL_TONE[level])
            self.selected_eyebrow.set_tone(LEVEL_TONE[level])
            self.selected_title.set_key(f"level.{level}.title")
            self.selected_hint.set_key(f"level.{level}.hint")
        else:
            self.selected.set_tone(None)
            self.selected_eyebrow.set_tone("text_muted")
            self.selected_title.set_key("dash.status.none_title")
            self.selected_hint.set_key("dash.status.none_hint")

    def _refresh_banner(self, alert_type: Optional[str]) -> None:
        if alert_type is None:
            self.banner.hide()
            return
        self.banner_text.set_key("banner.fatigue" if alert_type == "Fatigue" else "banner.scheduled")
        self.banner.show()

    def refresh_alerts(self) -> None:
        for row in self._alert_rows:
            self._alerts_layout.removeWidget(row)
            row.deleteLater()
        self._alert_rows = []
        try:
            alerts = self._ctx.session.service.recent_alerts()
        except ServiceError as exc:
            self._show_error(exc.code)
            alerts = []
        if not alerts:
            row = Text("dash.alerts.empty", role="body")
            self._alerts_layout.addWidget(row)
            self._alert_rows.append(row)
            return
        for index, alert in enumerate(alerts):
            if index:
                divider = Divider()
                self._alerts_layout.addWidget(divider)
                self._alert_rows.append(divider)
            row = self._alert_row(alert)
            self._alerts_layout.addWidget(row)
            self._alert_rows.append(row)

    @staticmethod
    def _alert_row(alert: AlertRecord) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(16)
        layout.addWidget(Text(role="mono_small", text=alert.timestamp.strftime("%H:%M")))
        layout.addWidget(Text(ALERT_KEYS[alert.alert_type], role="body_strong"), 1)
        layout.addWidget(Text(ACTION_KEYS[alert.user_action], role="small_strong", tone="accent"))
        return row
