from PyQt5.QtCore import QSettings

BREAK_MINUTES_RANGE = (1, 60)
DEFAULT_BREAK_MINUTES = 5


class Preferences:
    """Per-device UI preferences that live outside the shared database
    (window theme, remembered sign-in, and per-user toggles for optional
    alerts). None of this is session or fatigue data, so it has no place
    in the schema the rest of the team owns.
    """

    def __init__(self):
        self._settings = QSettings("SmartEyeFatigue", "SmartEyeFatigueApp")

    @property
    def remembered_email(self) -> str:
        return self._settings.value("auth/remembered_email", "", type=str)

    def remember_email(self, email: str) -> None:
        self._settings.setValue("auth/remembered_email", email)

    def forget_email(self) -> None:
        self._settings.remove("auth/remembered_email")

    @property
    def palette(self) -> str:
        return self._settings.value("theme/palette", "ocean", type=str)

    @palette.setter
    def palette(self, value: str) -> None:
        self._settings.setValue("theme/palette", value)

    @property
    def appearance(self) -> str:
        return self._settings.value("theme/appearance", "light", type=str)

    @appearance.setter
    def appearance(self, value: str) -> None:
        self._settings.setValue("theme/appearance", value)

    def break_minutes(self, user_id: int) -> int:
        low, high = BREAK_MINUTES_RANGE
        value = self._settings.value(f"user/{user_id}/break_minutes", DEFAULT_BREAK_MINUTES, type=int)
        return max(low, min(high, value))

    def set_break_minutes(self, user_id: int, minutes: int) -> None:
        low, high = BREAK_MINUTES_RANGE
        self._settings.setValue(f"user/{user_id}/break_minutes", max(low, min(high, int(minutes))))

    def brightness_alerts(self, user_id: int) -> bool:
        return self._settings.value(f"user/{user_id}/brightness_alerts", True, type=bool)

    def set_brightness_alerts(self, user_id: int, enabled: bool) -> None:
        self._settings.setValue(f"user/{user_id}/brightness_alerts", bool(enabled))

    def email_alerts(self, user_id: int) -> bool:
        return self._settings.value(f"user/{user_id}/email_alerts", False, type=bool)

    def set_email_alerts(self, user_id: int, enabled: bool) -> None:
        self._settings.setValue(f"user/{user_id}/email_alerts", bool(enabled))

    # ----- background / startup (per device) -----
    @property
    def run_in_background(self) -> bool:
        return self._settings.value("app/run_in_background", True, type=bool)

    @run_in_background.setter
    def run_in_background(self, value: bool) -> None:
        self._settings.setValue("app/run_in_background", bool(value))

    @property
    def tray_hint_shown(self) -> bool:
        return self._settings.value("app/tray_hint_shown", False, type=bool)

    @tray_hint_shown.setter
    def tray_hint_shown(self, value: bool) -> None:
        self._settings.setValue("app/tray_hint_shown", bool(value))

    @property
    def auto_sign_in_user_id(self) -> int:
        return self._settings.value("auth/auto_user_id", 0, type=int)

    def remember_sign_in(self, user_id: int) -> None:
        self._settings.setValue("auth/auto_user_id", int(user_id))

    def forget_sign_in(self) -> None:
        self._settings.remove("auth/auto_user_id")

    @property
    def text_scale(self) -> float:
        return self._settings.value("ui/text_scale", 1.0, type=float)

    @text_scale.setter
    def text_scale(self, value: float) -> None:
        self._settings.setValue("ui/text_scale", float(value))

    # ----- per user -----
    def desktop_notifications(self, user_id: int) -> bool:
        return self._settings.value(f"user/{user_id}/desktop_notifications", True, type=bool)

    def set_desktop_notifications(self, user_id: int, enabled: bool) -> None:
        self._settings.setValue(f"user/{user_id}/desktop_notifications", bool(enabled))

    def auto_monitor(self, user_id: int) -> bool:
        return self._settings.value(f"user/{user_id}/auto_monitor", True, type=bool)

    def set_auto_monitor(self, user_id: int, enabled: bool) -> None:
        self._settings.setValue(f"user/{user_id}/auto_monitor", bool(enabled))

    def weekly_report(self, user_id: int) -> bool:
        return self._settings.value(f"user/{user_id}/weekly_report", True, type=bool)

    def set_weekly_report(self, user_id: int, enabled: bool) -> None:
        self._settings.setValue(f"user/{user_id}/weekly_report", bool(enabled))

    def weekly_last_sent(self, user_id: int) -> str:
        return self._settings.value(f"user/{user_id}/weekly_last_sent", "", type=str)

    def set_weekly_last_sent(self, user_id: int, iso_timestamp: str) -> None:
        self._settings.setValue(f"user/{user_id}/weekly_last_sent", iso_timestamp)

    @property
    def language(self) -> str:
        return self._settings.value("ui/language", "en", type=str)

    @language.setter
    def language(self, value: str) -> None:
        self._settings.setValue("ui/language", value)
