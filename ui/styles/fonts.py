from pathlib import Path

from PyQt5.QtGui import QFontDatabase

_FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
_FILES = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf")

_loaded = False


def load_bundled_fonts() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    for name in _FILES:
        path = _FONT_DIR / name
        if path.exists():
            QFontDatabase.addApplicationFont(str(path))
