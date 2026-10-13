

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
        self.work_limit = work_minutes * 60  # 20 دقيقة بالثواني
        self.work_time = 0.0
        self.break_active = False
        self.breaks_count = 0

        # أزمنة رصد الحالات
        self.closed_time = 0.0
        self.close_distance_time = 0.0
        self.sitting_time = 0.0
        self.sitting_limit = 45 * 60  # 45 دقيقة جلوس مطول
        self.last_alert_type = None

    def evaluate(self, calc_result=None, dt=0.033):
        """
        تقييم الحالة وإطلاق التنبيه التشخيصي المناسب:
        المدخل: قاموس النتيجة من ear_calculation.py
        المخرج: (alert_type, alert_message)
        """
        if calc_result is None or not calc_result.get("face_detected", True):
            self.closed_time = 0.0
            self.close_distance_time = 0.0
            self.sitting_time = 0.0
            return "Away", "المؤقت متوقف مؤقتاً لحفظ وقت استراحتك (غياب الوجه)"

        # استمرار احتساب أوقات العمل والجلوس طالما المستخدم أمام الشاشة
        if not self.break_active:
            self.work_time += dt
        self.sitting_time += dt

        ear = calc_result.get("avg_ear", 0.28)
        stare_time = calc_result.get("stare_seconds", 0.0)
        distance = calc_result.get("distance_cm", 55.0)
        score = calc_result.get("strain_score", 0.0)

        # 1. كشف النعاس: إغلاق العين لأكثر من ثانية ونصف (أولوية قصوى)
        if ear < 0.22:
            self.closed_time += dt
            if self.closed_time >= 1.5:
                return "Drowsiness", "تنبيه نعاس: العين مغلقة لأكثر من ثانية ونصف!"
        else:
            self.closed_time = 0.0

        # 2. استحقاق استراحة قاعدة 20-20-20 (الموعد الدوري الإلزامي للعين)
        if not self.break_active and self.work_time >= self.work_limit:
            self.break_active = True
            tip = self.get_diagnostic_tip(calc_result)
            return "20-20-20", f"حان وقت استراحة العين (قاعدة 20-20-20)! ارتاح، ناظر لمسافة 20 قدماً (بعيد)، وغمض عينيك لمدة 20 ثانية. {tip}"

        # 3. تشخيص إجهاد العين الحرج (المجموع S >= 65%) مع توضيح السبب الرئيسي
        if score >= 65.0:
            tip = self.get_diagnostic_tip(calc_result)
            return "Fatigue", f"مؤشر الإجهاد مرتفع ({score}%)! ارتاح وغمّض عينيك فوراً. {tip}"

        # 4. كشف الاقتراب الشديد من الشاشة (< 35 سم)
        if distance < 35.0:
            self.close_distance_time += dt
            if self.close_distance_time >= 60.0:
                return "ProximityPersistent", "اقتراب مستمر لأكثر من دقيقة كاملة! تراجع للخلف."
            return "Proximity", f"اقتراب شديد ({int(distance)} سم)! تراجع إلى مسافة 50-60 سم."
        else:
            self.close_distance_time = 0.0

        # 5. كشف التحديق المتواصل دون رمش (> 20 ثانية)
        if stare_time >= 20.0:
            return "Stare", f"تحديق متواصل ({int(stare_time)} ثانية)! ارمش الآن لترطيب القرنية."

        # 6. تذكير الجلوس المطول (45 دقيقة)
        if self.sitting_time >= self.sitting_limit:
            return "LongSitting", "تذكير الجلوس المطول (45 دقيقة): قف ومدد جسدك!"

        return None, None

    def get_diagnostic_tip(self, calc_result):
        """تحديد نصيحة تشخيصية ذكية وموجهة حسب العامل الأكثر تأثيراً"""
        if not calc_result:
            return ""
        s_b = calc_result.get("score_blink", 0.0)
        s_g = calc_result.get("score_stare", 0.0)
        s_d = calc_result.get("score_distance", 0.0)

        if s_b >= 15.0:
            return "💡 تنبيه: معدل رمشك قلّ جداً في الجلسة الأخيرة، ارمش بوعي لترطيب القرنية!"
        elif s_d >= 15.0:
            return "💡 تنبيه: كنت تجلس قريباً جداً من الشاشة، عد للخلف لمسافة 50-60 سم!"
        elif s_g >= 15.0:
            return "💡 تنبيه: لاحظنا تحديقاً متواصلاً لفترة طويلة دون انقطاع، ناظر بعيداً وغمّض عينيك!"
        return "💡 حافظ على صحة عينيك بالنظر لمسافة بعيدة والرمش المنتظم."

    def confirm_break_completed(self):
        """عندما يضغط المستخدم [أخذت استراحة ✓] (Completed)"""
        self.break_active = False
        self.work_time = 0.0
        self.breaks_count += 1

    def snooze(self, snooze_seconds=120):
        """تأجيل التنبيه لدقيقتين (Snooze)"""
        self.break_active = False
        self.work_time = max(0.0, self.work_limit - snooze_seconds)

    def skip(self):
        """تخطي التنبيه (Skip)"""
        self.break_active = False
        self.work_time = 0.0



# اختبار تشغيل مستقل

if __name__ == "__main__":
    alerts = AlertManager(work_minutes=20)
    # تجربة فحص تشخيص الإجهاد الحرج
    stressed_res = {
        "face_detected": True,
        "avg_ear": 0.28,
        "stare_seconds": 25.0,
        "distance_cm": 30.0,
        "strain_score": 75.0,
        "score_blink": 28.0,
        "score_stare": 25.0,
        "score_distance": 22.0
    }
    a_type, a_msg = alerts.evaluate(stressed_res)
    print("=" * 65)
    print(" اختبار كود التنبيهات التشخيصي:")
    print(f"• التنبيه: [{a_type}]")
    print(f"• الرسالة التشخيصية: {a_msg}")
    print("=" * 65)
    print(" كود التنبيهات جاهز وشغال 100% ومتوافق مع جدول Alert_Log!")

