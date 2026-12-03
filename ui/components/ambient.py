from PyQt5.QtCore import QTimer, Qt, QPointF
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import QWidget
from ui.styles.theme import theme


class AmbientStars(QWidget):
    def __init__(self, parent=None, count=34):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._t = 0
        self._stars = [(i * 37 % 1000 / 1000, i * 71 % 1000 / 1000, 1 + (i % 3) * .6, (i % 7) * .35) for i in range(count)]
        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        theme.changed.connect(self.update)

    def _tick(self):
        self._t += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        accent = theme.color("accent")
        for x, y, radius, phase in self._stars:
            pulse = 0.18 + 0.18 * (0.5 + 0.5 * __import__('math').sin(self._t * 0.035 + phase))
            p.setPen(Qt.NoPen)
            p.setBrush(theme.color("accent", pulse))
            px = (x * self.width() + (self._t * (0.015 + phase * 0.002))) % max(self.width(), 1)
            py = (y * self.height() + self._t * 0.008) % max(self.height(), 1)
            p.drawEllipse(QPointF(px, py), radius, radius)
        p.setBrush(theme.color("accent", 0.035))
        p.drawEllipse(QPointF(self.width() * .78, self.height() * .28), self.width() * .22, self.width() * .22)
        p.end()
