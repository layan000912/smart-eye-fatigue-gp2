from typing import Callable, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QListView, QVBoxLayout, QWidget, QMessageBox, QInputDialog, QFileDialog

from models.monitoring import efi_percent
from models.session import SessionRecord
from services.errors import ServiceError
from services.email_service import EmailConfigError, EmailService
from ui.components.buttons import Button
from ui.components.cards import Card, Divider, StatCard
from ui.components.charts import LineChart
from ui.components.icons import Icon
from ui.components.page import PageHeader, ScrollPage
from ui.components.text import Text
from ui.context import AppContext
from ui.formatting import datetime_text, minutes_text
from ui.pages.dashboard_page import ACTION_KEYS, ALERT_KEYS, LEVEL_TONE
from ui.translations.translator import t, translator
from ui.workers import TaskThread

CHART_SESSION_LIMIT = 12


class ReportPage(ScrollPage):
    def __init__(self, ctx: AppContext, navigate: Callable[[str], None], parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self._navigate = navigate
        self._records: list[SessionRecord] = []
        self._alert_rows: list[QWidget] = []

        self.selector = QComboBox()
        self.selector.setView(QListView())
        self.selector.setMinimumWidth(240)
        self.selector.setCursor(Qt.PointingHandCursor)
        self.selector.currentIndexChanged.connect(self._show_selected)
        header_actions = QWidget()
        header_layout = QHBoxLayout(header_actions)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(10)
        self.download_button = Button("report.download", "primary", icon="reports")
        self.download_button.clicked.connect(self._download_report)
        self.download_button.setEnabled(False)
        header_layout.addWidget(self.download_button)
        self.email_button = Button("report.email", "secondary", icon="mail")
        self.email_button.clicked.connect(self._email_report)
        self.email_button.setEnabled(False)
        header_layout.addWidget(self.email_button)
        self.body.addWidget(PageHeader("report.eyebrow", "report.title", "report.subtitle", header_actions))

        self.error = Text(role="small_strong", tone="danger", wrap=True, text="")
        self.error.hide()
        self.body.addWidget(self.error)

        self.empty = self._build_empty_state()
        self.body.addWidget(self.empty)
        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(28)
        content_layout.addWidget(self._build_summary_card())
        content_layout.addLayout(self._build_charts())
        content_layout.addWidget(self._build_alerts_card())
        self.body.addWidget(self.content)
        self.body.addStretch(1)
        translator.language_changed.connect(lambda *_: self._show_selected())

    def _build_empty_state(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(40, 44, 40, 44)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignHCenter)
        layout.addWidget(Icon("reports", "accent", 34), 0, Qt.AlignHCenter)
        heading = Text("report.empty.title", role="heading")
        heading.setAlignment(Qt.AlignHCenter)
        body = Text("report.empty.body", role="body", wrap=True)
        body.setAlignment(Qt.AlignHCenter)
        layout.addWidget(heading)
        layout.addWidget(body)
        action = Button("report.empty.action", "primary", icon="play")
        action.clicked.connect(lambda: self._navigate("dashboard"))
        layout.addSpacing(8)
        layout.addWidget(action, 0, Qt.AlignHCenter)
        return card

    def _build_summary_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 26, 28, 28)
        layout.setSpacing(20)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(6)
        titles.addWidget(Text("report.summary.title", role="heading"))
        self.when = Text(role="small", text="")
        titles.addWidget(self.when)
        head.addLayout(titles, 1)
        head.addWidget(self.selector, 0, Qt.AlignTop)
        self.score = Text(role="eyebrow", text="")
        head.addWidget(self.score, 0, Qt.AlignTop)
        layout.addLayout(head)

        cards = QHBoxLayout()
        cards.setSpacing(18)
        self.duration_card = StatCard("report.card.duration")
        self.blinks_card = StatCard("report.card.blinks")
        self.breaks_card = StatCard("report.card.breaks")
        self.rate_card = StatCard("report.card.rate")
        for stat in (self.duration_card, self.blinks_card, self.breaks_card, self.rate_card):
            cards.addWidget(stat, 1)
        layout.addLayout(cards)

        details = QHBoxLayout()
        details.setSpacing(28)
        self.level_label = Text(role="body_strong", text="")
        self.ear_label = Text(role="small", text="")
        details.addWidget(self.level_label)
        details.addWidget(self.ear_label)
        details.addStretch(1)
        layout.addLayout(details)
        return card

    def _build_charts(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(24)
        self.fatigue_chart = LineChart("warn")
        self.blink_chart = LineChart("teal")
        row.addWidget(self._chart_card("report.chart.fatigue", "report.chart.fatigue_hint", "flag", "warn", self.fatigue_chart), 3)
        row.addWidget(self._chart_card("report.chart.blink", "report.chart.blink_hint", "activity", "accent", self.blink_chart), 2)
        return row

    @staticmethod
    def _chart_card(title_key: str, hint_key: str, icon: str, token: str, chart: LineChart) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(6)
        titles.addWidget(Text(title_key, role="heading"))
        titles.addWidget(Text(hint_key, role="small"))
        head.addLayout(titles, 1)
        head.addWidget(Icon(icon, token, 20), 0, Qt.AlignTop)
        layout.addLayout(head)
        layout.addWidget(chart, 1)
        return card

    def _build_alerts_card(self) -> Card:
        card = Card()
        self._alerts_layout = QVBoxLayout(card)
        self._alerts_layout.setContentsMargins(28, 24, 28, 24)
        self._alerts_layout.setSpacing(14)
        self._alerts_layout.addWidget(Text("report.alerts.title", role="heading"))
        return card

    def on_show(self) -> None:
        try:
            self._records = self._ctx.reports.history(self._ctx.user.id)
            self.error.hide()
        except ServiceError as exc:
            self._records = []
            self.error.set_key(exc.code)
            self.error.show()
        self.selector.blockSignals(True)
        self.selector.clear()
        for record in self._records:
            self.selector.addItem(datetime_text(record.started_at, "d MMM yyyy · HH:mm"), record.id)
        self.selector.blockSignals(False)
        self._show_selected()

    def _selected_record(self) -> Optional[SessionRecord]:
        index = self.selector.currentIndex()
        return self._records[index] if 0 <= index < len(self._records) else None

    def _show_selected(self) -> None:
        record = self._selected_record()
        has_data = record is not None
        self.empty.setVisible(not has_data)
        self.content.setVisible(has_data)
        self.selector.setVisible(has_data)
        self.email_button.setVisible(has_data)
        self.download_button.setVisible(has_data)
        self.download_button.setEnabled(has_data)
        self.email_button.setEnabled(has_data)
        if record is None:
            return
        self._show_summary(record)
        self._show_charts()
        self._show_alerts(record)

    def _download_report(self) -> None:
        record = self._selected_record()
        if record is None or self._ctx.user is None:
            return
        suggested = f"smart-eye-report-{record.started_at:%Y%m%d-%H%M}.txt"
        path, _ = QFileDialog.getSaveFileName(self, t("report.download_title"), suggested, "Text (*.txt)")
        if not path:
            return
        end = f"{record.ended_at:%H:%M}" if record.ended_at else t("report.in_progress")
        lines = [
            "Smart Eye Fatigue - session report",
            f"User: {self._ctx.user.name}",
            f"Session: {record.started_at:%Y-%m-%d %H:%M} - {end}",
            f"Average EFI: {'-' if record.average_efi is None else efi_percent(record.average_efi)} / 100",
            f"Duration (min): {record.duration_minutes}",
            f"Blinks: {record.total_blinks}",
            f"Blink rate (per min): {'-' if record.blink_rate is None else format(record.blink_rate, '.1f')}",
            f"Breaks taken: {record.breaks_taken}",
            f"Fatigue level: {record.fatigue_level or '-'}",
            f"Average EAR: {'-' if record.average_ear is None else format(record.average_ear, '.2f')}",
            "Alerts:",
        ]
        lines += [f"  {a.timestamp:%H:%M}  {a.alert_type}  {a.user_action}" for a in record.alerts] or ["  none"]
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
        except OSError:
            QMessageBox.critical(self, t("report.download"), t("error.unexpected"))
            return
        QMessageBox.information(self, t("report.download"), t("report.download_saved"))

    def _email_report(self) -> None:
        record = self._selected_record()
        if record is None or self._ctx.user is None:
            return
        default_recipient = self._ctx.user.email
        recipient, accepted = QInputDialog.getText(
            self, t("report.email_recipient"), t("report.email_recipient_prompt"), text=default_recipient
        )
        if not accepted:
            return
        recipient = recipient.strip()
        if not recipient:
            return
        try:
            service = EmailService.from_environment()
        except EmailConfigError as exc:
            QMessageBox.warning(self, t("report.email"), t("report.email_config_missing", detail=str(exc)))
            return
        user_name = self._ctx.user.name
        self.email_button.setEnabled(False)  # sending can take a few seconds: do it off the UI thread
        thread = TaskThread(lambda: service.send_session_report(recipient=recipient, user_name=user_name, record=record), self)
        thread.succeeded.connect(lambda _result: self._email_finished(True))
        thread.failed.connect(lambda _detail: self._email_finished(False))
        self._email_thread = thread
        thread.start()

    def _email_finished(self, ok: bool) -> None:
        self.email_button.setEnabled(True)
        if ok:
            QMessageBox.information(self, t("report.email"), t("report.email_sent"))
        else:
            QMessageBox.critical(self, t("report.email"), t("report.email_failed"))

    def _show_summary(self, record: SessionRecord) -> None:
        end = datetime_text(record.ended_at, "HH:mm") if record.ended_at else t("report.in_progress")
        self.when.set_plain(f"{datetime_text(record.started_at, 'dddd, d MMMM yyyy · HH:mm')} – {end}")
        efi = record.average_efi
        self.score.set_plain("—" if efi is None else f"{efi_percent(efi)} / 100")
        self.duration_card.set_value(minutes_text(record.duration_minutes))
        self.duration_card.set_caption("report.card.duration.caption")
        self.blinks_card.set_value(str(record.total_blinks))
        self.blinks_card.set_caption("report.card.blinks.caption")
        self.breaks_card.set_value(f"{record.breaks_taken:02d}", "warn")
        self.breaks_card.set_caption("report.card.breaks.caption")
        rate = record.blink_rate
        self.rate_card.set_value("—" if rate is None else f"{rate:.1f}")
        self.rate_card.set_caption("report.card.rate.caption")

        level = record.fatigue_level
        self.level_label.set_plain(t("report.level", level=t(f"level.{level}.title")) if level else t("report.level_none"))
        self.level_label.set_tone(LEVEL_TONE.get(level or ""))
        ear = record.average_ear
        self.ear_label.set_plain("" if ear is None else t("report.avg_ear", ear=f"{ear:.2f}"))

    def _show_charts(self) -> None:
        recent = list(reversed(self._records[:CHART_SESSION_LIMIT]))
        labels = [datetime_text(record.started_at, "d MMM") for record in recent]
        self.fatigue_chart.set_data(
            [None if r.average_efi is None else float(efi_percent(r.average_efi)) for r in recent], labels
        )
        rates = [r.blink_rate for r in recent]
        known = [rate for rate in rates if rate is not None]
        top = max(known + [20.0]) * 1.15
        self.blink_chart.set_data(rates, labels, (0.0, top))

    def _show_alerts(self, record: SessionRecord) -> None:
        for row in self._alert_rows:
            self._alerts_layout.removeWidget(row)
            row.deleteLater()
        self._alert_rows = []
        if not record.alerts:
            row = Text("report.alerts.empty", role="body")
            self._alerts_layout.addWidget(row)
            self._alert_rows.append(row)
            return
        for index, alert in enumerate(record.alerts):
            if index:
                divider = Divider()
                self._alerts_layout.addWidget(divider)
                self._alert_rows.append(divider)
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 2, 0, 2)
            layout.setSpacing(16)
            layout.addWidget(Text(role="mono_small", text=alert.timestamp.strftime("%H:%M")))
            layout.addWidget(Text(ALERT_KEYS[alert.alert_type], role="body_strong"), 1)
            layout.addWidget(Text(ACTION_KEYS[alert.user_action], role="small_strong", tone="accent"))
            self._alerts_layout.addWidget(row)
            self._alert_rows.append(row)


