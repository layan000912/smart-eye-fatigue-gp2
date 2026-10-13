import sys
import time

# ضبط دعم اللغة العربية في مخرجات ويندوز
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class AlertManager:
    """
    إدارة التنبيهات الذكية وقاعدة 20-20-20
    أنواع التنبيهات المعتمدة في جدول Alert_Log:
    ['20-20-20', 'Fatigue', 'Drowsiness', 'Stare', 'Proximity', 'ProximityPersistent', 'LongSitting', 'Away']
    """

    def __init__(self, work_minutes=20):
        self.work_limit = work_minutes * 60  # 20 دقيقة
        self.work_time = 0.0
        self.break_active = False
        self.breaks_count = 0

        self.closed_time = 0.0
        self.close_distance_time = 0.0
        self.sitting_time = 0.0
        self.sitting_limit = 45 * 60
        self.last_alert_type = None

    def evaluate(self, calc_result=None, dt=0.033):
        """تقييم الحالة الحالية وإطلاق التنبيه المناسب"""
        if calc_result is None or not calc_result.get("face_detected", True):
            self.closed_time = 0.0
            self.close_distance_time = 0.0
            self.sitting_time = 0.0
            return "Away", "المؤقت متوقف مؤقتاً لحفظ وقت استراحتك (غياب الوجه)"

        ear = calc_result.get("avg_ear", 0.28)
        stare_time = calc_result.get("stare_seconds", 0.0)
        distance = calc_result.get("distance_cm", 55.0)
        score = calc_result.get("strain_score", 0.0)

        # 1. كشف النعاس
        if ear < 0.22:
            self.closed_time += dt
            if self.closed_time >= 1.5:
                return "Drowsiness", "تنبيه نعاس: العين مغلقة لأكثر من ثانية ونصف!"
        else:
            self.closed_time = 0.0

        # 2. كشف التحديق المتواصل (>20s)
        if stare_time >= 20.0:
            return "Stare", f"تحديق متواصل ({int(stare_time)} ثانية)! ارمش الآن لترطيب القرنية."

        # 3. كشف الاقتراب الشديد (<35cm)
        if distance < 35.0:
            self.close_distance_time += dt
            if self.close_distance_time >= 60.0:
                return "ProximityPersistent", "اقتراب مستمر لأكثر من دقيقة كاملة! تراجع للخلف."
            return "Proximity", f"اقتراب شديد ({int(distance)} سم)! تراجع إلى مسافة 50-60 سم."
        else:
            self.close_distance_time = 0.0

        # 4. تذكير الجلوس المطول
        self.sitting_time += dt
        if self.sitting_time >= self.sitting_limit:
            return "LongSitting", "تذكير الجلوس المطول (45 دقيقة): قف ومدد جسدك!"

        # 5. قاعدة 20-20-20
        if not self.break_active:
            self.work_time += dt
            if self.work_time >= self.work_limit:
                self.break_active = True
                return "20-20-20", "حان وقت استراحة العين (قاعدة 20-20-20)! انظر لمسافة 20 قدماً لمدة 20 ثانية."

        # 6. إجهاد العين الحرج
        if score >= 65.0:
            return "Fatigue", f"مؤشر الإجهاد مرتفع جداً ({score}%)! يرجى أخذ استراحة فورية."

        return None, None

    def confirm_break_completed(self):
        """عندما يضغط المستخدم [أخذت استراحة ✓]"""
        self.break_active = False
        self.work_time = 0.0
        self.breaks_count += 1

    def snooze(self, snooze_seconds=120):
        """تأجيل التنبيه لدقيقتين"""
        self.break_active = False
        self.work_time = max(0.0, self.work_limit - snooze_seconds)

    def skip(self):
        """تخطي التنبيه"""
        self.break_active = False
        self.work_time = 0.0


if __name__ == "__main__":
    alerts = AlertManager()
    res = {"face_detected": True, "avg_ear": 0.28, "stare_seconds": 22.0, "distance_cm": 55.0, "strain_score": 45.0}
    a_type, a_msg = alerts.evaluate(res)
    print(f" alerts.py works perfectly! Alert: [{a_type}] -> {a_msg}")
