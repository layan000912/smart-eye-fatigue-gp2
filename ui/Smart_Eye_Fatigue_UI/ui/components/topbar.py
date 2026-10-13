from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QFrame, QHBoxLayout, QListView, QWidget

from ui.components.buttons import Button
from ui.components.text import Text
from ui.styles.theme import theme
from ui.translations.translator import LANGUAGE_NAMES, t, translator


class ToolbarControls(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self._language = QComboBox()
        self._language.setView(QListView())
        self._language.setFixedWidth(112)
        self._language.setCursor(Qt.PointingHandCursor)
        for code, name in LANGUAGE_NAMES.items():
            self._language.addItem(name, code)
        self._language.currentIndexChanged.connect(self._on_language_selected)

        self._theme_button = Button(variant="icon", icon="moon", icon_size=18)
        self._theme_button.setFixedSize(42, 42)
        self._theme_button.clicked.connect(self._toggle_theme)

        layout.addWidget(self._language)
        layout.addWidget(self._theme_button)
        translator.language_changed.connect(self._sync_language)
        theme.changed.connect(self._sync_theme)
        self._sync_language()
        self._sync_theme()

    def _on_language_selected(self, index: int) -> None:
        translator.set_language(self._language.itemData(index))

    def _sync_language(self, *_args) -> None:
        self._language.blockSignals(True)
        self._language.setCurrentIndex(self._language.findData(translator.language))
        self._language.blockSignals(False)

    def _toggle_theme(self) -> None:
        theme.toggle_appearance()

    def _sync_theme(self) -> None:
        self._theme_button.set_icon_name("sun" if theme.appearance == "dark" else "moon")
        self._theme_button.setToolTip(t("toolbar.theme_light" if theme.appearance == "dark" else "toolbar.theme_dark"))


class TopBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(80)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(52, 0, 52, 0)
        layout.addWidget(Text("topbar.breadcrumb", role="small"))
        layout.addStretch(1)
        layout.addWidget(ToolbarControls())
