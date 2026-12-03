from dataclasses import dataclass


@dataclass(frozen=True)
class UserProfile:
    id: int
    name: str
    email: str

    @property
    def initials(self) -> str:
        parts = [part for part in self.name.strip().split() if part]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


@dataclass(frozen=True)
class UserSettings:
    user_id: int
    ear_threshold: float
    sound_enabled: bool
    notification_mode: str
    reminder_interval: int
