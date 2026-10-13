from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QPainter, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from ui.components.icons import Icon, Logo
from ui.components.ambient import AmbientStars
from ui.components.text import Text
from ui.styles.theme import theme


class HeroPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self._stars = AmbientStars(self, 28)
        self._stars.lower()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(96, 52, 72, 48)
        layout.setSpacing(0)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(2)
        brand_text.addWidget(Text("app.name", role="subheading", on="hero", tone=None))
        brand_text.addWidget(Text("app.tagline", role="mono_small", on="hero"))
        brand = QHBoxLayout()
        brand.setSpacing(12)
        brand.addWidget(Logo(44))
        brand.addLayout(brand_text)
        brand.addStretch(1)
        layout.addLayout(brand)
        layout.addStretch(3)

        line = QFrame()
        line.setFixedSize(28, 2)
        line.setObjectName("NavIndicator")
        eyebrow = QHBoxLayout()
        eyebrow.setSpacing(12)
        eyebrow.addWidget(line, 0, Qt.AlignVCenter)
        eyebrow.addWidget(Text("hero.eyebrow", role="section", on="hero"))
        eyebrow.addStretch(1)
        layout.addLayout(eyebrow)
        layout.addSpacing(26)
        layout.addWidget(Text("hero.title", role="hero", on="hero", wrap=True))
        layout.addSpacing(26)
        body = Text("hero.body", role="body", on="hero", wrap=True)
        body.setMaximumWidth(420)
        layout.addWidget(body)
        layout.addStretch(4)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addWidget(Icon("wifi", "sidebar_section", 14))
        footer.addWidget(Text("hero.footer_left", role="section", on="hero"))
        footer.addStretch(1)
        footer.addWidget(Text("hero.footer_right", role="section", on="hero"))
        layout.addLayout(footer)
        theme.changed.connect(self.update)

    def resizeEvent(self, event):
        self._stars.setGeometry(self.rect())
        super().resizeEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), theme.color("hero_bg"))
        cx = self.width() * (0.44 if self.isRightToLeft() else 0.56)
        center = QPointF(cx, self.height() * 0.9)
        base = self.width()
        painter.setBrush(Qt.NoBrush)
        for radius, width in ((0.60, 46), (0.42, 40)):
            pen = QPen(theme.color("hero_ring"), width)
            painter.setPen(pen)
            painter.drawEllipse(center, base * radius, base * radius)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color("hero_ring", 0.6))
        painter.drawEllipse(center, base * 0.22, base * 0.22)
