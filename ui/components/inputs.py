from typing import Optional

from PyQt5.QtCore import QEvent, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QFontMetrics, QPainter, QPainterPath
from PyQt5.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLineEdit, QStyle

from ui.components.buttons import Button
from ui.components.icons import Icon, icon_pixmap
from ui.components.text import Translatable, repolish
from ui.styles.theme import theme
from ui.styles.typography import font_for, scale_signals
from ui.translations.translator import t, translator


class IconLineEdit(QFrame):
    returnPressed = pyqtSignal()

    def __init__(self, icon: str, placeholder_key: str, password: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("Field")
        self.setFixedHeight(50)
        self._placeholder_key = placeholder_key
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 8, 0)
        layout.setSpacing(12)

        self.line_edit = QLineEdit()
        self.line_edit.setFrame(False)
        self.line_edit.installEventFilter(self)
        self.line_edit.returnPressed.connect(self.returnPressed)
        layout.addWidget(Icon(icon, "text_muted", 18))
        layout.addWidget(self.line_edit, 1)

        self._reveal: Optional[Button] = None
        if password:
            self.line_edit.setEchoMode(QLineEdit.Password)
            self._reveal = Button(variant="icon", icon="eye", icon_size=16)
            self._reveal.setFixedSize(36, 36)
            self._reveal.setCheckable(True)
            self._reveal.toggled.connect(self._toggle_reveal)
            layout.addWidget(self._reveal)

        translator.language_changed.connect(self._retranslate)
        scale_signals.changed.connect(self._retranslate)
        self._retranslate()

    def _retranslate(self, *_args) -> None:
        self.line_edit.setPlaceholderText(t(self._placeholder_key))
        self.line_edit.setFont(font_for("body"))

    def _toggle_reveal(self, revealed: bool) -> None:
        self.line_edit.setEchoMode(QLineEdit.Normal if revealed else QLineEdit.Password)
        self._reveal.set_icon_name("eye-off" if revealed else "eye")

    def eventFilter(self, source, event) -> bool:
        if source is self.line_edit and event.type() in (QEvent.FocusIn, QEvent.FocusOut):
            self.setProperty("focused", event.type() == QEvent.FocusIn)
            repolish(self)
        return super().eventFilter(source, event)

    def text(self) -> str:
        return self.line_edit.text()

    def setText(self, text: str) -> None:
        self.line_edit.setText(text)

    def clear(self) -> None:
        self.line_edit.clear()

    def set_error(self, error: bool) -> None:
        if bool(self.property("error")) != error:
            self.setProperty("error", error)
            repolish(self)

    def setFocus(self) -> None:
        self.line_edit.setFocus()


class CheckBox(Translatable, QAbstractButton):
    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font_for("small"))
        scale_signals.changed.connect(self._refresh_font)
        self.bind(key)

    def _refresh_font(self) -> None:
        self.setFont(font_for("small"))
        self.updateGeometry()

    def _apply_text(self, text: str) -> None:
        self.setText(text)
        self.updateGeometry()

    def sizeHint(self) -> QSize:
        width = QFontMetrics(self.font()).horizontalAdvance(self.text())
        return QSize(width + 28, 24)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        box_rect = QStyle.visualRect(self.layoutDirection(), self.rect(), QRect(0, 4, 16, 16))
        path = QPainterPath()
        path.addRoundedRect(QRectF(box_rect).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        if self.isChecked():
            painter.fillPath(path, theme.color("primary"))
            painter.drawPixmap(box_rect.x() + 2, box_rect.y() + 2, icon_pixmap("check", "#FFFFFF", 12, 3.2))
        else:
            painter.setPen(theme.color("input_border"))
            painter.setBrush(theme.color("input_bg"))
            painter.drawPath(path)
        text_rect = QStyle.visualRect(self.layoutDirection(), self.rect(), QRect(24, 0, self.width() - 24, self.height()))
        painter.setPen(theme.color("text_muted"))
        painter.setFont(self.font())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeading, self.text())


class Toggle(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46, 26)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color("primary") if self.isChecked() else theme.color("input_border"))
        painter.drawRoundedRect(self.rect(), 13, 13)
        knob_on_right = self.isChecked() != self.isRightToLeft()
        x = self.width() - 23 if knob_on_right else 3
        painter.setBrush(theme.color("card_bg") if not self.isChecked() else theme.color("on_primary"))
        painter.drawEllipse(x, 3, 20, 20)
