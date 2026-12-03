"""Make the window fit the screen it opens on.

Qt already applies Windows' display scaling (125 %, 150 %...), but the layouts were designed for a
1360x860 window. On a laptop at 150 % that is larger than the usable screen, so the whole UI is
shrunk with Qt's own scale factor until it fits. Qt reads that factor only at start-up, so the first
launch on a new screen measures it, remembers it, and restarts itself once.
"""
import os
import subprocess
import sys
from typing import Optional

DESIGN_WIDTH = 1360
DESIGN_HEIGHT = 860
MIN_SCALE = 0.55
MAX_SCALE = 1.0
RESTART_GUARD = "SMARTEYE_SCALE_APPLIED"


def fit_scale(avail_width: float, avail_height: float, applied_factor: float = 1.0) -> float:
    """Factor (0.55-1.0) that lets the design size fit. avail_* are what Qt reports right now."""
    base_w, base_h = avail_width * applied_factor, avail_height * applied_factor  # size at factor 1.0
    needed = min(base_w * 0.98 / DESIGN_WIDTH, base_h * 0.96 / DESIGN_HEIGHT)
    return round(max(MIN_SCALE, min(MAX_SCALE, needed)), 2)


def apply_saved_scale(saved: float) -> None:
    """Call before QApplication is created."""
    if "QT_SCALE_FACTOR" in os.environ or not (MIN_SCALE <= saved < MAX_SCALE):
        return
    os.environ["QT_SCALE_FACTOR"] = f"{saved:.2f}"


def current_factor() -> float:
    try:
        return float(os.environ.get("QT_SCALE_FACTOR", "1.0"))
    except ValueError:
        return 1.0


def target_scale(screen) -> Optional[float]:
    """The factor this screen needs, or None when the current one is already right."""
    geometry = screen.availableGeometry()
    current = current_factor()
    target = fit_scale(geometry.width(), geometry.height(), current)
    return target if abs(target - current) > 0.04 else None


def restart_with_scale(scale: float) -> bool:
    """Relaunch this program once with the new factor. Returns True when the caller should exit."""
    if os.environ.get(RESTART_GUARD):
        return False
    env = dict(os.environ, QT_SCALE_FACTOR=f"{scale:.2f}", **{RESTART_GUARD: "1"})
    args = [sys.executable] + (sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv)
    try:
        subprocess.Popen(args, env=env)
    except OSError:
        return False
    return True
