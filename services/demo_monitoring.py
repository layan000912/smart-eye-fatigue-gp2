import math
import time
from typing import Optional


class DemoMonitoringSource:
    """Synthesizes a smooth, clearly-fake eye-openness signal so the UI and
    the fatigue scoring can be exercised without a working camera. Nothing
    produced here is presented as a real reading; callers must keep using
    ``is_demo`` to label it as such.
    """

    is_demo = True

    def __init__(self, ear_threshold: float = 0.22):
        self.ear_threshold = ear_threshold
        self._started_at: Optional[float] = None

    def start(self) -> None:
        self._started_at = time.monotonic()

    def stop(self) -> None:
        self._started_at = None

    def latest(self) -> dict:
        elapsed = time.monotonic() - (self._started_at or time.monotonic())
        avg_ear = 0.30 + 0.07 * math.sin(elapsed / 6.0)
        if elapsed % 4.2 < 0.12:
            avg_ear = 0.08
        return {
            "avg_ear": round(avg_ear, 3),
            "left_ear": round(avg_ear, 3),
            "right_ear": round(avg_ear, 3),
            "distance_cm": 50.0,
            "confidence": 1.0,
        }
