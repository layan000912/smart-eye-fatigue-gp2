from typing import Optional

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from ui.components.text import Text, repolish
from ui.styles.theme import theme


class Card(QFrame):
    def __init__(self, tone: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setProperty("card", True)
        if tone:
            self.setProperty("tone", tone)

    def set_tone(self, tone: Optional[str]) -> None:
        if self.property("tone") != tone:
            self.setProperty("tone", tone)
            repolish(self)


class StatCard(Card):
    def __init__(self, title_key: str, parent=None):
        super().__init__(parent=parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        self.title = Text(title_key, role="small_strong")
        self.value = Text(role="value", text="—")
        self.caption = Text(role="small", wrap=True)
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.caption)
        layout.addStretch(1)
        self.setMinimumHeight(132)

    def set_value(self, text: str, tone: Optional[str] = None) -> None:
        self.value.set_plain(text)
        self.value.set_tone(tone)

    def set_caption(self, key: str, **values) -> None:
        self.caption.set_key(key, **values)

    def set_caption_plain(self, text: str) -> None:
        self.caption.set_plain(text)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 19, 19)
        painter.setClipPath(clip)
        cx = 6 if self.isRightToLeft() else self.width() - 6
        painter.setPen(QPen(theme.color("accent", 0.14), 1.2))
        painter.setBrush(theme.color("accent", 0.04))
        painter.drawEllipse(QRectF(cx - 66, -60, 132, 132))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(theme.color("accent", 0.08), 1.0))
        painter.drawEllipse(QRectF(cx - 44, -38, 88, 88))


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Divider")
        self.setFixedHeight(1)


def hbox(*widgets: QWidget, spacing: int = 12, margins=(0, 0, 0, 0)) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for widget in widgets:
        layout.addWidget(widget)
    return layout
