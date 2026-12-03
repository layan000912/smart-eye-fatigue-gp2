from typing import Optional

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt5.QtWidgets import QSizePolicy, QWidget

from ui.styles.theme import theme
from ui.styles.typography import font_for, scale_signals
from ui.translations.translator import t


class LineChart(QWidget):
    def __init__(self, tone: str = "warn", parent=None):
        super().__init__(parent)
        self._tone = tone
        self._values: list[Optional[float]] = []
        self._labels: list[str] = []
        self._y_range = (0.0, 100.0)
        self.setMinimumHeight(230)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setLayoutDirection(Qt.LeftToRight)
        theme.changed.connect(self.update)
        scale_signals.changed.connect(self.update)

    def set_data(self, values: list[Optional[float]], labels: list[str], y_range=(0.0, 100.0)) -> None:
        self._values, self._labels, self._y_range = values, labels, y_range
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        area = QRectF(self.rect()).adjusted(12, 14, -12, -30)
        painter.setPen(QPen(theme.color("grid_line"), 1, Qt.DotLine))
        for fraction in (0.0, 0.5, 1.0):
            y = area.top() + area.height() * fraction
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))

        valid = [v for v in self._values if v is not None]
        if not valid:
            painter.setPen(theme.color("text_faint"))
            painter.setFont(font_for("small"))
            painter.drawText(self.rect(), Qt.AlignCenter, t("chart.empty"))
            return

        low, high = self._y_range
        span = (high - low) or 1.0
        count = len(self._values)
        points = []
        for index, value in enumerate(self._values):
            x = area.center().x() if count == 1 else area.left() + area.width() * index / (count - 1)
            y = None if value is None else area.bottom() - area.height() * (min(max(value, low), high) - low) / span
            points.append((x, y))

        color = theme.color(self._tone)
        path = QPainterPath()
        drawing = False
        for x, y in points:
            if y is None:
                drawing = False
            elif drawing:
                path.lineTo(x, y)
            else:
                path.moveTo(x, y)
                drawing = True
        painter.setPen(QPen(color, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for x, y in points:
            if y is not None:
                painter.drawEllipse(QPointF(x, y), 4.2, 4.2)

        painter.setPen(theme.color("text_faint"))
        painter.setFont(font_for("mono_small"))
        shown = sorted({0, count // 2, count - 1})
        for index in shown:
            if index >= len(self._labels):
                continue
            x = points[index][0]
            flags = Qt.AlignHCenter | Qt.AlignTop
            box = QRectF(x - 60, area.bottom() + 10, 120, 18)
            painter.drawText(box, flags, self._labels[index])


class TimerRing(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._text = "05:00"
        self._caption = ""
        self._progress = 0.0
        self.setMinimumSize(220, 220)
        self.setMaximumSize(340, 340)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setLayoutDirection(Qt.LeftToRight)
        theme.changed.connect(self.update)
        scale_signals.changed.connect(self.update)

    def set_state(self, text: str, caption: str, progress: float) -> None:
        self._text, self._caption, self._progress = text, caption, progress
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        scale = side / 340.0
        center = QPointF(self.width() / 2, self.height() / 2)
        for radius, alpha in ((164, 0.05), (146, 0.08)):
            painter.setPen(Qt.NoPen)
            painter.setBrush(theme.color("accent", alpha))
            painter.drawEllipse(center, radius * scale, radius * scale)

        inner = 118 * scale
        gradient = QRadialGradient(center, inner)
        gradient.setColorAt(0.0, theme.color("card_bg"))
        gradient.setColorAt(1.0, theme.color("accent_soft"))
        painter.setBrush(gradient)
        painter.setPen(QPen(theme.color("accent", 0.4), 1.6))
        painter.drawEllipse(center, inner, inner)

        if self._progress > 0:
            rect = QRectF(center.x() - inner, center.y() - inner, inner * 2, inner * 2)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(theme.color("accent"), max(2, 6 * scale), Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect, 90 * 16, int(-360 * 16 * self._progress))

        painter.setPen(theme.color("text"))
        timer_font = font_for("timer", self._text)
        timer_font.setPixelSize(max(20, int(timer_font.pixelSize() * scale)))
        painter.setFont(timer_font)
        painter.drawText(QRectF(0, center.y() - 42 * scale, self.width(), 60 * scale), Qt.AlignCenter, self._text)
        painter.setPen(theme.color("text_muted"))
        caption_font = font_for("small", self._caption)
        caption_font.setPixelSize(max(9, int(caption_font.pixelSize() * scale)))
        painter.setFont(caption_font)
        caption_width = 180 * scale
        painter.drawText(QRectF(center.x() - caption_width / 2, center.y() + 26 * scale, caption_width, 24 * scale), Qt.AlignCenter, self._caption)


class EyeStateIcon(QWidget):
    _LID = {"Low": 0.0, "Moderate": 0.45, "High": 0.8}
    _TONE = {"Low": "success", "Moderate": "warn", "High": "danger"}

    def __init__(self, level: str, parent=None):
        super().__init__(parent)
        self._level = level
        self.setFixedSize(56, 44)
        self.setLayoutDirection(Qt.LeftToRight)
        theme.changed.connect(self.update)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        tone = theme.color(self._TONE[self._level])
        painter.setPen(Qt.NoPen)
        blob = QColor(tone)
        blob.setAlphaF(0.45)
        painter.setBrush(blob)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 14, 14)
        lid = self._LID[self._level]
        for cx in (18, 38):
            eye = QRectF(cx - 8, 20, 16, 16)
            path = QPainterPath()
            path.addEllipse(eye)
            painter.fillPath(path, QColor("#F5F8FA"))
            painter.fillPath(self._pupil(cx), QColor("#1B2438"))
            if lid:
                cover = QPainterPath()
                cover.addRect(QRectF(eye.left() - 1, eye.top() - 1, eye.width() + 2, eye.height() * lid + 1))
                painter.fillPath(cover.intersected(path), tone.darker(130))

    @staticmethod
    def _pupil(cx: float) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(QPointF(cx + 1, 29), 3.6, 3.6)
        return path


