from typing import Optional

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from models.monitoring import MonitoringUnavailableError, SessionSummary
from services.errors import ServiceError
from services.monitoring import create_monitoring_source
from services.session_service import SessionService
from services.brightness_monitor import BrightnessMonitor

TICK_MS = 1000


class SessionController(QObject):
    updated = pyqtSignal()
    state_changed = pyqtSignal()
    alerts_changed = pyqtSignal()
    alert_raised = pyqtSignal(str)
    alert_expired = pyqtSignal(str)
    brightness_increased = pyqtSignal(int)
    failed = pyqtSignal(str)

    def __init__(self, service: SessionService, parent=None):
        super().__init__(parent)
        self.service = service
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._on_tick)
        self._brightness = BrightnessMonitor(self)
        self._brightness.increased.connect(self.brightness_increased)

    def start(self, ear_threshold: float, reminder_interval_minutes: int, brightness_alerts: bool = True) -> bool:
        try:
            source = create_monitoring_source(ear_threshold)
            self.service.start(source, reminder_interval_minutes)
        except MonitoringUnavailableError:
            self.failed.emit("error.camera_unavailable")
            return False
        except ServiceError as exc:
            self.failed.emit(exc.code)
            return False
        self._timer.start()
        if brightness_alerts:
            self._brightness.start()
        self.state_changed.emit()
        self.alerts_changed.emit()
        self.updated.emit()
        return True

    def stop(self) -> Optional[SessionSummary]:
        self._timer.stop()
        self._brightness.stop()
        summary = None
        try:
            summary = self.service.stop()
        except ServiceError as exc:
            self.failed.emit(exc.code)
        self.state_changed.emit()
        self.updated.emit()
        return summary

    def record_break_action(self, alert_type: str, action: str) -> bool:
        stored = False
        try:
            stored = self.service.record_break_action(alert_type, action)
        except ServiceError as exc:
            self.failed.emit(exc.code)
        self.alerts_changed.emit()
        self.updated.emit()
        return stored

    def _on_tick(self) -> None:
        try:
            alert = self.service.tick()
        except MonitoringUnavailableError:
            self.failed.emit("error.camera_disconnected")
            self.stop()
            return
        self.updated.emit()
        expired = self.service.pop_expired_alert()
        if expired is not None:
            self.alerts_changed.emit()
            self.alert_expired.emit(expired)
        if alert is not None:
            self.alert_raised.emit(alert)
