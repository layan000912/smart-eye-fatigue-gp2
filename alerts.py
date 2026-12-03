
class AlertManager:
    def __init__(self, work_minutes=20, cooldown_seconds=15.0):
        self.work_limit = work_minutes * 60
        self.sitting_limit = 45 * 60
        self.cooldown_seconds = cooldown_seconds
        self.breaks_count = 0
        self.skipped_streak = 0
        self.reset()

    def reset(self):
        self.work_time = 0.0
        self.break_active = False
        self.closed_time = 0.0
        self.squint_time = 0.0
        self.tilt_time = 0.0
        self.close_distance_time = 0.0
        self.sitting_time = 0.0
        self.cooldown_timer = 0.0
        self.last_alert_type = None

    def _trigger(self, alert_type, message, urgent=False):
        if not urgent and self.last_alert_type == alert_type and self.cooldown_timer > 0:
            return None, None
        self.last_alert_type = alert_type
        self.cooldown_timer = self.cooldown_seconds
        return alert_type, message

    def evaluate(self, calc_result=None, dt=0.033):
        if self.cooldown_timer > 0:
            self.cooldown_timer = max(0.0, self.cooldown_timer - dt)

        # عند غياب الوجه: يتوقف عداد الـ 20 دقيقة مؤقتاً (يحتفظ بقيمته ولا يتصفر) ويكمل عند عودة الوجه
        if not calc_result or not calc_result.get("face_detected", True):
            self.closed_time = self.squint_time = self.tilt_time = self.close_distance_time = self.sitting_time = 0.0
            remaining_min = max(0.0, (self.work_limit - self.work_time) / 60.0)
            return "Away", f"المؤقت متوقف مؤقتاً لغياب الوجه (متبقي {remaining_min:.1f} دقيقة لإكمال الـ 20 دقيقة)"

        # استكمال عداد الـ 20 دقيقة طالما الوجه موجود أمام الكاميرا
        if not self.break_active:
            self.work_time += dt
        self.sitting_time += dt

        ear = calc_result.get("avg_ear", 0.28)
        left_ear = calc_result.get("left_ear", ear)
        right_ear = calc_result.get("right_ear", ear)
        stare = calc_result.get("stare_seconds", 0.0)
        dist = calc_result.get("distance_cm", 55.0)
        score = calc_result.get("strain_score", 0.0)
        score_blink = calc_result.get("score_blink", 0.0)
        blinks_pm = calc_result.get("blinks_per_min", 15.0)
        tip = self.get_diagnostic_tip(calc_result)

        # 1. كشف النعاس (إغلاق العين لأكثر من 1.5 ثانية)
        self.closed_time = self.closed_time + dt if ear < 0.22 else 0.0
        if self.closed_time >= 1.5:
            return self._trigger("Drowsiness", "تنبيه نعاس: العين مغلقة لأكثر من ثانية ونصف", urgent=True)

        # 2. عند اكتمال الـ 20 دقيقة الفعلية: إخراج نتيجة العوامل الثلاثة للـ 20 دقيقة وتنبيه الاستراحة
        if not self.break_active and self.work_time >= self.work_limit:
            self.break_active = True
            b_20 = calc_result.get("avg_blink_20m", score_blink)
            g_20 = calc_result.get("avg_stare_20m", calc_result.get("score_stare", 0.0))
            d_20 = calc_result.get("avg_distance_20m", calc_result.get("score_distance", 0.0))
            tot_20 = calc_result.get("avg_total_20m", score)
            factors_summary = f"[حصيلة الـ 20 دقيقة — الرمش: {b_20}/33.3 | التحديق: {g_20}/33.3 | المسافة: {d_20}/33.3 | المجموع: {tot_20}%]"

            if self.skipped_streak >= 2:
                return self._trigger(
                    "20-20-20",
                    f"تخطيت استراحتين! خذ راحة ضرورية لمدة 20 ثانية الآن. {factors_summary} {tip}",
                    urgent=True,
                )
            return self._trigger(
                "20-20-20",
                f"اكتملت 20 دقيقة عمل! انظر بعيداً لمدة 20 ثانية. {factors_summary} {tip}",
                urgent=True,
            )

        # 3. الإجهاد الحرج عندما يصل المجموع إلى 65% فأكثر
        if score >= 65.0:
            return self._trigger("Fatigue", f"مؤشر الإجهاد مرتفع ({score}%): خذ استراحة للعين. {tip}")

        # 4. الاقتراب من الشاشة (أقل من 35 سم)
        if dist is not None and dist < 35.0:
            self.close_distance_time += dt
            if self.close_distance_time >= 60.0:
                return self._trigger("ProximityPersistent", "اقتراب مستمر لأكثر من دقيقة، تراجع للخلف")
            return self._trigger("Proximity", f"اقتراب شديد ({int(dist)} سم)، ابتعد إلى 50-60 سم")
        self.close_distance_time = 0.0

        # 5. التحديق المتواصل (20 ثانية فأكثر) أو جفاف العين الحاد (نقص الرمش الشديد)
        if stare >= 20.0:
            return self._trigger("Stare", f"تحديق متواصل ({int(stare)} ثانية)، ارمش لترطيب العين")
        if score_blink >= 25.0:
            return self._trigger("Stare", f"جفاف العين: معدل الرمش منخفض جداً ({int(blinks_pm)}/دقيقة)، ارمش عدة مرات")

        # 6. تضييق الجفون للتركيز (Squinting)
        self.squint_time = self.squint_time + dt if 0.22 <= ear <= 0.24 else 0.0
        if self.squint_time >= 5.0:
            return self._trigger("Fatigue", "نلاحظ تضييقاً في جفون العين للتركيز، كبّر حجم الخط أو عدّل الإضاءة")

        # 7. ميلان الرأس وعدم توازن الجلسة (فرق واضح بين فتحة العينين)
        self.tilt_time = self.tilt_time + dt if abs(left_ear - right_ear) >= 0.06 else 0.0
        if self.tilt_time >= 5.0:
            return self._trigger("LongSitting", "وضعية الرأس مائلة أمام الشاشة، اجلس باستقامة لراحة الرقبة والعين")

        # 8. الجلوس المتواصل (45 دقيقة)
        if self.sitting_time >= self.sitting_limit:
            return self._trigger("LongSitting", "مضى 45 دقيقة من الجلوس المتواصل، تحرك قليلاً")

        return None, None

    def get_diagnostic_tip(self, res):
        if not res:
            return ""
        b = res.get("avg_blink_20m", res.get("score_blink", 0)) or 0
        g = res.get("avg_stare_20m", res.get("score_stare", 0)) or 0
        d = res.get("avg_distance_20m", res.get("score_distance", 0)) or 0
        if b >= 15 and b >= g and b >= d:
            return "ملاحظة: معدل الرمش منخفض."
        if d >= 15 and d >= g:
            return "ملاحظة: المسافة قريبة من الشاشة."
        if g >= 15:
            return "ملاحظة: يوجد تحديق متواصل."
        return "حافظ على مسافة مناسبة وارمش بانتظام."

    def confirm_break_completed(self):
        self.break_active = False
        self.work_time = 0.0
        self.breaks_count += 1
        self.skipped_streak = 0

    def snooze(self, snooze_seconds=120):
        self.break_active = False
        self.work_time = max(0.0, self.work_limit - snooze_seconds)
        self.skipped_streak += 1

    def skip(self):
        self.break_active = False
        self.work_time = 0.0
        self.skipped_streak += 1
