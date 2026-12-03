from typing import Optional

from PyQt5.QtCore import QPointF, Qt, pyqtSignal
from PyQt5.QtGui import QPainter, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from models.user import UserProfile
from ui.components.buttons import Button
from ui.components.icons import Icon, Logo
from ui.components.text import Text, repolish
from ui.styles.theme import theme
from ui.translations.translator import t

SIDEBAR_WIDTH = 264


class NavItem(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, key: str, icon: str, text_key: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.setProperty("navitem", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(48)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(14)
        self._icon = Icon(icon, "sidebar_text", 19)
        self._icon_name = icon
        self._label = Text(text_key, role="body_strong", tone="sidebar_text", on="sidebar")
        layout.addWidget(self._icon)
        layout.addWidget(self._label, 1)
        self._indicator = QFrame(self)
        self._indicator.setObjectName("NavIndicator")
        self._indicator.setFixedSize(4, 24)
        self._indicator.hide()

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        token = "sidebar_accent" if active else "sidebar_text"
        self._icon.set_icon(self._icon_name, token)
        self._label.set_tone(token)
        self._indicator.setVisible(active)
        repolish(self)
        self._place_indicator()

    def _place_indicator(self) -> None:
        x = self.width() - self._indicator.width() if self.isRightToLeft() else 0
        self._indicator.move(x, (self.height() - self._indicator.height()) // 2)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_indicator()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        self._place_indicator()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)


LOGO_SIZE = 56
LOGO_SIZE_COMPACT = 40


class Sidebar(QFrame):
    navigate = pyqtSignal(str)
    help_requested = pyqtSignal()
    logout_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)
        self._items: dict[str, NavItem] = {}
        self._compact = False

        root = QVBoxLayout(self)
        self._root_layout = root
        root.setContentsMargins(18, 30, 18, 24)
        root.setSpacing(6)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(2)
        self._brand_name = Text("sidebar.brand_title", role="heading", on="sidebar")
        self._brand_tagline = Text("sidebar.brand_subtitle", role="mono_small", on="sidebar")
        brand_text.addWidget(self._brand_name)
        brand_text.addWidget(self._brand_tagline)
        brand = QHBoxLayout()
        brand.setContentsMargins(10, 0, 0, 0)
        brand.setSpacing(12)
        self._logo = Logo(LOGO_SIZE)
        brand.addWidget(self._logo)
        self._brand_layout = brand
        brand.addLayout(brand_text, 1)
        root.addLayout(brand)
        root.addSpacing(30)

        self._section_labels = []
        self._add_section(root, "nav.section.overview")
        self._add_item(root, "dashboard", "dashboard", "nav.dashboard")
        self._add_item(root, "reports", "reports", "nav.reports")
        root.addSpacing(26)
        self._add_section(root, "nav.section.care")
        self._add_item(root, "break", "break", "nav.break")
        self._add_item(root, "settings", "settings", "nav.settings")
        help_item = NavItem("help", "help", "nav.help")  # sits with the other "care" items, not at the far bottom
        self._help_item = help_item
        help_item.clicked.connect(lambda _key: self.help_requested.emit())
        root.addWidget(help_item)
        root.addSpacing(26)
        divider = QFrame()
        divider.setObjectName("SidebarDivider")
        root.addWidget(divider)
        root.addSpacing(12)

        self._avatar_text = Text(role="body_strong", tone="sidebar_accent", text="")
        avatar = QFrame()
        avatar.setObjectName("Avatar")
        avatar.setFixedSize(42, 42)
        avatar_layout = QVBoxLayout(avatar)
        avatar_layout.setContentsMargins(0, 0, 0, 0)
        avatar_layout.addWidget(self._avatar_text, 0, Qt.AlignCenter)
        self._name = Text(role="body_strong", on="sidebar", text="")
        self._email = Text(role="small", on="sidebar", text="")
        identity = QVBoxLayout()
        identity.setSpacing(1)
        identity.addWidget(self._name)
        identity.addWidget(self._email)
        logout = Button(variant="sidebar_flat", icon="logout", icon_size=18)
        logout.setToolTip(t("nav.logout"))
        logout.clicked.connect(self.logout_requested)
        user_row = QHBoxLayout()
        user_row.setContentsMargins(10, 0, 0, 0)
        user_row.setSpacing(12)
        user_row.addWidget(avatar)
        user_row.addLayout(identity, 1)
        self._identity_layout = identity
        self._avatar = avatar
        user_row.addWidget(logout)
        root.addLayout(user_row)
        self._logout = logout

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(Qt.NoBrush)
        side = -1 if self.isRightToLeft() else 1
        center = QPointF(self.width() / 2 + side * self.width() * 0.45, self.height() * 0.58)
        painter.setPen(QPen(theme.color("hero_ring", 0.9), 34))
        painter.drawEllipse(center, self.width() * 0.62, self.width() * 0.62)

    def _add_section(self, layout: QVBoxLayout, key: str) -> None:
        wrapper = QWidget()
        inner = QHBoxLayout(wrapper)
        inner.setContentsMargins(10, 0, 0, 4)
        label = Text(key, role="section", on="sidebar")
        inner.addWidget(label)
        layout.addWidget(wrapper)
        self._section_labels.append(wrapper)

    def _add_item(self, layout: QVBoxLayout, key: str, icon: str, text_key: str) -> None:
        item = NavItem(key, icon, text_key)
        item.clicked.connect(self.navigate)
        self._items[key] = item
        layout.addWidget(item)

    def set_compact(self, compact: bool) -> None:
        if self._compact == compact:
            return
        self._compact = compact
        self.setFixedWidth(76 if compact else SIDEBAR_WIDTH)
        self._root_layout.setContentsMargins(8 if compact else 18, 18 if compact else 30, 8 if compact else 18, 16 if compact else 24)
        self._brand_name.setVisible(not compact)
        self._brand_tagline.setVisible(not compact)
        self._logo.set_logo_size(LOGO_SIZE_COMPACT if compact else LOGO_SIZE)
        self._brand_layout.setContentsMargins(0 if compact else 10, 0, 0, 0)
        for section in self._section_labels:
            section.setVisible(not compact)
        for item in list(self._items.values()) + [self._help_item]:
            item._label.setVisible(not compact)
            item.layout().setContentsMargins(0 if compact else 16, 0, 0 if compact else 16, 0)
            item.layout().setSpacing(0 if compact else 14)
            item.setToolTip(item._label.text() if compact else "")
        # a layout has no setVisible(): hide the widgets it holds (this call used to crash the app)
        self._name.setVisible(not compact)
        self._email.setVisible(not compact)
        self._avatar.setVisible(not compact)
        self._logout.setVisible(True)
        self._logout.setToolTip("Log out")

    def set_active(self, key: Optional[str]) -> None:
        for item_key, item in self._items.items():
            item.set_active(item_key == key)

    def set_user(self, user: UserProfile) -> None:
        self._avatar_text.set_plain(user.initials)
        self._name.set_plain(user.name)
        self._email.set_plain(user.email)
