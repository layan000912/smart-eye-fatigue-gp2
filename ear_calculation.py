import time
from collections import deque


def clamp(val, min_val=0.0, max_val=1.0):
    return max(min_val, min(max_val, val))


class EFICalculator:
    """حساب العوامل الثلاثة لإجهاد العين (الرمش، التحديق، المسافة) من 33.3 نقطة لكل عامل."""

    def __init__(self, ear_threshold=0.22):
        self.ear_threshold = ear_threshold
        self.reset()

    def reset(self):
        self.total_blinks = 0
        self.blink_times = deque()
        self.eye_closed = False
        self.stare_time = 0.0
        self.session_ears = []
        self.session_scores = []
        self.history_blink_scores = []
        self.history_stare_scores = []
        self.history_dist_scores = []
        self.interval_scores = []
        self.interval_blink_scores = []
        self.interval_stare_scores = []
        self.interval_distance_scores = []
        self.current_fatigue_level = "Low"

    def reset_interval(self):
        """Start a fresh work interval without erasing whole-session statistics."""
        self.interval_scores.clear()
        self.interval_blink_scores.clear()
        self.interval_stare_scores.clear()
        self.interval_distance_scores.clear()
        self.stare_time = 0.0
        self.eye_closed = False
        self.blink_times.clear()

    def get_20min_factors(self):
        """Return factor averages for the current work interval, not the whole session."""
        n = len(self.interval_scores)
        if n == 0:
            return {"avg_blink_20m": None, "avg_stare_20m": None, "avg_distance_20m": None, "avg_total_20m": None}

        def available_average(values):
            measured = [value for value in values if value is not None]
            return round(sum(measured) / len(measured), 1) if measured else None

        return {
            "avg_blink_20m": available_average(self.interval_blink_scores),
            "avg_stare_20m": available_average(self.interval_stare_scores),
            "avg_distance_20m": available_average(self.interval_distance_scores),
            "avg_total_20m": round(sum(self.interval_scores) / n, 1),
        }

    def _no_face_response(self, distance_cm):
        avgs = self.get_20min_factors()
        return {
            "face_detected": False, "strain_score": 0.0, "average_efi": 0.0,
            "score_blink": 0.0, "score_stare": 0.0, "score_distance": 0.0,
            "fatigue_level": "Low", "status_text": "غياب الوجه (العداد متوقف مؤقتاً)", "status_color": "#64748B",
            "avg_ear": 0.0, "left_ear": 0.0, "right_ear": 0.0,
            "blinks_per_min": 0.0, "total_blinks": self.total_blinks,
            "stare_seconds": round(self.stare_time, 1), "distance_cm": distance_cm, "blink_detected": False,
            "b": 0.0, "g": 0.0, "d": 0.0,
            **avgs,
        }

    def process(self, eye_input, distance_cm=None, dt=0.033, confidence=1.0):
        now = time.time()
        if eye_input is None or confidence < 0.5:
            return self._no_face_response(distance_cm)

        avg_ear, left_ear, right_ear = 0.28, 0.28, 0.28
        blink_detected, bpm_override = None, None
        blink_rate_ready = True

        if isinstance(eye_input, dict):
            if eye_input.get("confidence", confidence) < 0.5:
                return self._no_face_response(distance_cm)
            avg_ear = eye_input.get("avg_ear", eye_input.get("ear", 0.28))
            left_ear = eye_input.get("left_ear", avg_ear)
            right_ear = eye_input.get("right_ear", avg_ear)
            blink_detected = eye_input.get("blink_detected")
            bpm_override = eye_input.get("blinks_per_minute")
            blink_rate_ready = eye_input.get("blink_rate_ready", True)
            self.total_blinks = eye_input.get("total_blinks", self.total_blinks)
            distance_cm = eye_input.get("distance_cm", distance_cm)
        else:
            avg_ear = left_ear = right_ear = float(eye_input)

        # تحديث زمن التحديق المتواصل (يتصفر عند الرمش)
        if blink_detected is not None:
            self.stare_time = 0.0 if blink_detected else self.stare_time + dt
        elif avg_ear < self.ear_threshold:
            self.eye_closed = True
            blink_detected = False
        elif self.eye_closed:
            self.total_blinks += 1
            self.blink_times.append(now)
            self.stare_time = 0.0
            self.eye_closed = False
            blink_detected = True
        else:
            self.stare_time += dt
            blink_detected = False

        # معدل الرمش في الدقيقة
        if bpm_override is not None:
            blinks_pm = float(bpm_override)
            blink_rate_ready = True
        elif blink_rate_ready:
            while self.blink_times and self.blink_times[0] < now - 60.0:
                self.blink_times.popleft()
            blinks_pm = float(len(self.blink_times))
        else:
            blinks_pm = None

        # عوامل متساوية. إذا تعذر قياس عامل (مثل فترة تهيئة الرمش أو مسافة
        # غير معايرة)، نعيد توزيع الوزن على العوامل المقاسة فقط ولا نخترع قيمة.
        weight = 100.0 / 3.0
        b = clamp((15.0 - blinks_pm) / 10.0) if blink_rate_ready and blinks_pm is not None else 0.0
        g = clamp(self.stare_time / 60.0)
        distance_available = distance_cm is not None
        d = clamp((60.0 - float(distance_cm)) / 30.0) if distance_available else 0.0

        score_blink = round(b * weight, 1)
        score_stare = round(g * weight, 1)
        score_distance = round(d * weight, 1)
        available_factors = [g]
        if blink_rate_ready:
            available_factors.append(b)
        if distance_available:
            available_factors.append(d)
        total_score = clamp(round(sum(available_factors) / len(available_factors) * 100.0, 1), 0.0, 100.0)
        average_efi = round(total_score / 100.0, 2)

        if total_score < 35.0:
            level, status, color = "Low", "طبيعي ومثالي", "#10B981"
        elif total_score < 65.0:
            level, status, color = "Moderate", "تحذيري وقائي", "#F59E0B"
        else:
            level, status, color = "High", "إجهاد حرج - خذ استراحة", "#EF4444"

        self.current_fatigue_level = level
        self.session_ears.append(avg_ear)
        self.session_scores.append(total_score)
        self.history_blink_scores.append(score_blink if blink_rate_ready else None)
        self.history_stare_scores.append(score_stare)
        self.history_dist_scores.append(score_distance if distance_available else None)
        self.interval_scores.append(total_score)
        self.interval_blink_scores.append(score_blink if blink_rate_ready else None)
        self.interval_stare_scores.append(score_stare)
        self.interval_distance_scores.append(score_distance if distance_available else None)

        avgs = self.get_20min_factors()

        return {
            "face_detected": True, "strain_score": total_score, "average_efi": average_efi,
            "score_blink": score_blink, "score_stare": score_stare, "score_distance": score_distance,
            "fatigue_level": level, "status_text": status, "status_color": color,
            "avg_ear": round(avg_ear, 3), "left_ear": round(left_ear, 3), "right_ear": round(right_ear, 3),
            "blinks_per_min": None if blinks_pm is None else round(blinks_pm, 1),
            "blink_rate_ready": blink_rate_ready, "total_blinks": self.total_blinks,
            "stare_seconds": round(self.stare_time, 1),
            "distance_cm": None if distance_cm is None else round(float(distance_cm), 1),
            "blink_detected": blink_detected, "b": round(b, 2), "g": round(g, 2), "d": round(d, 2),
            **avgs,
        }

    def get_session_summary(self, breaks_taken=0, reset_session=False):
        avg_ear = sum(self.session_ears) / len(self.session_ears) if self.session_ears else 0.28
        avg_efi = (sum(self.session_scores) / len(self.session_scores)) / 100.0 if self.session_scores else 0.0
        summary = {
            "total_blinks": self.total_blinks, "average_ear": round(avg_ear, 2),
            "average_efi": round(avg_efi, 2), "fatigue_level": self.current_fatigue_level,
            "breaks_taken": breaks_taken,
        }
        if reset_session:
            self.reset()
        return summary

    def get_chart_data(self):
        return {
            "blink_scores": list(self.history_blink_scores),
            "stare_scores": list(self.history_stare_scores),
            "distance_scores": list(self.history_dist_scores),
            "total_scores": list(self.session_scores),
        }

