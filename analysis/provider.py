"""Real camera source for the UI.

The UI asks for a reading once per second, but blink detection needs the camera to be
read at normal video rate (EAR must stay below the threshold for consecutive frames).
So a background thread reads and analyses every frame, and `latest()` returns a summary
of everything seen since the previous call. The team's Camera / LandmarkExtractor /
EyeFatigueAnalyzer are used unchanged.
"""
import math
import os
import threading
import time
from collections import deque
from statistics import median
from typing import Optional

from analysis.ear_analyzer import EyeFatigueAnalyzer
from camera.camera import Camera
from models.monitoring import MonitoringUnavailableError
try:
    # Keep the analysis module importable for unit tests and diagnostics even when
    # MediaPipe is not installed. Real startup reports a clear dependency error.
    from processing.landmark_extractor import LandmarkExtractor
except Exception as exc:  # pragma: no cover - depends on environment
    LandmarkExtractor = None
    _LANDMARK_IMPORT_ERROR = exc
else:
    _LANDMARK_IMPORT_ERROR = None

# A webcam can deliver no frames for a moment (warm-up, power saving). Only report a
# disconnection when no frame has arrived for this long.
MAX_NO_FRAME_SECONDS = 5.0

# ---- blink rate -------------------------------------------------------------
# Do not invent a normal blink rate during warm-up. Until 30 seconds of actual
# face-tracking time have elapsed, the blink-rate factor is marked unavailable.
WARMUP_SECONDS = 30.0
RATE_WINDOW_SECONDS = 60.0

# ---- per-user blink threshold ------------------------------------------------
# Open-eye EAR differs a lot between people. With a fixed threshold, a user whose open
# eyes sit just above it gets landmark noise counted as blinks. The blink threshold is
# therefore lowered to CLOSE_RATIO of the user's own open-eye EAR (a high percentile of
# recent frames, so blinks do not drag it down). The Settings threshold stays the upper
# limit: calibration only ever lowers it.
CALIBRATION_MIN_FRAMES = 30      # about one second of video before calibrating
BASELINE_FRAMES = 900            # about 30 seconds of recent frames
BASELINE_PERCENTILE = 0.8
CLOSE_RATIO = 0.75
MIN_BLINK_THRESHOLD = 0.12
RECALIBRATE_EVERY_FRAMES = 15

# ---- distance estimate ------------------------------------------------------
# Distance from the screen is estimated from the pixel distance between the eye centres
# with the pinhole-camera model:  distance = IPD * focal_px / ipd_px.
# It is an ESTIMATE (typical adult IPD and typical laptop-webcam field of view); tune the
# two constants below if your measurements differ from a tape measure.
USE_DISTANCE_ESTIMATE = True
def _positive_env_float(name: str, default: float) -> float:
    try:
        value = float(os.environ.get(name, default))
        return value if math.isfinite(value) and value > 0 else default
    except (TypeError, ValueError):
        return default


# These are assumptions, not a physical calibration. Users can tune them in .env
# against a tape-measured distance on their own webcam.
ASSUMED_IPD_CM = _positive_env_float("SMART_EYE_ASSUMED_IPD_CM", 6.3)
ASSUMED_HORIZONTAL_FOV_DEG = _positive_env_float("SMART_EYE_CAMERA_FOV_DEG", 65.0)
MIN_DISTANCE_CM, MAX_DISTANCE_CM = 20.0, 120.0
DISTANCE_SMOOTHING = 0.3  # EMA weight of the newest reading


def _centre(points):
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


def estimate_distance_cm(landmarks: dict) -> Optional[float]:
    """Screen distance in cm from one frame's eye landmarks (pixel coordinates), or None."""
    try:
        frame_w = landmarks["frame_size"][0]
        (lx, ly), (rx, ry) = _centre(landmarks["left_eye"]), _centre(landmarks["right_eye"])
    except (KeyError, TypeError, IndexError, ZeroDivisionError):
        return None
    values = (frame_w, lx, ly, rx, ry)
    if not all(math.isfinite(float(value)) for value in values) or frame_w <= 0:
        return None
    ipd_px = math.hypot(lx - rx, ly - ry)
    if ipd_px < 1.0 or not 1.0 < ASSUMED_HORIZONTAL_FOV_DEG < 179.0:
        return None
    focal_px = (frame_w / 2.0) / math.tan(math.radians(ASSUMED_HORIZONTAL_FOV_DEG) / 2.0)
    estimate = ASSUMED_IPD_CM * focal_px / ipd_px
    if not math.isfinite(estimate):
        return None
    return max(MIN_DISTANCE_CM, min(MAX_DISTANCE_CM, estimate))


class RealMonitoringSource:
    is_demo = False

    def __init__(self, ear_threshold: float = 0.22):
        self.ear_threshold = ear_threshold
        self._camera: Optional[Camera] = None
        self._extractor: Optional[LandmarkExtractor] = None
        self._analyzer = EyeFatigueAnalyzer(ear_threshold=ear_threshold)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._error: Optional[str] = None
        self._window: list = []
        self._distances: list = []
        self._blink_pending = False
        self._last_result: Optional[dict] = None
        self._blink_times: deque = deque()
        self._prev_total = 0
        # Active-face clock excludes periods when the user leaves the frame. This
        # prevents a 30-second warm-up from completing while no face is visible.
        self._active_face_seconds = 0.0
        self._last_face_at: Optional[float] = None
        self._distance_ema: Optional[float] = None
        self._ear_history: deque = deque(maxlen=BASELINE_FRAMES)
        self._frames_since_calibration = 0
        self.blink_threshold = ear_threshold

    # ---------------- lifecycle ----------------
    def start(self) -> None:
        camera = None
        for index in (0, 1):  # built-in webcams are usually index 0
            candidate = Camera(camera_id=index)
            if candidate.open():
                camera = candidate
                break
            candidate.release()
        if camera is None:
            raise MonitoringUnavailableError("Camera could not be opened.")
        try:
            if LandmarkExtractor is None:
                raise RuntimeError(
                    "MediaPipe is unavailable. Install the project requirements "
                    "with the supported Python version."
                ) from _LANDMARK_IMPORT_ERROR
            self._extractor = LandmarkExtractor()
        except Exception as exc:
            camera.release()
            raise MonitoringUnavailableError(str(exc)) from exc
        self._camera = camera
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="eye-monitor", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        no_frame_since: Optional[float] = None
        while not self._stop_event.is_set():
            try:
                frame = self._camera.capture_frame()
                if frame is None:
                    now = time.monotonic()
                    no_frame_since = no_frame_since or now
                    if now - no_frame_since >= MAX_NO_FRAME_SECONDS:
                        self._error = "Camera disconnected."
                        return
                    time.sleep(0.03)
                    continue
                no_frame_since = None
                landmarks = self._extractor.extract(frame)
                if landmarks is not None:
                    self._on_face(landmarks)
            except Exception as exc:
                self._error = f"Analysis failed: {exc}"
                return
            time.sleep(0.005)

    def _on_face(self, landmarks: dict) -> None:
        result = self._analyzer.process(landmarks)
        self._calibrate(result["avg_ear"])
        now = time.monotonic()
        distance = estimate_distance_cm(landmarks) if USE_DISTANCE_ESTIMATE else None
        with self._lock:
            if self._last_face_at is not None:
                face_gap = now - self._last_face_at
                # Count only continuous tracking intervals; do not count time away.
                if 0.0 < face_gap <= 0.5:
                    self._active_face_seconds += face_gap
            self._last_face_at = now
            active_time = self._active_face_seconds
            new_blinks = result["total_blinks"] - self._prev_total
            self._prev_total = result["total_blinks"]
            for _ in range(max(0, new_blinks)):
                self._blink_times.append(active_time)
            if result.get("blink_detected"):
                self._blink_pending = True
            self._window.append(result)
            if distance is not None:
                self._distances.append(distance)
            self._last_result = result

    def _calibrate(self, avg_ear: float) -> None:
        """Keep the blink threshold matched to this user's open-eye EAR (see CLOSE_RATIO)."""
        self._ear_history.append(avg_ear)
        self._frames_since_calibration += 1
        if (len(self._ear_history) < CALIBRATION_MIN_FRAMES
                or self._frames_since_calibration < RECALIBRATE_EVERY_FRAMES):
            return
        self._frames_since_calibration = 0
        values = sorted(self._ear_history)
        baseline = values[int(BASELINE_PERCENTILE * (len(values) - 1))]
        self.blink_threshold = max(MIN_BLINK_THRESHOLD, min(self.ear_threshold, CLOSE_RATIO * baseline))
        self._analyzer.set_threshold(self.blink_threshold)

    # ---------------- reading ----------------
    def latest(self) -> Optional[dict]:
        if self._error:
            raise MonitoringUnavailableError(self._error)
        with self._lock:
            window, self._window = self._window, []
            distances, self._distances = self._distances, []
            blink, self._blink_pending = self._blink_pending, False
            last = self._last_result
            observed = self._active_face_seconds
            cutoff = observed - RATE_WINDOW_SECONDS
            while self._blink_times and self._blink_times[0] < cutoff:
                self._blink_times.popleft()
            blinks_in_window = len(self._blink_times)
        if not window:
            return None  # no face seen since the last reading

        blink_rate_ready = observed >= WARMUP_SECONDS
        blinks_per_minute = (
            blinks_in_window * 60.0 / min(observed, RATE_WINDOW_SECONDS)
            if blink_rate_ready else None
        )

        if distances:
            sample = median(distances)
            self._distance_ema = sample if self._distance_ema is None else (
                DISTANCE_SMOOTHING * sample + (1 - DISTANCE_SMOOTHING) * self._distance_ema
            )
        # Use the most recent frame for current eye state. Averaging across a whole
        # second can make an already-open eye appear closed after a blink.
        distance_cm = self._distance_ema

        return {
            "avg_ear": last["avg_ear"],
            "left_ear": last["left_ear"],
            "right_ear": last["right_ear"],
            "blink_detected": blink,
            "total_blinks": last["total_blinks"],
            "blinks_per_minute": blinks_per_minute,
            "blink_rate_ready": blink_rate_ready,
            "distance_cm": distance_cm,
            "distance_is_estimated": bool(USE_DISTANCE_ESTIMATE and self._distance_ema is not None),
            "confidence": 1.0,
        }

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            if self._thread.is_alive() and self._camera is not None:
                # Releasing a blocked capture is the best available way to unblock
                # some Windows webcam drivers during shutdown.
                self._camera.release()
                self._thread.join(timeout=1.0)
            self._thread = None
        if self._extractor is not None:
            self._extractor.close()
            self._extractor = None
        if self._camera is not None:
            self._camera.release()
            self._camera = None
