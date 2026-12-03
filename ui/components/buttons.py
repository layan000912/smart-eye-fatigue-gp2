from typing import Optional

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QPushButton

from ui.components.icons import icon_pixmap
from ui.components.text import Translatable, repolish
from ui.styles.theme import theme
from ui.translations.translator import translator


class Button(Translatable, QPushButton):
    def __init__(
        self,
        key: Optional[str] = None,
        variant: str = "secondary",
        icon: Optional[str] = None,
        trailing_icon: bool = False,
        icon_size: int = 18,
        parent=None,
        **values,
    ):
        super().__init__(parent)
        self._icon_name = icon
        self._trailing = trailing_icon
        self._icon_size = icon_size
        self.setProperty("variant", variant)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        theme.changed.connect(self._refresh_icon)
        translator.language_changed.connect(self._refresh_direction)
        if key:
            self.bind(key, **values)
        self._refresh_icon()
        self._refresh_direction()

    def _apply_text(self, text: str) -> None:
        self.setText(text)

    def set_variant(self, variant: str) -> None:
        self.setProperty("variant", variant)
        repolish(self)
        self._refresh_icon()

    def set_icon_name(self, name: Optional[str]) -> None:
        self._icon_name = name
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        if not self._icon_name:
            self.setIcon(QIcon())
            return
        palette = theme.palette
        variant = self.property("variant")
        if variant == "primary":
            color = palette.on_primary
        elif variant == "sidebar_flat":
            color = palette.sidebar_text
        elif variant == "icon":
            color = palette.text_muted
        else:
            color = palette.secondary_text
        self.setIcon(QIcon(icon_pixmap(self._icon_name, color, self._icon_size)))
        self.setIconSize(QSize(self._icon_size, self._icon_size))

    def _refresh_direction(self, *_args) -> None:
        if self._trailing:
            self.setLayoutDirection(Qt.LeftToRight if translator.is_rtl else Qt.RightToLeft)
