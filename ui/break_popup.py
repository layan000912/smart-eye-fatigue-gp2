from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from services.session_service import SNOOZE_MINUTES
from ui.styles.theme import theme
from ui.translations.translator import t, translator


class BreakPopup(QWidget):
    """Small always-on-top card in the corner of the screen.

    Shown when a break is due while you are working in another program (Word, the browser...),
    where the app's own window and its in-app banner cannot be seen. It does not take the
    keyboard focus, so it never interrupts typing.
    """

    start_requested = pyqtSignal()
    snooze_requested = pyqtSignal()

    def __init__(self, still_pending=None):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(380)

        self._card = QFrame(self)
        self._card.setObjectName("BreakPopupCard")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._card)

        layout = QVBoxLayout(self._card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(6)
        self._title = QLabel()
        self._title.setObjectName("BreakPopupTitle")
        self._body = QLabel()
        self._body.setObjectName("BreakPopupBody")
        self._body.setWordWrap(True)
        layout.addWidget(self._title)
        layout.addWidget(self._body)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._start = QPushButton()
        self._start.setObjectName("BreakPopupStart")
        self._snooze = QPushButton()
        self._snooze.setObjectName("BreakPopupSnooze")
        for button in (self._start, self._snooze):
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
        self._start.clicked.connect(self._on_start)
        self._snooze.clicked.connect(self._on_snooze)
        buttons.addWidget(self._start, 1)
        buttons.addWidget(self._snooze, 1)
        layout.addSpacing(6)
        layout.addLayout(buttons)

        # re-assert "on top": some full-screen programs push tool windows behind them
        self._keep_on_top = QTimer(self)
        self._keep_on_top.setInterval(2000)
        self._keep_on_top.timeout.connect(self._tick)
        self._still_pending = still_pending  # closes the card once the alert was answered inside the app

    def show_alert(self, title: str, message: str, break_minutes: int) -> None:
        self._title.setText(title)
        self._body.setText(message)
        self._start.setText(t("break.start", minutes=f"{break_minutes:02d}:00"))
        self._snooze.setText(t("break.snooze", minutes=SNOOZE_MINUTES))
        self.setLayoutDirection(Qt.RightToLeft if translator.is_rtl else Qt.LeftToRight)
        self._apply_style()
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        x = screen.left() + 24 if translator.is_rtl else screen.right() - self.width() - 24
        self.move(x, screen.bottom() - self.height() - 24)
        self.show()
        self.raise_()
        self._keep_on_top.start()

    def _tick(self) -> None:
        if self._still_pending is not None and not self._still_pending():
            self.dismiss()
        else:
            self.raise_()

    def dismiss(self) -> None:
        self._keep_on_top.stop()
        self.hide()

    def _on_start(self) -> None:
        self.dismiss()
        self.start_requested.emit()

    def _on_snooze(self) -> None:
        self.dismiss()
        self.snooze_requested.emit()

    def _apply_style(self) -> None:
        p = theme.palette
        self.setStyleSheet(f"""
            #BreakPopupCard {{
                background: {p.card_bg}; border: 2px solid {p.warn}; border-radius: 14px;
            }}
            #BreakPopupTitle {{ color: {p.warn}; font-size: 16px; font-weight: 700; }}
            #BreakPopupBody {{ color: {p.text}; font-size: 13px; }}
            QPushButton {{ border: none; border-radius: 8px; padding: 8px 12px; font-size: 13px; font-weight: 600; }}
            #BreakPopupStart {{ background: {p.primary}; color: {p.on_primary}; }}
            #BreakPopupStart:hover {{ background: {p.primary_hover}; }}
            #BreakPopupSnooze {{ background: {p.secondary_bg}; color: {p.secondary_text}; }}
            #BreakPopupSnooze:hover {{ background: {p.secondary_hover}; }}
        """)
