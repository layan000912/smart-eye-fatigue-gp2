from typing import Callable

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout

from ui.components.cards import Card
from ui.components.icons import Icon
from ui.components.page import PageHeader, ScrollPage
from ui.components.text import Text
from ui.context import AppContext

FAQ_COUNT = 6


class FaqItem(Card):
    """A question that opens its answer when clicked."""

    def __init__(self, question_key: str, answer_key: str, parent=None):
        super().__init__(parent=parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(Icon("help", "accent", 20), 0, Qt.AlignTop)
        head.addWidget(Text(question_key, role="body_strong", wrap=True), 1)
        layout.addLayout(head)
        self.answer = Text(answer_key, role="body", wrap=True)
        self.answer.hide()
        layout.addWidget(self.answer)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        self.answer.setVisible(not self.answer.isVisible())
        super().mousePressEvent(event)


class HelpPage(ScrollPage):
    def __init__(self, ctx: AppContext, navigate: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.body.addWidget(PageHeader("help.eyebrow", "help.title", "help.subtitle"))

        for title_key, body_keys in (
            ("help.start.title", ("help.start.1", "help.start.2", "help.start.3")),
            ("help.alerts.title", ("help.alerts.body",)),
            ("help.background.title", ("help.background.body",)),
        ):
            card = Card()
            layout = QVBoxLayout(card)
            layout.setContentsMargins(28, 24, 28, 24)
            layout.setSpacing(12)
            layout.addWidget(Text(title_key, role="heading"))
            for key in body_keys:
                layout.addWidget(Text(key, role="body", wrap=True))
            self.body.addWidget(card)

        self.body.addWidget(Text("help.faq.title", role="heading"))
        for number in range(1, FAQ_COUNT + 1):
            self.body.addWidget(FaqItem(f"help.faq.{number}.q", f"help.faq.{number}.a"))
        self.body.addWidget(Text("help.contact", role="small", wrap=True))
        self.body.addStretch(1)
