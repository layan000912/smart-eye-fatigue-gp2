from dataclasses import dataclass, fields

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor

from ui.styles.typography import scaled_px


@dataclass(frozen=True)
class Palette:
    window_bg: str; card_bg: str; card_border: str; card_muted_bg: str
    text: str; text_muted: str; text_faint: str; accent: str; accent_soft: str
    primary: str; primary_hover: str; on_primary: str; secondary_bg: str; secondary_hover: str; secondary_text: str
    input_bg: str; input_border: str; cyan: str; success: str; success_soft: str; warn: str; warn_soft: str
    danger: str; danger_soft: str; teal: str; sidebar_bg: str; sidebar_border: str; sidebar_text: str
    sidebar_text_strong: str; sidebar_section: str; sidebar_active_bg: str; sidebar_accent: str
    hero_bg: str; hero_ring: str; hero_text: str; hero_muted: str; grid_line: str


def _p(**kw):
    return Palette(**kw)

BASE_LIGHT = dict(
    window_bg="#EDF2F6", card_bg="#FBFBFD", card_border="#E3E8EE", card_muted_bg="#EEF2F6",
    text="#1A2336", text_muted="#6B7588", text_faint="#9AA3B2", accent="#1D84CE", accent_soft="#DCE9F5",
    primary="#1C83CD", primary_hover="#1873B6", on_primary="#FFFFFF", secondary_bg="#E2E7ED", secondary_hover="#D6DDE6", secondary_text="#1A2336",
    input_bg="#FFFFFF", input_border="#CBD3DE", cyan="#2BBED9", success="#4CA874", success_soft="#E6F4EC",
    warn="#F0872A", warn_soft="#FBEFE3", danger="#D76A64", danger_soft="#F9E9E7", teal="#35C9A9",
    sidebar_bg="#182135", sidebar_border="#232E47", sidebar_text="#969CA8", sidebar_text_strong="#F4F7FB", sidebar_section="#636D76",
    sidebar_active_bg="#18304C", sidebar_accent="#2A8EDB", hero_bg="#182135", hero_ring="#1B2A45", hero_text="#F5F8FC", hero_muted="#8E96A4", grid_line="#DDE4EC",
)
BASE_DARK = dict(
    window_bg="#0C151B", card_bg="#111F27", card_border="#20343E", card_muted_bg="#172A33",
    text="#E9F1F3", text_muted="#9CB0B7", text_faint="#6C818A", accent="#62C9D7", accent_soft="#15333B",
    primary="#2C9BB8", primary_hover="#39AFCB", on_primary="#FFFFFF", secondary_bg="#1A2B34", secondary_hover="#223842", secondary_text="#E9F1F3",
    input_bg="#0E1A21", input_border="#29414B", cyan="#62D4E0", success="#74C59B", success_soft="#122C22",
    warn="#E2A15A", warn_soft="#332514", danger="#E07C73", danger_soft="#341A19", teal="#67CDBB",
    sidebar_bg="#0A151B", sidebar_border="#182B34", sidebar_text="#91A6AE", sidebar_text_strong="#F2F8FA", sidebar_section="#607780",
    sidebar_active_bg="#12313A", sidebar_accent="#62D4E0", hero_bg="#0A171E", hero_ring="#15323B", hero_text="#F2FAFC", hero_muted="#9FB6BE", grid_line="#263C46",
)

PALETTES = {
    "ocean": _p(**BASE_LIGHT),
    "sage": _p(**{**BASE_LIGHT, "accent":"#5E9B82", "accent_soft":"#E7F3ED", "primary":"#548D76", "primary_hover":"#477B66", "cyan":"#83C8B1", "teal":"#6FB69B", "sidebar_active_bg":"#28483D", "sidebar_accent":"#83C8B1", "hero_bg":"#1A302B", "hero_ring":"#2B4D43"}),
    "lavender": _p(**{**BASE_LIGHT, "accent":"#7B78B9", "accent_soft":"#EEECFA", "primary":"#706DAA", "primary_hover":"#625F98", "cyan":"#9B98D1", "teal":"#7AB8B0", "sidebar_active_bg":"#3A385F", "sidebar_accent":"#9B98D1", "hero_bg":"#24233A", "hero_ring":"#414065"}),
    "rose": _p(**{**BASE_LIGHT, "accent":"#B26E83", "accent_soft":"#F8E9EF", "primary":"#A55F76", "primary_hover":"#914F65", "cyan":"#D59AAF", "teal":"#75B7A7", "sidebar_active_bg":"#4C303B", "sidebar_accent":"#D59AAF", "hero_bg":"#332129", "hero_ring":"#523640"}),
    "sand": _p(**{**BASE_LIGHT, "accent":"#B58A55", "accent_soft":"#F7EFE2", "primary":"#9D7648", "primary_hover":"#8A663D", "cyan":"#D5B27A", "teal":"#77A79A", "sidebar_active_bg":"#4B3B29", "sidebar_accent":"#D5B27A", "hero_bg":"#31271B", "hero_ring":"#4D3E2A"}),
    "midnight": _p(**BASE_DARK),
}

THEME_NAMES = ("ocean", "sage", "lavender", "rose", "sand", "midnight")
TONES = ("accent", "success", "warn", "danger", "text_muted", "text_faint", "teal", "sidebar_text", "sidebar_accent")


def to_qcolor(value: str, alpha: float = 1.0) -> QColor:
    color = QColor(value); color.setAlphaF(alpha); return color


def rgba(value: str, alpha: float) -> str:
    color = QColor(value); return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"


class ThemeManager(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._palette_name = "ocean"
        self._appearance = "light"

    @property
    def mode(self):
        return self._palette_name

    @property
    def palette_name(self):
        return self._palette_name

    @property
    def appearance(self):
        return self._appearance

    @property
    def palette(self):
        if self._appearance == "dark":
            base = dict(BASE_DARK)
            selected = PALETTES.get(self._palette_name, PALETTES["ocean"])
            for key in ("accent", "accent_soft", "primary", "primary_hover", "cyan", "teal", "sidebar_active_bg", "sidebar_accent", "hero_bg", "hero_ring"):
                base[key] = getattr(selected, key)
            return _p(**base)
        if self._palette_name == "midnight":
            base = dict(BASE_LIGHT)
            selected = PALETTES["midnight"]
            for key in ("accent", "accent_soft", "primary", "primary_hover", "cyan", "teal", "sidebar_active_bg", "sidebar_accent", "hero_bg", "hero_ring"):
                base[key] = getattr(selected, key)
            return _p(**base)
        return PALETTES[self._palette_name]

    def set_mode(self, mode: str):
        if mode == "midnight":
            self._palette_name = "ocean"
            self._appearance = "dark"
        elif mode in PALETTES:
            self._palette_name = mode
            self._appearance = "light"
        self.changed.emit()

    def set_palette(self, name: str):
        if name in PALETTES and name != "midnight":
            changed = name != self._palette_name
            self._palette_name = name
            if changed:
                self.changed.emit()

    def set_appearance(self, appearance: str):
        if appearance not in {"light", "dark"}:
            return
        if appearance != self._appearance:
            self._appearance = appearance
            self.changed.emit()

    def toggle_appearance(self):
        self.set_appearance("dark" if self._appearance == "light" else "light")

    def color(self, token: str, alpha: float = 1.0) -> QColor:
        return to_qcolor(getattr(self.palette, token), alpha)

    def stylesheet(self) -> str:
        p=self.palette
        tones="\n".join(f'QLabel[tone="{tone}"] {{ color: {getattr(p,tone)}; }}' for tone in TONES)
        return _STYLESHEET.format(tones=tones, **{f.name:getattr(p,f.name) for f in fields(p)}, accent_a=rgba(p.accent,.35), primary_a=rgba(p.primary,.18), fs12=scaled_px(12), fs13=scaled_px(13), fs14=scaled_px(14))

_STYLESHEET = """
* {{ outline: 0; }}
QWidget {{ background: transparent; color: {text}; }}
QMainWindow, QWidget#Root {{ background: {window_bg}; }}
QToolTip {{ background: {sidebar_bg}; color: {sidebar_text_strong}; border: 0; padding: 6px 8px; }}
QLabel {{ background: transparent; }}
QLabel[role="hero"], QLabel[role="display"], QLabel[role="title"], QLabel[role="heading"], QLabel[role="subheading"], QLabel[role="body_strong"], QLabel[role="value"], QLabel[role="value_small"], QLabel[role="timer"] {{ color: {text}; }}
QLabel[role="body"], QLabel[role="small"], QLabel[role="label"], QLabel[role="small_strong"] {{ color: {text_muted}; }}
QLabel[role="eyebrow"] {{ color: {accent}; }}
QLabel[role="mono_small"] {{ color: {text_faint}; }}
QLabel[on="hero"][role="hero"], QLabel[on="hero"][role="subheading"] {{ color: {hero_text}; }}
QLabel[on="hero"][role="body"] {{ color: {hero_muted}; }}
QLabel[on="hero"][role="mono_small"], QLabel[on="hero"][role="section"] {{ color: {sidebar_section}; }}
QLabel[on="sidebar"][role="body_strong"], QLabel[on="sidebar"][role="subheading"], QLabel[on="sidebar"][role="heading"] {{ color: {sidebar_text_strong}; }}
QLabel[on="sidebar"][role="mono_small"], QLabel[on="sidebar"][role="section"] {{ color: {sidebar_section}; }}
QLabel[on="sidebar"][role="small"] {{ color: {sidebar_text}; }}
{tones}
QFrame#Card, QFrame[card="true"] {{ background: {card_bg}; border: 1px solid {card_border}; border-radius: 20px; }}
QFrame[card="true"][tone="warn"] {{ background: {warn_soft}; border-color: {warn}; }}
QFrame[card="true"][tone="success"] {{ background: {success_soft}; }}
QFrame[card="true"][tone="danger"] {{ background: {danger_soft}; }}
QFrame#Divider {{ background: {card_border}; border: 0; max-height: 1px; min-height: 1px; }}
QFrame#TopBar {{ background: {card_bg}; border: 0; border-bottom: 1px solid {card_border}; }}
QFrame#Sidebar {{ background: {sidebar_bg}; border: 0; }}
QFrame#SidebarDivider {{ background: {sidebar_border}; border: 0; max-height: 1px; min-height: 1px; }}
QFrame#NotificationToast {{ background: {card_bg}; border: 1px solid {accent}; border-radius: 16px; }}
QFrame#NotificationToast[kind="success"] {{ border: 1px solid {success}; }}
QFrame#NotificationToast[kind="error"] {{ border: 1px solid {danger}; }}
QFrame#NotificationToast[kind="warning"] {{ border: 1px solid {warn}; }}
QLabel#ToastTitle {{ color: {text}; font-size: {fs14}px; font-weight: 700; }}
QLabel#ToastBody {{ color: {text_muted}; font-size: {fs12}px; }}
QFrame[navitem="true"] {{ background: transparent; border-radius: 14px; }}
QFrame[navitem="true"]:hover {{ background: rgba(255,255,255,.05); }}
QFrame[navitem="true"][active="true"] {{ background: {sidebar_active_bg}; }}
QFrame#NavIndicator {{ background: {cyan}; border-radius: 2px; }}
QFrame#Avatar {{ background: {sidebar_active_bg}; border-radius: 10px; }}
QFrame#AvatarLight {{ background: {accent_soft}; border-radius: 10px; }}
QFrame#Pill {{ background: {card_muted_bg}; border: 0; border-radius: 12px; }}
QFrame#Field {{ background: {input_bg}; border: 1px solid {input_border}; border-radius: 14px; }}
QFrame#Field[focused="true"] {{ border: 1px solid {accent}; }}
QFrame#Field[error="true"] {{ border: 1px solid {danger}; }}
QFrame#Field QLineEdit {{ background: transparent; border: 0; padding: 0; font-size: {fs14}px; selection-background-color: {accent}; }}
QLineEdit[plain="true"] {{ background: transparent; border: 0; font-size: {fs14}px; color: {text_muted}; padding: 4px 0; }}
QLineEdit[plain="true"]:focus {{ color: {text}; border-bottom: 1px solid {accent}; }}
QPushButton {{ border: 0; border-radius: 12px; padding: 0 22px; min-height: 44px; font-size: {fs13}px; font-weight: 600; }}
QPushButton[variant="primary"] {{ background: {primary}; color: {on_primary}; }}
QPushButton[variant="primary"]:hover {{ background: {primary_hover}; }}
QPushButton[variant="primary"]:disabled {{ background: {secondary_bg}; color: {text_faint}; }}
QPushButton[variant="secondary"] {{ background: {secondary_bg}; color: {secondary_text}; }}
QPushButton[variant="secondary"]:hover {{ background: {secondary_hover}; }}
QPushButton[variant="outline"] {{ background: {card_bg}; color: {text}; border: 1px solid {card_border}; }}
QPushButton[variant="outline"]:hover {{ background: {card_muted_bg}; }}
QPushButton[variant="icon"] {{ background: {card_bg}; border: 1px solid {card_border}; border-radius: 12px; padding: 0; min-height: 38px; min-width: 38px; max-width: 38px; }}
QPushButton[variant="icon"]:hover {{ background: {card_muted_bg}; }}
QPushButton[variant="flat"] {{ background: transparent; border: 0; padding: 0; min-height: 30px; }}
QPushButton[variant="tab"] {{ background: transparent; color: {text_muted}; text-align: left; padding: 0 16px; border-radius: 12px; min-height: 42px; font-weight: 600; }}
QPushButton[variant="tab"]:hover {{ background: {card_muted_bg}; }}
QPushButton[variant="tab"][active="true"] {{ background: {accent_soft}; color: {accent}; }}
QPushButton[variant="option"] {{ background: {card_bg}; color: {text}; border: 1px solid {card_border}; border-radius: 14px; min-height: 56px; text-align: left; padding: 0 18px; }}
QPushButton[variant="option"]:hover {{ background: {card_muted_bg}; }}
QPushButton[variant="option"][active="true"] {{ border: 1px solid {accent}; background: {accent_soft}; color: {accent}; }}
QPushButton[variant="option"][palette_key="ocean"] {{ border-left: 5px solid #1D84CE; }}
QPushButton[variant="option"][palette_key="sage"] {{ border-left: 5px solid #5E9B82; }}
QPushButton[variant="option"][palette_key="lavender"] {{ border-left: 5px solid #7B78B9; }}
QPushButton[variant="option"][palette_key="rose"] {{ border-left: 5px solid #B26E83; }}
QPushButton[variant="option"][palette_key="sand"] {{ border-left: 5px solid #B58A55; }}
QComboBox, QSpinBox, QDoubleSpinBox {{ background: {input_bg}; color: {text}; border: 1px solid {input_border}; border-radius: 12px; min-height: 42px; padding: 0 12px; }}
QLineEdit#SmtpInput, QLineEdit#FormInput {{ background: {input_bg}; color: {text}; border: 1px solid {input_border}; border-radius: 12px; min-height: 40px; padding: 0 12px; font-size: {fs14}px; selection-background-color: {accent}; }}
QLineEdit#SmtpInput:focus, QLineEdit#FormInput:focus {{ border: 1px solid {accent}; }}
QComboBox QAbstractItemView {{ background: {card_bg}; color: {text}; border: 1px solid {card_border}; selection-background-color: {accent_soft}; selection-color: {accent}; }}
QSlider#TextSizeSlider {{ min-height: 28px; }}
QSlider#TextSizeSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {input_border}; }}
QSlider#TextSizeSlider::sub-page:horizontal {{ height: 6px; border-radius: 3px; background: {accent}; }}
QSlider#TextSizeSlider::handle:horizontal {{ width: 20px; height: 20px; margin: -8px 0; border-radius: 10px; background: {accent}; border: 3px solid {card_bg}; }}
QSlider#TextSizeSlider::handle:horizontal:hover {{ background: {primary_hover}; }}
QScrollArea {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 8px 2px; }}
QScrollBar::handle:vertical {{ background: {card_border}; min-height: 30px; border-radius: 5px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""

theme = ThemeManager()
