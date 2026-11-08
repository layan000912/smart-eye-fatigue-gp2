import os
import csv
import sqlite3
from datetime import datetime


class SessionCycleLogger:
    """تجميع قراءات دورة الـ 20 دقيقة وتقييم العوامل الثلاثة وحفظها في SQLite و CSV."""

    def __init__(self, db_filename="eye_care_sessions.db", csv_filename="daily_sessions.csv"):
        self.db_filename = db_filename
        self.csv_filename = csv_filename
        self.cycle_index = 1
        self.reset_cycle()
        self._init_database()
        self._init_csv()

    def reset_cycle(self):
        self.cycle_start_time = datetime.now()
        self.cycle_blink_scores = []
        self.cycle_stare_scores = []
        self.cycle_dist_scores = []
        self.cycle_total_scores = []
        self.cycle_alerts = []

    def _init_database(self):
        try:
            with sqlite3.connect(self.db_filename) as conn:
                conn.execute("""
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
        except Exception as e:
            print(f"[DB Init Error]: {e}")

    def _init_csv(self):
        if not os.path.exists(self.csv_filename):
            try:
                with open(self.csv_filename, "w", newline="", encoding="utf-8-sig") as f:
                    csv.writer(f).writerow([
                        "رقم الجلسة", "وقت البدء", "المدة (دقيقة)",
                        "مؤشر الرمش (من 33.3)", "تقييم الرمش",
                        "مؤشر التحديق (من 33.3)", "تقييم التحديق",
                        "مؤشر المسافة (من 33.3)", "تقييم المسافة",
                        "المجموع الكلي (من 100)", "الحالة العامة",
                        "عدد التنبيهات", "ملخص التنبيهات",
                    ])
            except Exception as e:
                print(f"[CSV Init Error]: {e}")

    def record_frame_data(self, calc_result, alert_type=None):
        if not calc_result or not calc_result.get("face_detected", True):
            return
        self.cycle_blink_scores.append(calc_result.get("score_blink", 0.0))
        self.cycle_stare_scores.append(calc_result.get("score_stare", 0.0))
        self.cycle_dist_scores.append(calc_result.get("score_distance", 0.0))
        self.cycle_total_scores.append(calc_result.get("strain_score", 0.0))
        if alert_type and alert_type not in self.cycle_alerts:
            self.cycle_alerts.append(alert_type)

    def _rate_factor(self, score):
        if score <= 10.0:
            return "ممتاز"
        if score <= 20.0:
            return "مقبول"
        return "ضعيف / خطر"

    def complete_20min_cycle(self, duration_minutes=20):
        if not self.cycle_total_scores:
            return None

        n = len(self.cycle_total_scores)
        avg_blink = round(sum(self.cycle_blink_scores) / n, 1)
        avg_stare = round(sum(self.cycle_stare_scores) / n, 1)
        avg_dist = round(sum(self.cycle_dist_scores) / n, 1)
        avg_total = round(sum(self.cycle_total_scores) / n, 1)

        blink_rating = self._rate_factor(avg_blink)
        stare_rating = self._rate_factor(avg_stare)
        dist_rating = self._rate_factor(avg_dist)

        if avg_total < 35.0:
            overall_status = "طبيعي ومثالي"
        elif avg_total < 65.0:
            overall_status = "تحذيري وقائي"
        else:
            overall_status = "إجهاد بصري حرج"

        time_str = self.cycle_start_time.strftime("%I:%M %p")
        alerts_str = ", ".join(self.cycle_alerts) if self.cycle_alerts else "لا يوجد"
        alerts_count = len(self.cycle_alerts)

        try:
            with sqlite3.connect(self.db_filename) as conn:
                conn.execute("""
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
                    overall_status, alerts_count, alerts_str,
                ))
        except Exception as e:
            print(f"[DB Save Error]: {e}")

        try:
            with open(self.csv_filename, "a", newline="", encoding="utf-8-sig") as f:
                csv.writer(f).writerow([
                    f"الجلسة {self.cycle_index}", time_str, duration_minutes,
                    avg_blink, blink_rating, avg_stare, stare_rating,
                    avg_dist, dist_rating, avg_total,
                    overall_status, alerts_count, alerts_str,
                ])
        except Exception as e:
            print(f"[CSV Save Error]: {e}")

        report_row = {
            "session_number": self.cycle_index,
            "start_time": time_str,
            "duration": f"{duration_minutes} دقيقة",
            "blink_score": f"{avg_blink} ({blink_rating})",
            "stare_score": f"{avg_stare} ({stare_rating})",
            "distance_score": f"{avg_dist} ({dist_rating})",
            "total_score": f"{avg_total}%",
            "overall_status": overall_status,
            "alerts": alerts_str,
        }

        self.cycle_index += 1
        self.reset_cycle()
        return report_row

    def get_all_daily_records(self):
        try:
            with sqlite3.connect(self.db_filename) as conn:
                return conn.execute("""
                    SELECT session_number, start_time, duration_minutes,
                           blink_score, blink_rating, stare_score, stare_rating,
                           distance_score, distance_rating, total_score, overall_status
                    FROM daily_session_reports
                    ORDER BY id DESC
                """).fetchall()
        except Exception:
            return []


if __name__ == "__main__":
    from ear_calculation import EFICalculator
    from alerts import AlertManager

    calc = EFICalculator()
    alerts = AlertManager(work_minutes=20)
    logger = SessionCycleLogger()

    for i in range(10):
        sample = {"avg_ear": 0.28, "blink_detected": False, "blinks_per_minute": 8.0, "total_blinks": i}
        res = calc.process(sample, distance_cm=38.0)
        alt_type, _ = alerts.evaluate(res)
        logger.record_frame_data(res, alert_type=alt_type)

    print(logger.complete_20min_cycle(duration_minutes=20))
