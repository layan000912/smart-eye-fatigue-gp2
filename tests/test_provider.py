import time

import pytest

import analysis.provider as prov
from models.monitoring import MonitoringUnavailableError


class _Cam:
    def __init__(self, camera_id=0, resolution=None):
        self.i = camera_id

    def open(self):
        return self.i == 1  # index 0 fails, index 1 works

    def capture_frame(self):
        time.sleep(0.01)
        return object()

    def release(self):
        pass


def _ext(pattern):
    t0 = time.monotonic()

    class Ext:
        def extract(self, frame):
            h = 5.0 if pattern(time.monotonic() - t0) else 1.0
            eye = [(0, 10), (10, 10 - h), (20, 10 - h), (30, 10), (20, 10 + h), (10, 10 + h)]
            return {"left_eye": eye, "right_eye": eye}

        def close(self):
            pass

    return Ext


def test_blinks_are_counted_even_when_polled_slowly(monkeypatch):
    monkeypatch.setattr(prov, "Camera", _Cam)
    monkeypatch.setattr(prov, "LandmarkExtractor", _ext(lambda t: (t % 0.5) > 0.15))
    src = prov.RealMonitoringSource(0.22)
    src.start()
    time.sleep(1.6)
    reading = src.latest()
    src.stop()
    assert reading["total_blinks"] >= 2 and reading["blink_detected"] is True


def test_broken_mediapipe_gives_clean_error(monkeypatch):
    class Bad:
        def __init__(self):
            raise AttributeError("no solutions")

    monkeypatch.setattr(prov, "Camera", _Cam)
    monkeypatch.setattr(prov, "LandmarkExtractor", Bad)
    with pytest.raises(MonitoringUnavailableError):
        prov.RealMonitoringSource(0.22).start()


def test_estimate_distance_matches_pinhole_model():
    # 640 px wide frame, 65 deg FOV -> focal ~ 502 px; eyes 63 px apart -> ~50 cm
    eye = lambda cx: [(cx - 10, 240), (cx - 4, 236), (cx + 4, 236), (cx + 10, 240), (cx + 4, 244), (cx - 4, 244)]
    landmarks = {"left_eye": eye(351.5), "right_eye": eye(288.5), "frame_size": (640, 480)}
    assert 47 <= prov.estimate_distance_cm(landmarks) <= 53
    assert prov.estimate_distance_cm({"left_eye": [], "right_eye": []}) is None


def test_blink_rate_is_unavailable_during_warmup(monkeypatch):
    monkeypatch.setattr(prov, "Camera", _Cam)
    monkeypatch.setattr(prov, "LandmarkExtractor", _ext(lambda t: True))
    src = prov.RealMonitoringSource(0.22)
    src.start()
    time.sleep(0.4)
    reading = src.latest()
    src.stop()
    assert reading["blinks_per_minute"] is None
    assert reading["blink_rate_ready"] is False
    # Fake landmarks intentionally omit frame geometry; distance must remain unavailable
    # rather than being replaced with a fabricated 55 cm reading.
    assert reading["distance_cm"] is None
    assert reading["distance_is_estimated"] is False


def test_camera_that_stops_delivering_frames_is_reported(monkeypatch):
    class DeadCam(_Cam):
        def capture_frame(self):
            time.sleep(0.01)
            return None

    monkeypatch.setattr(prov, "Camera", DeadCam)
    monkeypatch.setattr(prov, "LandmarkExtractor", _ext(lambda t: True))
    monkeypatch.setattr(prov, "MAX_NO_FRAME_SECONDS", 0.3)
    src = prov.RealMonitoringSource(0.22)
    src.start()
    time.sleep(0.8)
    with pytest.raises(MonitoringUnavailableError):
        src.latest()
    src.stop()


def _eye_landmarks(openness):
    eye = [
        (0, 10),
        (10, 10 - openness),
        (20, 10 - openness),
        (30, 10),
        (20, 10 + openness),
        (10, 10 + openness),
    ]
    return {"left_eye": eye, "right_eye": eye}


def test_latest_reports_last_frame_eye_state_not_second_average():
    source = prov.RealMonitoringSource(0.22)
    source._on_face(_eye_landmarks(5))
    source._on_face(_eye_landmarks(1))
    source._on_face(_eye_landmarks(1))
    source._on_face(_eye_landmarks(5))

    reading = source.latest()

    assert reading["avg_ear"] == pytest.approx(1 / 3, abs=0.001)
    assert reading["total_blinks"] == 1


def test_blink_threshold_calibrates_to_low_open_eye_ear():
    # This user's open eyes sit at EAR 0.24, close to the 0.22 setting, with landmark noise.
    source = prov.RealMonitoringSource(0.22)
    for i in range(60):
        openness = 3.6 if i % 2 else 3.9  # EAR 0.24 / 0.26
        source._on_face(_eye_landmarks(openness))
    assert source.blink_threshold == pytest.approx(0.75 * 0.26, abs=0.01)
    for i in range(60):  # the same noise no longer produces blinks
        source._on_face(_eye_landmarks(3.0 if i % 3 == 0 else 3.9))  # EAR dips to 0.20
    assert source.latest()["total_blinks"] == 0


def test_calibration_never_raises_the_settings_threshold():
    source = prov.RealMonitoringSource(0.22)
    for _ in range(60):
        source._on_face(_eye_landmarks(6.0))  # wide-open eyes, EAR 0.40
    assert source.blink_threshold == pytest.approx(0.22)


def test_face_warmup_clock_excludes_long_absence(monkeypatch):
    ticks = iter([100.0, 100.1, 105.0, 105.1])
    monkeypatch.setattr(prov.time, "monotonic", lambda: next(ticks))
    source = prov.RealMonitoringSource(0.22)

    for _ in range(4):
        source._on_face(_eye_landmarks(5))

    assert source._active_face_seconds == pytest.approx(0.2, abs=0.001)
