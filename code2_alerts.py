# كود 2: إدارة التنبيهات ومؤقت 20-20-20
# مشروعي - المهمة 4

class Part2_AlertManager:
    def __init__(self, work_minutes=20):
        self.work_limit = work_minutes * 60
        self.work_time = 0.0
        self.break_active = False
        self.breaks_count = 0

        # عدادات الحالات الخاصة
        self.closed_time = 0.0
        self.close_distance_time = 0.0
        self.sitting_time = 0.0
        self.sitting_limit = 45 * 60  # 45 دقيقة

    def evaluate(self, face_detected, ear, ear_threshold, stare_time, distance, score, dt=0.033):
        alert_type = None
        alert_msg = None

        # 1. حالة لو قام المستخدم من أمام الشاشة
        if not face_detected:
            self.closed_time = 0.0
            self.close_distance_time = 0.0
            self.sitting_time = 0.0  # قام ومشى -> يتصفر عداد الجلوس
            return "Away", "المؤقت متوقف مؤقتاً لحفظ وقت استراحتك."

        # 2. فحص النعاس (العين مغلقة أكثر من ثانية ونصف)
        if ear < ear_threshold:
            self.closed_time += dt
            if self.closed_time >= 1.5:
                alert_type = "Drowsiness"
                alert_msg = "تنبيه نعاس: العين مغلقة لأكثر من ثانية ونصف! خذ قسطاً من الراحة."
        else:
            self.closed_time = 0.0

        # 3. فحص التحديق المستمر (20 ثانية)
        if stare_time >= 20.0 and alert_type is None:
            alert_type = "Stare"
            alert_msg = f"تحديق متواصل ({int(stare_time)} ثانية)! ارمش بوعي لترطيب القرنية."

        # 4. فحص الاقتراب المستمر (أقل من 35 سم لمدة دقيقة كاملة)
        if distance < 35.0:
            self.close_distance_time += dt
            if self.close_distance_time >= 60.0 and alert_type is None:
                alert_type = "ProximityPersistent"
                alert_msg = " اقتراب مستمر لأكثر من دقيقة كاملة! تراجع للخلف فوراً لحماية العين."
            elif alert_type is None:
                alert_type = "Proximity"
                alert_msg = f"اقتراب شديد ({int(distance)} سم)! تراجع للخلف لحماية العين."
        else:
            self.close_distance_time = 0.0

        # 5. تذكير الجلوس المطول (45 دقيقة)
        self.sitting_time += dt
        if self.sitting_time >= self.sitting_limit and alert_type is None:
            alert_type = "LongSitting"
            alert_msg = " تذكير الجلوس المطول (45 دقيقة): قف ومدد جسدك وحرك رقبتك لتنشيط الدورة الدموية!"

        # 6. مؤقت قاعدة 20-20-20
        if not self.break_active:
            self.work_time += dt
            if self.work_time >= self.work_limit:
                self.break_active = True
                alert_type = "20-20-20"
                alert_msg = "حان وقت استراحة العين (قاعدة 20-20-20): انظر لمكان بعيد لمدة 20 ثانية!"

        # 7. تنبيه الإجهاد الحرج
        if score >= 65.0 and alert_type is None:
            alert_type = "Fatigue"
            alert_msg = "مؤشر الإجهاد مرتفع جداً! يرجى أخذ استراحة فورية."

        return alert_type, alert_msg

    def get_timer_str(self):
        remaining = max(0, int(self.work_limit - self.work_time))
        return f"{remaining // 60:02d}:{remaining % 60:02d}"

    def confirm_break_completed(self):
        """تستدعيها زميلتي عند ضغط زر [تم] لبدء 20 دقيقة جديدة"""
        self.break_active = False
        self.work_time = 0.0
        self.breaks_count += 1

    def confirm_sitting_break(self):
        """تستدعيها زميلتي عند تمدد المستخدم لتصفير عداد الجلوس (45 دقيقة)"""
        self.sitting_time = 0.0


# تجربة سريعة لكود 2
if __name__ == "__main__":
    alerts = Part2_AlertManager()
    print("المؤقت الحالي لكود 2:", alerts.get_timer_str())
