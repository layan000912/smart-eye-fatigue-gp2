from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication

from ui.translations.ar import STRINGS as AR
from ui.translations.en import STRINGS as EN

CATALOGS = {"en": EN, "ar": AR}
LANGUAGE_NAMES = {"en": "English", "ar": "العربية"}


class Translator(QObject):
    language_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._language = "en"

    @property
    def language(self) -> str:
        return self._language

    @property
    def is_rtl(self) -> bool:
        return self._language == "ar"

    def set_language(self, language: str) -> None:
        if language not in CATALOGS or language == self._language:
            return
        self._language = language
        app = QApplication.instance()
        if app is not None:
            app.setLayoutDirection(Qt.RightToLeft if self.is_rtl else Qt.LeftToRight)
        self.language_changed.emit(language)

    def t(self, key: str, **values) -> str:
        text = CATALOGS[self._language].get(key) or EN.get(key) or key
        return text.format(**values) if values else text


translator = Translator()


def t(key: str, **values) -> str:
    return translator.t(key, **values)
