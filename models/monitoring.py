from dataclasses import dataclass
from datetime import datetime
from typing import Optional

LEVEL_LOW = "Low"
LEVEL_MODERATE = "Moderate"
LEVEL_HIGH = "High"
FATIGUE_LEVELS = (LEVEL_LOW, LEVEL_MODERATE, LEVEL_HIGH)


class MonitoringUnavailableError(Exception):
    """Raised when neither a real nor a demo monitoring source can be produced."""


def efi_percent(efi: Optional[float]) -> int:
    if efi is None:
        return 0
    return round(max(0.0, min(float(efi), 1.0)) * 100)


@dataclass
class MonitoringSnapshot:
    timestamp: datetime
    ear: Optional[float]
    eye_closed: Optional[bool]
    blink_count: int
    blink_rate_per_min: Optional[float]
    efi: Optional[float]
    fatigue_level: Optional[str]


@dataclass
class SessionSummary:
    total_blinks: int
    average_ear: Optional[float]
    average_efi: Optional[float]
    fatigue_level: Optional[str]
    breaks_taken: int
