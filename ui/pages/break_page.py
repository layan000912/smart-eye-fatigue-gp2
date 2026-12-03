from typing import Callable

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout

from models.session import ACTION_COMPLETED, ACTION_SKIP, ACTION_SNOOZE, ALERT_20_20_20, ALERT_FATIGUE
from services.session_service import SNOOZE_MINUTES
from ui.components.buttons import Button
from ui.components.cards import Card
from ui.components.icons import Icon
from ui.components.page import PageHeader, ScrollPage
from ui.components.charts import TimerRing
from ui.components.text import Text
from ui.context import AppContext
from ui.formatting import clock_text
from ui.translations.translator import t

TIPS = (
    ("eye", "break.tip1.title", "break.tip1.body"),
    ("help", "break.tip2.title", "break.tip2.body"),
    ("rotate", "break.tip3.title", "break.tip3.body"),
)


class BreakPage(ScrollPage):
    break_completed = pyqtSignal()

    def __init__(self, ctx: AppContext, navigate: Callable[[str], None], parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self._navigate = navigate
        self._alert_type = ALERT_20_20_20
        self._running = False
        self._remaining = 0
        self._total = 0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_second)

        self.body.addWidget(PageHeader("break.eyebrow", "break.title", "break.subtitle"))

        row = QHBoxLayout()
        row.setSpacing(24)
        row.addWidget(self._build_timer_card(), 3)
        row.addLayout(self._build_tips(), 1)
        self.body.addLayout(row)
        self.body.addStretch(1)

    def _build_timer_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 34, 32, 34)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignHCenter)

        self.prompt = Text(role="eyebrow", text="")
        layout.addWidget(self.prompt, 0, Qt.AlignHCenter)
        self.ring = TimerRing()
        layout.addWidget(self.ring, 0, Qt.AlignHCenter)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        buttons.addStretch(1)
        self.start_button = Button("break.start", "primary", icon="play", minutes="05:00")
        self.start_button.clicked.connect(self._toggle_break)
        self.snooze_button = Button("break.snooze", "secondary", icon="clock", minutes=SNOOZE_MINUTES)
        self.snooze_button.clicked.connect(lambda: self._respond(ACTION_SNOOZE))
        self.skip_button = Button("break.skip", "secondary", icon="skip")
        self.skip_button.clicked.connect(lambda: self._respond(ACTION_SKIP))
        for button in (self.start_button, self.snooze_button, self.skip_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.note = Text(role="small", wrap=True, text="")
        self.note.setAlignment(Qt.AlignHCenter)
        layout.addWidget(self.note)
        return card

    def _build_tips(self) -> QVBoxLayout:
        tips = QVBoxLayout()
        tips.setSpacing(16)
        for icon, title_key, body_key in TIPS:
            card = Card()
            layout = QVBoxLayout(card)
            layout.setContentsMargins(22, 20, 22, 20)
            layout.setSpacing(8)
            head = QHBoxLayout()
            head.setSpacing(12)
            head.addWidget(Icon(icon, "accent", 20))
            head.addWidget(Text(title_key, role="body_strong"), 1)
            layout.addLayout(head)
            layout.addWidget(Text(body_key, role="small", wrap=True))
            layout.addStretch(1)
            tips.addWidget(card, 1)
        return tips

    def show_alert(self, alert_type: str) -> None:
        self._alert_type = alert_type
        self._refresh_idle()

    def on_show(self) -> None:
        if not self._running:
            self._refresh_idle()

    def _refresh_idle(self) -> None:
        self._total = self._ctx.break_minutes * 60
        self._remaining = self._total
        self.prompt.set_key("break.prompt_alert" if self._ctx.session.service.pending_alert else "break.prompt_ready")
        self.ring.set_state(clock_text(self._total), t("break.prompt_ready"), 0.0)
        self.start_button.bind("break.start", minutes=clock_text(self._total))
        self.start_button.set_icon_name("play")
        self.start_button.set_variant("primary")
        self.snooze_button.setEnabled(True)
        self.skip_button.setEnabled(True)
        self._refresh_note()

    def _refresh_note(self, completed: bool = False) -> None:
        service = self._ctx.session.service
        if completed:
            self.note.set_key("break.done")
        elif service.pending_alert == ALERT_FATIGUE:
            self.note.set_key("banner.fatigue")
        elif service.pending_alert == ALERT_20_20_20:
            self.note.set_key("banner.scheduled")
        elif not service.active:
            self.note.set_key("break.not_recorded")
        elif service.is_demo:
            self.note.set_key("break.demo_not_stored")
        else:
            self.note.set_key("break.recorded")

    def _toggle_break(self) -> None:
        if self._running:
            self._finish(ACTION_SKIP)
            return
        self._running = True
        self._remaining = self._total = self._ctx.break_minutes * 60
        self.prompt.set_key("break.prompt_running")
        self.start_button.bind("break.stop")
        self.start_button.set_icon_name("stop")
        self.start_button.set_variant("secondary")
        self.snooze_button.setEnabled(False)
        self.skip_button.setEnabled(False)
        self._update_ring()
        self._timer.start()

    def _on_second(self) -> None:
        self._remaining -= 1
        if self._remaining <= 0:
            self._finish(ACTION_COMPLETED)
        else:
            self._update_ring()

    def _update_ring(self) -> None:
        progress = 1 - self._remaining / self._total if self._total else 0.0
        self.ring.set_state(clock_text(self._remaining), "", progress)

    def _finish(self, action: str) -> None:
        self._timer.stop()
        self._running = False
        self._ctx.session.record_break_action(self._alert_type, action)
        self._alert_type = ALERT_20_20_20
        self._refresh_idle()
        if action == ACTION_COMPLETED:
            self.prompt.set_key("break.prompt_done")
            self._refresh_note(completed=True)
            self.break_completed.emit()

    def _respond(self, action: str) -> None:
        self._ctx.session.record_break_action(self._alert_type, action)
        self._alert_type = ALERT_20_20_20
        self._navigate("dashboard")
