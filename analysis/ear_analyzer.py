import math
import time
from collections import deque


def euclidean_distance(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def calculate_ear(eye_points):
    if eye_points is None or len(eye_points) != 6:
        raise ValueError("calculate_ear expects exactly 6 (x, y) points.")

    p1, p2, p3, p4, p5, p6 = eye_points

    vertical_1 = euclidean_distance(p2, p6)
    vertical_2 = euclidean_distance(p3, p5)
    horizontal = euclidean_distance(p1, p4)

    if horizontal == 0:
        return 0.0

    return (vertical_1 + vertical_2) / (2.0 * horizontal)


def calculate_avg_ear(landmarks):
    left_ear = calculate_ear(landmarks["left_eye"])
    right_ear = calculate_ear(landmarks["right_eye"])
    avg_ear = (left_ear + right_ear) / 2.0
    return left_ear, right_ear, avg_ear


class BlinkCounter:
    def __init__(self, ear_threshold=0.25, consecutive_frames=2, window_seconds=60):
        self.ear_threshold = ear_threshold
        self.consecutive_frames = consecutive_frames
        self.window_seconds = window_seconds

        self._low_ear_streak = 0
        self._total_blinks = 0
        self._blink_timestamps = deque()

    def update(self, avg_ear, timestamp=None):
        if timestamp is None:
            timestamp = time.time()

        blink_completed = False

        if avg_ear < self.ear_threshold:
            self._low_ear_streak += 1
        else:
            if self._low_ear_streak >= self.consecutive_frames:
                self._total_blinks += 1
                self._blink_timestamps.append(timestamp)
                blink_completed = True
            self._low_ear_streak = 0

        self._drop_old_timestamps(timestamp)
        return blink_completed

    def _drop_old_timestamps(self, now):
        cutoff = now - self.window_seconds
        while self._blink_timestamps and self._blink_timestamps[0] < cutoff:
            self._blink_timestamps.popleft()

    @property
    def total_blinks(self):
        return self._total_blinks

    @property
    def blinks_per_minute(self):
        count_in_window = len(self._blink_timestamps)
        return count_in_window * (60.0 / self.window_seconds)

    def reset(self):
        self._low_ear_streak = 0
        self._total_blinks = 0
        self._blink_timestamps.clear()


class EyeFatigueAnalyzer:
    def __init__(self, ear_threshold=0.25, consecutive_frames=2, window_seconds=60):
        self.blink_counter = BlinkCounter(
            ear_threshold=ear_threshold,
            consecutive_frames=consecutive_frames,
            window_seconds=window_seconds,
        )

    def process(self, landmarks, timestamp=None):
        left_ear, right_ear, avg_ear = calculate_avg_ear(landmarks)
        blink_detected = self.blink_counter.update(avg_ear, timestamp)

        return {
            "left_ear": round(left_ear, 4),
            "right_ear": round(right_ear, 4),
            "avg_ear": round(avg_ear, 4),
            "blink_detected": blink_detected,
            "total_blinks": self.blink_counter.total_blinks,
            "blinks_per_minute": round(self.blink_counter.blinks_per_minute, 2),
        }

    def set_threshold(self, new_threshold):
        self.blink_counter.ear_threshold = new_threshold


def _make_dummy_eye(openness):
    return [
        (0, 10),
        (10, 10 - openness),
        (20, 10 - openness),
        (30, 10),
        (20, 10 + openness),
        (10, 10 + openness),
    ]


def _dummy_landmarks(openness):
    eye = _make_dummy_eye(openness)
    return {"left_eye": eye, "right_eye": eye}


if __name__ == "__main__":
    openness_sequence = [4, 4, 4, 1, 1, 4, 4, 4, 4, 1, 1, 4, 4]

    analyzer = EyeFatigueAnalyzer(ear_threshold=0.25, consecutive_frames=2)

    t = time.time()
    for i, openness in enumerate(openness_sequence):
        landmarks = _dummy_landmarks(openness)
        result = analyzer.process(landmarks, timestamp=t + i)
        print(f"frame {i:2d} | avg_ear={result['avg_ear']:.3f} | "
              f"blink_detected={result['blink_detected']} | "
              f"total_blinks={result['total_blinks']} | "
              f"blinks_per_minute={result['blinks_per_minute']}")

    print("\nExpected: 2 blinks detected across the sequence above.")
