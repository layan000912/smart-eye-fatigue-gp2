from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QLabel, QSizePolicy

from ui.styles.typography import ROLES, contains_arabic, font_for, scale_signals
from ui.translations.translator import t, translator


def repolish(widget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class Translatable:
    _key: Optional[str] = None
    _values: dict

    def bind(self, key: str, **values) -> None:
        first_bind = self._key is None
        self._key, self._values = key, values
        if first_bind:
            translator.language_changed.connect(self._on_language_changed)
        self._apply_text(t(key, **values))

    def _on_language_changed(self, _language: str) -> None:
        if self._key is not None:
            self._apply_text(t(self._key, **self._values))

    def _apply_text(self, text: str) -> None:
        raise NotImplementedError


class Text(Translatable, QLabel):
    def __init__(
        self,
        key: Optional[str] = None,
        role: str = "body",
        tone: Optional[str] = None,
        on: Optional[str] = None,
        wrap: bool = False,
        text: str = "",
        parent=None,
        **values,
    ):
        super().__init__(parent)
        self._role = role
        self.setProperty("role", role)
        if tone:
            self.setProperty("tone", tone)
        if on:
            self.setProperty("on", on)
        self.setWordWrap(wrap)
        if wrap:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        if key:
            self.bind(key, **values)
        else:
            self.setText(text)
        scale_signals.changed.connect(self._refresh_font)

    def setText(self, text: str) -> None:
        if ROLES[self._role].uppercase and not contains_arabic(text):
            text = text.upper()
        self.setFont(font_for(self._role, text))
        super().setText(text)

    def _apply_text(self, text: str) -> None:
        self.setText(text)

    def _refresh_font(self) -> None:
        self.setFont(font_for(self._role, self.text()))
        self.updateGeometry()

    def set_key(self, key: str, **values) -> None:
        self.bind(key, **values)

    def set_plain(self, text: str) -> None:
        self._key = None
        self.setText(text)

    def set_tone(self, tone: Optional[str]) -> None:
        if self.property("tone") != tone:
            self.setProperty("tone", tone)
            repolish(self)


class LinkLabel(Text):
    clicked = pyqtSignal()

    def __init__(self, key: str, **kwargs):
        super().__init__(key, role="small_strong", tone="accent", **kwargs)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
