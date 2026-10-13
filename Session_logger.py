
# كود حفظ تقييم الجلسات وقاعدة البيانات: session_logger.py
# مشروع تخرج: نظام حماية العين من إجهاد الشاشات (Eye Care System)
# المهمة 4 — سجل الجلسات التشخيصي اليومي (Session Scorecard & Database Logger)

# يقوم بـ:
# 1. تجميع قراءات دورة الـ 20 دقيقة (الرمش، التحديق، المسافة)
# 2. تقييم كل عامل على حدة من 33.3 نقطة (ممتاز / مقبول / ضعيف)
# 3. حفظ سطر الجلسة تلقائياً في قاعدة بيانات SQLite وملف CSV
# 4. تزويد الواجهة بجدول التقرير اليومي المفصل


import os
import sys
import time
import sqlite3
import csv
from datetime import datetime

# ضبط دعم اللغة العربية في مخرجات ويندوز
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class SessionCycleLogger:
    """
    إدارة وتخزين تقارير جلسات الـ 20 دقيقة
    تحسب أداء المستخدم في كل عامل على حدة وتخزنه في سجل يومي
    """

    def __init__(self, db_filename="eye_care_sessions.db", csv_filename="daily_sessions.csv"):
        self.db_filename = db_filename
        self.csv_filename = csv_filename

        # متغيرات الدورة الحالية (الـ 20 دقيقة الحالية)
        self.cycle_index = 1
        self.cycle_start_time = datetime.now()
        self.cycle_blink_scores = []
        self.cycle_stare_scores = []
        self.cycle_dist_scores = []
        self.cycle_total_scores = []
        self.cycle_alerts = []

        self._init_database()
        self._init_csv()

    def _init_database(self):
        """إنشاء جدول تقارير الجلسات اليومية في SQLite"""
        try:
            with sqlite3.connect(self.db_filename) as conn:
                cur = conn.cursor()
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS daily_session_reports (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_number INTEGER,
                        start_time TEXT,
                        duration_minutes INTEGER,
                        blink_score REAL,
                        blink_rating TEXT,
                        stare_score REAL,
                        stare_rating TEXT,
                        distance_score REAL,
                        distance_rating TEXT,
                        total_score REAL,
                        overall_status TEXT,
                        alerts_count INTEGER,
                        alerts_summary TEXT
                    )
                """)
                conn.commit()
        except Exception as e:
            print(f"[DB Init Error]: {e}")

    def _init_csv(self):
        """إنشاء ملف CSV لفتح السجل في Microsoft Excel"""
        if not os.path.exists(self.csv_filename):
            try:
                with open(self.csv_filename, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        "رقم الجلسة", "وقت البدء", "المدة (دقيقة)",
                        "مؤشر الرمش (من 33.3)", "تقييم الرمش",
                        "مؤشر التحديق (من 33.3)", "تقييم التحديق",
                        "مؤشر المسافة (من 33.3)", "تقييم المسافة",
                        "المجموع الكلي (من 100)", "الحالة العامة",
                        "عدد التنبيهات", "ملخص التنبيهات"
                    ])
            except Exception as e:
                print(f"[CSV Init Error]: {e}")

    def record_frame_data(self, calc_result, alert_type=None):
        """
        تسجيل قراءة الإطار الحالي أثناء الـ 20 دقيقة:
        تستقبل المخرجات من ear_calculation.py و alerts.py
        """
        if not calc_result or not calc_result.get("face_detected", True):
            return

        self.cycle_blink_scores.append(calc_result.get("score_blink", 0.0))
        self.cycle_stare_scores.append(calc_result.get("score_stare", 0.0))
        self.cycle_dist_scores.append(calc_result.get("score_distance", 0.0))
        self.cycle_total_scores.append(calc_result.get("strain_score", 0.0))

        if alert_type and alert_type not in self.cycle_alerts:
            self.cycle_alerts.append(alert_type)

    def _rate_factor(self, score_from_33):
        """
        تقييم العامل:
        بما أن الدرجة تمثل إجهاداً (0 مثالي - 33.3 سيء):
        كلما قل الرقم كان الأداء ممتازاً
        """
        if score_from_33 <= 10.0:
            return "ممتاز "
        elif score_from_33 <= 20.0:
            return "مقبول "
        else:
            return "ضعيف / خطر "

    def complete_20min_cycle(self, duration_minutes=20):
        """
        تُستدعى عند انتهاء دورة الـ 20 دقيقة (أو عند أخذ الاستراحة):
        تحسب المتوسطات وتخزن سطراً جديداً في الجدول وقاعدة البيانات
        """
        if not self.cycle_total_scores:
            return None

        # 1. حساب متوسطات الدورة
        avg_blink = round(sum(self.cycle_blink_scores) / len(self.cycle_blink_scores), 1)
        avg_stare = round(sum(self.cycle_stare_scores) / len(self.cycle_stare_scores), 1)
        avg_dist = round(sum(self.cycle_dist_scores) / len(self.cycle_dist_scores), 1)
        avg_total = round(sum(self.cycle_total_scores) / len(self.cycle_total_scores), 1)

        # 2. تقييم كل عامل على حدة
        blink_rating = self._rate_factor(avg_blink)
        stare_rating = self._rate_factor(avg_stare)
        dist_rating = self._rate_factor(avg_dist)

        # 3. التقييم العام للدورة
        if avg_total < 35.0:
            overall_status = "طبيعي ومثالي "
        elif avg_total < 65.0:
            overall_status = "تحذيري وقائي "
        else:
            overall_status = "إجهاد بصري حرج "

        time_str = self.cycle_start_time.strftime("%I:%M %p")
        alerts_str = ", ".join(self.cycle_alerts) if self.cycle_alerts else "لا يوجد"
        alerts_count = len(self.cycle_alerts)

        # 4. التخزين في SQLite
        try:
            with sqlite3.connect(self.db_filename) as conn:
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO daily_session_reports (
                        session_number, start_time, duration_minutes,
                        blink_score, blink_rating, stare_score, stare_rating,
                        distance_score, distance_rating, total_score,
                        overall_status, alerts_count, alerts_summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    self.cycle_index, time_str, duration_minutes,
                    avg_blink, blink_rating, avg_stare, stare_rating,
                    avg_dist, dist_rating, avg_total,
                    overall_status, alerts_count, alerts_str
                ))
                conn.commit()
        except Exception as e:
            print(f"[DB Save Error]: {e}")

        # 5. التخزين في CSV لبرنامج Excel
        try:
            with open(self.csv_filename, "a", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    f"الجلسة {self.cycle_index}", time_str, duration_minutes,
                    avg_blink, blink_rating, avg_stare, stare_rating,
                    avg_dist, dist_rating, avg_total,
                    overall_status, alerts_count, alerts_str
                ])
        except Exception as e:
            print(f"[CSV Save Error]: {e}")

        # تجهيز التقرير كقاموس
        report_row = {
            "session_number": self.cycle_index,
            "start_time": time_str,
            "duration": f"{duration_minutes} دقيقة",
            "blink_score": f"{avg_blink} ({blink_rating})",
            "stare_score": f"{avg_stare} ({stare_rating})",
            "distance_score": f"{avg_dist} ({dist_rating})",
            "total_score": f"{avg_total}%",
            "overall_status": overall_status,
            "alerts": alerts_str
        }

        # إعادة تهيئة الدورة التالية
        self.cycle_index += 1
        self.cycle_start_time = datetime.now()
        self.cycle_blink_scores.clear()
        self.cycle_stare_scores.clear()
        self.cycle_dist_scores.clear()
        self.cycle_total_scores.clear()
        self.cycle_alerts.clear()

        return report_row

    def get_all_daily_records(self):
        """استرجاع جميع سجلات الجلسات اليومية لعرضها في جدول الواجهة (Treeview)"""
        try:
            with sqlite3.connect(self.db_filename) as conn:
                cur = conn.cursor()
                cur.execute("""
                    SELECT session_number, start_time, duration_minutes,
                           blink_score, blink_rating, stare_score, stare_rating,
                           distance_score, distance_rating, total_score, overall_status
                    FROM daily_session_reports
                    ORDER BY id DESC
                """)
                return cur.fetchall()
        except Exception:
            return []



# تجربة عملية مباشرة تشرح كيف يشتغل النظام

if __name__ == "__main__":
    from ear_calculation import EFICalculator
    from alerts import AlertManager

    print("=" * 70)
    print(" تجربة محاكاة حفظ جلسات الـ 20 دقيقة وتقييم العوامل الثلاثة:")
    print("=" * 70)

    calc = EFICalculator()
    alerts = AlertManager(work_minutes=20)
    logger = SessionCycleLogger()

    # محاكاة تسجيل قراءات خلال جلسة عمل
    for i in range(10):
        # المستخدم يرمش قليل ويقترب من الشاشة
        sample_input = {"avg_ear": 0.28, "blink_detected": False, "blinks_per_minute": 8.0, "total_blinks": i}
        res = calc.process(sample_input, distance_cm=38.0)
        alt_type, alt_msg = alerts.evaluate(res)
        logger.record_frame_data(res, alert_type=alt_type)

    # اكتمال دورة الـ 20 دقيقة وحفظ السطر
    session_row = logger.complete_20min_cycle(duration_minutes=20)

    print("\n السطر المحفوظ تلقائياً في جدول الجلسات اليومي (وفي Excel):")
    for k, v in session_row.items():
        print(f" • {k}: {v}")

    print("\n" + "=" * 70)
    print(" تم حفظ الجلسة بنجاح في قاعدة البيانات eye_care_sessions.db و daily_sessions.csv!")
