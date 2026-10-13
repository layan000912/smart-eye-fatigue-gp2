# كود 1: حساب مؤشرات العين ومعادلة الإجهاد S
# مشروعي - المهمة 4

import math
import sys
import time
from collections import deque

# ضبط دعم اللغة العربية لشاشة المخرجات
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class EFICalculator:
    def __init__(self, ear_threshold=0.22):
        self.ear_threshold = ear_threshold
        self.stare_time = 0.0
        
        # عداد احتياطي في حال لم تمرر الزميلة معدل الرمش جاهزاً
        self.fallback_blinks = 0
        self.fallback_times = deque()
        self.eye_closed = False

    def process(self, friend_input, distance_cm=55.0, dt=0.033):
        """
        يستقبل مخرجات كود زميلة الرؤية (EyeFatigueAnalyzer) مباشرة:
        - avg_ear
        - blink_detected
        - blinks_per_minute
        - total_blinks
        """
        # 1. استخراج المتغيرات من مخرجات كود زميلتي بمرونة تامة
        if isinstance(friend_input, dict):
            avg_ear = friend_input.get("avg_ear", friend_input.get("ear", 0.28))
            blink_detected = friend_input.get("blink_detected", None)
            bpm = friend_input.get("blinks_per_minute", friend_input.get("blinks_per_min", None))
            total_blinks = friend_input.get("total_blinks", 0)
            distance_cm = friend_input.get("distance_cm", friend_input.get("distance", distance_cm))
        elif hasattr(friend_input, "ear"):
            avg_ear = friend_input.ear
            blink_detected = None
            bpm = None
            total_blinks = 0
            distance_cm = getattr(friend_input, "distance_cm", distance_cm)
        else:
            avg_ear = float(friend_input)
            blink_detected = None
            bpm = None
            total_blinks = 0

        now = time.time()

        # 2. إدارة التحديق والرمش
        # إذا كود زميلتي يرسل هل حدثت رمشة (blink_detected) نعتمد عليه فوراً
        if blink_detected is not None:
            if blink_detected:
                self.stare_time = 0.0  # الرمش يصفّر التحديق فوراً
            else:
                self.stare_time += dt
        else:
            # إذا أرسلت فقط فتحة العين نحسب الرمش والتحديق بأنفسنا
            if avg_ear < self.ear_threshold:
                self.eye_closed = True
            else:
                if self.eye_closed:
                    self.fallback_blinks += 1
                    self.fallback_times.append(now)
                    self.stare_time = 0.0
                    self.eye_closed = False
                else:
                    self.stare_time += dt

        # 3. حساب معدل الرمش في الدقيقة
        if bpm is not None:
            blinks_pm = float(bpm)
        else:
            while self.fallback_times and (now - self.fallback_times[0]) > 60.0:
                self.fallback_times.popleft()
            blinks_pm = float(len(self.fallback_times))
            total_blinks = self.fallback_blinks

        # 4. تطبيق المعادلة الرياضية المعتمدة للمشروع:
        # S = 100 * (0.40 * B + 0.35 * G + 0.25 * D)
        b = max(0.0, min(1.0, (15.0 - blinks_pm) / 10.0))
        g = max(0.0, min(1.0, self.stare_time / 60.0))
        d = max(0.0, min(1.0, (60.0 - distance_cm) / 30.0))

        score = round(100.0 * (0.40 * b + 0.35 * g + 0.25 * d), 1)

        # 5. تصنيف الحالة ومستوى الإجهاد والألوان
        if score < 35.0:
            level = "Low"
            status = "طبيعي ومثالي"
            color = "#10B981"
        elif score < 65.0:
            level = "Moderate"
            status = "تحذير وقائي"
            color = "#F59E0B"
        else:
            level = "High"
            status = "إجهاد بصري حرج"
            color = "#EF4444"

        return {
            "strain_score": score,
            "fatigue_level": level,
            "status_text": status,
            "status_color": color,
            "blinks_per_min": round(blinks_pm, 1),
            "total_blinks": total_blinks,
            "stare_seconds": round(self.stare_time, 1),
            "distance_cm": round(distance_cm, 1),
            "b": round(b, 2),
            "g": round(g, 2),
            "d": round(d, 2)
        }


# اسم بديل لضمان التوافق
Part1_EFICalculator = EFICalculator


# تجربة كود الحساب
if __name__ == "__main__":
    calc = EFICalculator()

    # مثال 1: استلام القاموس الخارج مباشرة من كود زميلتي (EyeFatigueAnalyzer)
    # حالة طبيعية: معدل رمش طبيعي (15) ومسافة مريحة (55 سم)
    friend_output_normal = {
        "left_ear": 0.28,
        "right_ear": 0.28,
        "avg_ear": 0.28,
        "blink_detected": False,
        "total_blinks": 15,
        "blinks_per_minute": 15.0
    }
    res_normal = calc.process(friend_output_normal, distance_cm=55.0)
    print("1. نتيجة حالة طبيعية:", res_normal["strain_score"], "% |", res_normal["status_text"])

    # مثال 2: حالة إجهاد: قل الرمش (3 رمشات) وقرب من الشاشة (30 سم)
    friend_output_fatigued = {
        "avg_ear": 0.22,
        "blink_detected": False,
        "total_blinks": 3,
        "blinks_per_minute": 3.0
    }
    calc.stare_time = 35.0  # تحديق 35 ثانية
    res_fatigued = calc.process(friend_output_fatigued, distance_cm=30.0)
    print("2. نتيجة حالة إجهاد:", res_fatigued["strain_score"], "% |", res_fatigued["status_text"])
