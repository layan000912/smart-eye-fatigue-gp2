from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ui.components.text import Text


class PageHeader(QWidget):
    def __init__(self, eyebrow_key: str, title_key: str, subtitle_key: str, action: Optional[QWidget] = None, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(24)
        text = QVBoxLayout()
        text.setSpacing(10)
        self.eyebrow = Text(eyebrow_key, role="eyebrow")
        self.title = Text(title_key, role="display", wrap=True)
        self.subtitle = Text(subtitle_key, role="body", wrap=True)
        text.addWidget(self.eyebrow)
        text.addWidget(self.title)
        text.addWidget(self.subtitle)
        layout.addLayout(text, 1)
        if action is not None:
            layout.addWidget(action, 0, Qt.AlignBottom)


class ScrollPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(52, 44, 52, 52)
        self.body.setSpacing(28)
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def on_show(self) -> None:
        pass
