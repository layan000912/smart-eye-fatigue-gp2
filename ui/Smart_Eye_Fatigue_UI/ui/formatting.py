from datetime import datetime
from typing import Optional

from PyQt5.QtCore import QDateTime, QLocale

from ui.translations.translator import translator

_WESTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def duration_text(total_seconds: Optional[int]) -> str:
    if total_seconds is None:
        return "—"
    minutes, seconds = divmod(int(total_seconds), 60)
    if minutes == 0:
        return f"{seconds}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def minutes_text(minutes: Optional[float]) -> str:
    return "—" if minutes is None else duration_text(int(minutes * 60))


def clock_text(total_seconds: Optional[int]) -> str:
    if total_seconds is None:
        return "—"
    minutes, seconds = divmod(int(total_seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"


def time_of_day_key(now: Optional[datetime] = None) -> str:
    hour = (now or datetime.now()).hour
    if hour < 12:
        return "greeting.morning"
    return "greeting.afternoon" if hour < 18 else "greeting.evening"



def datetime_text(value: datetime, pattern: str) -> str:
    locale = QLocale(QLocale.Arabic if translator.is_rtl else QLocale.English)
    return locale.toString(QDateTime.fromSecsSinceEpoch(int(value.timestamp())), pattern).translate(_WESTERN_DIGITS)
