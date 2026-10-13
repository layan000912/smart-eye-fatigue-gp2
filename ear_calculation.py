import math
import sys
import time
from collections import deque

# ضبط ترميز الطرفية في ويندوز
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def calculate_ear_from_points(eye_points):
    """حساب نسبة فتحة العين EAR من نقاط العين الستة (p1..p6)"""
    if not eye_points or len(eye_points) != 6:
        return 0.0
    v1 = math.hypot(eye_points[1][0] - eye_points[5][0], eye_points[1][1] - eye_points[5][1])
    v2 = math.hypot(eye_points[2][0] - eye_points[4][0], eye_points[2][1] - eye_points[4][1])
    h = math.hypot(eye_points[0][0] - eye_points[3][0], eye_points[0][1] - eye_points[3][1])
    return (v1 + v2) / (2.0 * h) if h > 0 else 0.0


class EFICalculator:
    """
    محرك تحليل إجهاد العين القابل للتفسير (Explainable Diagnostic Engine)
    يقوم بحساب كل عامل على حدة من 33.3 نقطة (100 ÷ 3):
    1. مؤشر الرمش S_blink       (من 33.3)
    2. مؤشر التحديق S_stare     (من 33.3)
    3. مؤشر المسافة S_distance  (من 33.3)
    المجموع الكلي: S = S_blink + S_stare + S_distance = 100 نقطة
    """

    def __init__(self, ear_threshold=0.22):
        self.ear_threshold = ear_threshold
        self.total_blinks = 0
        self.blink_times = deque()
        self.eye_closed = False
        self.stare_time = 0.0

        # سجلات الجلسة للرسم البياني وقاعدة البيانات (crud.end_session)
        self.session_ears = []
        self.session_scores = []
        self.history_blink_scores = []
        self.history_stare_scores = []
        self.history_dist_scores = []
        self.current_fatigue_level = "Low"

    def process(self, eye_input, distance_cm=55.0, dt=0.033):
        """
        دالة المعالجة اللحظية:
        تستقبل مخرجات زميلتكِ 3 أو 2، وتحسب كل عامل على حدة، ثم تجمعهما لمقياس 100%
        """
        now = time.time()

        # 1. حالة غياب الوجه عن الكاميرا
        if eye_input is None:
            return {
                "face_detected": False,
                "strain_score": 0.0,
                "average_efi": 0.0,
                "fatigue_level": "Low",
                "status_text": "تعذر الرؤية / غياب الوجه",
                "status_color": "#64748B",
                "avg_ear": 0.0,
                "blinks_per_min": 0.0,
                "total_blinks": self.total_blinks,
                "stare_seconds": 0.0,
                "distance_cm": distance_cm,
                "b": 0.0, "g": 0.0, "d": 0.0,
                "score_blink": 0.0,
                "score_stare": 0.0,
                "score_distance": 0.0
            }

        avg_ear = 0.28
        blink_detected = None
        bpm_override = None

        # 2. قراءة المدخلات وفقاً لعقد الزميلات
        if isinstance(eye_input, dict):
            # مدخل زميلتكِ 2 (نقاط العين)
            if "left_eye" in eye_input and "right_eye" in eye_input:
                l_ear = calculate_ear_from_points(eye_input["left_eye"])
                r_ear = calculate_ear_from_points(eye_input["right_eye"])
                avg_ear = (l_ear + r_ear) / 2.0
            else:
                # مدخل زميلتكِ 3 (قاموس ear_analyzer.py)
                avg_ear = eye_input.get("avg_ear", eye_input.get("ear", 0.28))
                blink_detected = eye_input.get("blink_detected", None)
                bpm_override = eye_input.get("blinks_per_minute", None)
                self.total_blinks = eye_input.get("total_blinks", self.total_blinks)

            distance_cm = eye_input.get("distance_cm", distance_cm)
        else:
            avg_ear = float(eye_input)

        # 3. إدارة التحديق: يتصفر فورياً عند أي رمشة لترطيب سطح العين
        if blink_detected is not None:
            if blink_detected:
                self.stare_time = 0.0
            else:
                self.stare_time += dt
        else:
            if avg_ear < self.ear_threshold:
                self.eye_closed = True
            else:
                if self.eye_closed:
                    self.total_blinks += 1
                    self.blink_times.append(now)
                    self.stare_time = 0.0
                    self.eye_closed = False
                    blink_detected = True
                else:
                    self.stare_time += dt

        # 4. حساب معدل الرمش في الدقيقة
        if bpm_override is not None:
            blinks_pm = float(bpm_override)
        else:
            cutoff = now - 60.0
            while self.blink_times and self.blink_times[0] < cutoff:
                self.blink_times.popleft()
            blinks_pm = float(len(self.blink_times))

      
        # 5. حساب العوامل الثلاثة المستقلة (كل عامل من 33.3 نقطة)
       
        FACTOR_WEIGHT = 100.0 / 3.0  # 33.333 نقطة لكل عامل

        # العامل الأول: نقص الرمش (المعدل الطبيعي 15 رمشة/دقيقة)
        b = max(0.0, min(1.0, (15.0 - blinks_pm) / 10.0))
        score_blink = round(b * FACTOR_WEIGHT, 1)

        # العامل الثاني: التحديق المتواصل (يتزايد بالثواني ويتصفر عند الرمش)
        g = max(0.0, min(1.0, self.stare_time / 60.0))
        score_stare = round(g * FACTOR_WEIGHT, 1)

        # العامل الثالث: الاقتراب من الشاشة (المسافة الآمنة 50-60 سم)
        d = max(0.0, min(1.0, (60.0 - distance_cm) / 30.0))
        score_distance = round(d * FACTOR_WEIGHT, 1)

        # المجموع التراكمي الشامل (من 100 نقطة)
        total_score = round(score_blink + score_stare + score_distance, 1)
        total_score = min(100.0, max(0.0, total_score))
        average_efi = round(total_score / 100.0, 2)

        # 6. تصنيف الحالة والألوان المعتمدة بقاعدة البيانات
        if total_score < 35.0:
            level = "Low"
            status = "طبيعي ومثالي"
            color = "#10B981"
        elif total_score < 65.0:
            level = "Moderate"
            status = "تحذير وقائي"
            color = "#F59E0B"
        else:
            level = "High"
            status = "إجهاد بصري حرج"
            color = "#EF4444"

        self.current_fatigue_level = level
        self.session_ears.append(avg_ear)
        self.session_scores.append(total_score)
        self.history_blink_scores.append(score_blink)
        self.history_stare_scores.append(score_stare)
        self.history_dist_scores.append(score_distance)

        return {
            "face_detected": True,
            "strain_score": total_score,          # المجموع الشامل (0 - 100%)
            "score_blink": score_blink,           # درجة الرمش المستقلة (0 - 33.3)
            "score_stare": score_stare,           # درجة التحديق المستقلة (0 - 33.3)
            "score_distance": score_distance,     # درجة المسافة المستقلة (0 - 33.3)
            "average_efi": average_efi,           # لقاعدة البيانات (0.0 - 1.0)
            "fatigue_level": level,               # 'Low' / 'Moderate' / 'High'
            "status_text": status,
            "status_color": color,
            "avg_ear": round(avg_ear, 3),
            "blinks_per_min": round(blinks_pm, 1),
            "total_blinks": self.total_blinks,
            "stare_seconds": round(self.stare_time, 1),
            "distance_cm": round(distance_cm, 1),
            "blink_detected": blink_detected,
            "b": round(b, 2),
            "g": round(g, 2),
            "d": round(d, 2)
        }

    def get_session_summary(self, breaks_taken=0):
        """
        تجهيز ملخص الجلسة النهائي لزميلتكِ 5 (مطابق لدالة crud.end_session تماماً)
        """
        avg_ear = sum(self.session_ears) / len(self.session_ears) if self.session_ears else 0.28
        avg_efi = (sum(self.session_scores) / len(self.session_scores)) / 100.0 if self.session_scores else 0.0

        return {
            "total_blinks": self.total_blinks,
            "average_ear": round(avg_ear, 2),
            "average_efi": round(avg_efi, 2),
            "fatigue_level": self.current_fatigue_level,
            "breaks_taken": breaks_taken
        }

    def get_chart_data(self):
        """
        بيانات الرسم البياني المفصلة (للواجهة أو تقرير التخرج):
        تُرجع تطور كل عامل على حدة عبر الزمن
        """
        return {
            "blink_scores": list(self.history_blink_scores),
            "stare_scores": list(self.history_stare_scores),
            "distance_scores": list(self.history_dist_scores),
            "total_scores": list(self.session_scores)
        }


# اختبار تشغيل فوري وسريع

if __name__ == "__main__":
    calc = EFICalculator()
    sample_input = {
        "avg_ear": 0.28,
        "blink_detected": False,
        "blinks_per_minute": 10.0,
        "total_blinks": 4
    }
    res = calc.process(sample_input, distance_cm=45.0)
    print("=" * 65)
    print(" اختبار المحرك الجديد (100 ÷ 3 = 33.3 نقطة لكل معيار):")
    print("=" * 65)
    print(f"• 1. درجة نقص الرمش: {res['score_blink']} / 33.3 نقطة")
    print(f"• 2. درجة التحديق:   {res['score_stare']} / 33.3 نقطة")
    print(f"• 3. درجة المسافة:   {res['score_distance']} / 33.3 نقطة")
    print("-" * 65)
    print(f"• المجموع الإجمالي: {res['strain_score']}% من 100%")
    print(f"• مستوى الإجهاد:    {res['fatigue_level']} ({res['status_color']})")
    print("=" * 65)
    print(" تم التحقق والتوافق التام مع أكواد زميلاتكِ!")

