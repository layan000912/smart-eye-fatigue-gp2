from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

ACTION_SNOOZE = "Snooze"
ACTION_SKIP = "Skip"
ACTION_COMPLETED = "Completed"

ALERT_20_20_20 = "20-20-20"
ALERT_FATIGUE = "Fatigue"


@dataclass
class AlertRecord:
    id: int
    alert_type: str
    timestamp: datetime
    user_action: str


@dataclass
class SessionRecord:
    id: int
    started_at: datetime
    ended_at: Optional[datetime]
    total_blinks: int
    average_ear: Optional[float]
    average_efi: Optional[float]
    fatigue_level: Optional[str]
    breaks_taken: int
    alerts: List[AlertRecord] = field(default_factory=list)

    @property
    def duration_minutes(self) -> Optional[float]:
        if self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds() / 60.0

    @property
    def blink_rate(self) -> Optional[float]:
        minutes = self.duration_minutes
        if not minutes or minutes <= 0:
            return None
        return self.total_blinks / minutes
