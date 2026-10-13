# كود 1: حساب مؤشرات العين ومعادلة الإجهاد S
# مشروعي - المهمة 4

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
        self.total_blinks = 0
        self.blink_times = deque()
        self.eye_closed = False
        self.stare_time = 0.0

    def process(self, ear_input, distance=55.0, dt=0.033):
        # 🔗 الربط مع مخرجات كود زميلة الرؤية في سطرين فقط
        ear = ear_input.get("avg_ear", 0.28) if isinstance(ear_input, dict) else ear_input
        if hasattr(ear_input, "ear"):
            ear = ear_input.ear

        now = time.time()

        # 1. فحص الرمش وتصفير عداد التحديق فور حدوث الرمشة
        if ear < self.ear_threshold:
            self.eye_closed = True
        else:
            if self.eye_closed:
                self.total_blinks += 1
                self.blink_times.append(now)
                self.stare_time = 0.0  # الرمش يصفّر التحديق فوراً
                self.eye_closed = False
            else:
                self.stare_time += dt

        # 2. حساب معدل الرمش في الدقيقة لآخر 60 ثانية
        while self.blink_times and (now - self.blink_times[0]) > 60.0:
            self.blink_times.popleft()
        bpm = float(len(self.blink_times))

        # 3. حساب معادلة مؤشر الإجهاد S
        b = max(0.0, min(1.0, (15.0 - bpm) / 10.0))
        g = max(0.0, min(1.0, self.stare_time / 60.0))
        d = max(0.0, min(1.0, (60.0 - distance) / 30.0))

        score = round(100.0 * (0.40 * b + 0.35 * g + 0.25 * d), 1)

        # 4. تحديد مستوى الإجهاد واللون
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
            "blinks_per_min": int(bpm),
            "total_blinks": self.total_blinks,
            "stare_seconds": round(self.stare_time, 1),
            "distance_cm": round(distance, 1)
        }


# تجربة كود الحساب
if __name__ == "__main__":
    calc = EFICalculator()

    # مثال 1: تمرير فتحة العين كرقم عادي مباشر
    res1 = calc.process(ear_input=0.28, distance=55.0)
    print("نتيجة كود 1:", res1["strain_score"], res1["status_text"])

    # مثال 2: استلام مخرجات زميلة الرؤية بسطر واحد
    friend_result = {"avg_ear": 0.20, "blink_detected": False}
    res2 = calc.process(ear_input=friend_result, distance=50.0)
    print("نتيجة الربط مع زميلتي:", res2["strain_score"], res2["status_text"])
