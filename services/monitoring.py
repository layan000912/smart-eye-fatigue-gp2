"""Create the configured eye-monitoring source. Demo data is opt-in only."""
import logging
import os

from models.monitoring import MonitoringUnavailableError
from services.demo_monitoring import DemoMonitoringSource
from services.env import load_env

log = logging.getLogger(__name__)

def create_monitoring_source(ear_threshold: float):
    load_env()
    demo_enabled = os.environ.get("SMART_EYE_DEMO_MODE", "false").strip().lower() in ("1", "true", "yes", "on")
    if demo_enabled:
        source = DemoMonitoringSource(ear_threshold)
        source.start()
        return source

    try:
        from analysis.provider import RealMonitoringSource
        source = RealMonitoringSource(ear_threshold)
        source.start()
        return source
    except Exception as exc:
        log.warning("Real camera monitoring unavailable; simulated monitoring is disabled.", exc_info=True)
        raise MonitoringUnavailableError(
            "Real camera monitoring could not start. Check camera permissions and MediaPipe installation. "
            "Demo mode can be enabled explicitly with SMART_EYE_DEMO_MODE=true."
        ) from exc
