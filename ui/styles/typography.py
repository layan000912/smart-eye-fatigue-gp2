import re
from dataclasses import dataclass

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QFont

SANS_FAMILIES = ["Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Arial", "DejaVu Sans"]
MONO_FAMILIES = ["JetBrains Mono", "Cascadia Mono", "Consolas", "Menlo", "DejaVu Sans Mono"]

_MIN_TEXT_SCALE, _MAX_TEXT_SCALE = 0.85, 1.4
TEXT_SCALE_PERCENT_RANGE = (round(_MIN_TEXT_SCALE * 100), round(_MAX_TEXT_SCALE * 100))  # slider range
TEXT_SCALE_PERCENT_STEP = 5

_UI_SCALE = 1.0    # shrinks the layout on small screens
_TEXT_SCALE = 1.0  # the reader's own choice from Settings


class _ScaleSignals(QObject):
    changed = pyqtSignal()


scale_signals = _ScaleSignals()


def set_ui_scale(scale: float) -> None:
    """Set a conservative global font scale based on the available screen."""
    global _UI_SCALE
    _UI_SCALE = max(0.82, min(1.0, float(scale)))


def set_text_scale(scale: float) -> None:
    global _TEXT_SCALE
    value = max(_MIN_TEXT_SCALE, min(_MAX_TEXT_SCALE, float(scale)))
    if value != _TEXT_SCALE:
        _TEXT_SCALE = value
        scale_signals.changed.emit()


def text_scale() -> float:
    return _TEXT_SCALE


def scaled_px(size: int) -> int:
    return max(9, round(size * _UI_SCALE * _TEXT_SCALE))

_ARABIC = re.compile(r"[\u0600-\u06FF]")


@dataclass(frozen=True)
class FontRole:
    size: int
    weight: int
    mono: bool = False
    spacing: float = 0.0
    uppercase: bool = False


ROLES = {
    "hero": FontRole(42, QFont.Normal, spacing=-3.0),
    "display": FontRole(30, QFont.Bold, spacing=-1.8),
    "title": FontRole(27, QFont.DemiBold, spacing=-1.2),
    "heading": FontRole(20, QFont.DemiBold, spacing=-0.3),
    "subheading": FontRole(15, QFont.DemiBold),
    "body": FontRole(14, QFont.Normal),
    "body_strong": FontRole(14, QFont.DemiBold),
    "small": FontRole(12, QFont.Normal),
    "small_strong": FontRole(12, QFont.DemiBold),
    "label": FontRole(12, QFont.DemiBold),
    "eyebrow": FontRole(11, QFont.DemiBold, mono=True, spacing=2.0, uppercase=True),
    "section": FontRole(10, QFont.DemiBold, mono=True, spacing=2.0, uppercase=True),
    "value": FontRole(25, QFont.Bold, mono=True, spacing=-0.5),
    "value_small": FontRole(22, QFont.Bold, mono=True, spacing=-0.3),
    "mono_small": FontRole(11, QFont.Normal, mono=True, spacing=1.0),
    "button": FontRole(13, QFont.DemiBold),
    "timer": FontRole(34, QFont.Bold, mono=True, spacing=-1.0),
}


def contains_arabic(text: str) -> bool:
    return bool(_ARABIC.search(text))


def font_for(role: str, text: str = "") -> QFont:
    spec = ROLES[role]
    font = QFont()
    font.setFamilies(MONO_FAMILIES if spec.mono else SANS_FAMILIES)
    font.setPixelSize(scaled_px(spec.size))
    font.setWeight(spec.weight)
    spacing = 0.0 if contains_arabic(text) else spec.spacing
    if spacing:
        font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return font
