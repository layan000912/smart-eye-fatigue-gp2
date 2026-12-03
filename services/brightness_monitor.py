from typing import Optional

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

POLL_MS = 4000
INCREASE_THRESHOLD = 8


class BrightnessMonitor(QObject):
    increased = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)
        self._last_value: Optional[int] = None
        self._available = True

    def start(self) -> None:
        self._last_value = None
        self._available = True
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _poll(self) -> None:
        if not self._available:
            return
        try:
            import screen_brightness_control as sbc

            levels = sbc.get_brightness()
        except Exception:
            self._available = False
            self._timer.stop()
            return
        if not levels:
            return
        value = levels[0]
        if self._last_value is not None and value - self._last_value >= INCREASE_THRESHOLD:
            self.increased.emit(value)
        self._last_value = value
