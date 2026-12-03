from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ui.components.hero import HeroPanel
from ui.components.text import Text
from ui.components.topbar import ToolbarControls

FORM_WIDTH = 420


class AuthShell(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.hero_panel = HeroPanel()
        outer.addWidget(self.hero_panel, 1)

        side = QWidget()
        side.setObjectName("Root")
        side_layout = QHBoxLayout(side)
        side_layout.setContentsMargins(24, 0, 24, 0)
        side_layout.addStretch(1)
        self.column = QVBoxLayout()
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        column_holder = QWidget()
        self.column_holder = column_holder
        column_holder.setMinimumWidth(0)
        column_holder.setMaximumWidth(FORM_WIDTH)
        column_holder.setLayout(self.column)
        side_layout.addWidget(column_holder)
        side_layout.addStretch(1)
        self.side_panel = side
        outer.addWidget(side, 1)

        self.column.addStretch(2)
        self.column.addWidget(ToolbarControls(), 0, Qt.AlignLeft)
        self.column.addSpacing(58)
        self.form = QVBoxLayout()
        self.form.setSpacing(0)
        self.column.addLayout(self.form)
        self.column.addStretch(3)

    def add_heading(self, title_key: str, subtitle_key: str) -> None:
        self.form.addWidget(Text(title_key, role="title"))
        self.form.addSpacing(14)
        self.form.addWidget(Text(subtitle_key, role="body"))
        self.form.addSpacing(34)

    def add_field(self, label_key: str, field: QWidget) -> None:
        self.form.addWidget(Text(label_key, role="label"))
        self.form.addSpacing(8)
        self.form.addWidget(field)
        self.form.addSpacing(20)

    def make_message(self, tone: str) -> Text:
        message = Text(role="small_strong", tone=tone, wrap=True, text="")
        message.hide()
        return message

    @staticmethod
    def show_message(message: Text, key: Optional[str]) -> None:
        if key is None:
            message.hide()
            return
        message.set_key(key)
        message.show()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        narrow = event.size().width() < 900
        self.hero_panel.setVisible(not narrow)
        available = max(280, min(FORM_WIDTH, event.size().width() - (32 if narrow else 48)))
        self.column_holder.setFixedWidth(available)
        self.column.setSpacing(0 if narrow else 0)
