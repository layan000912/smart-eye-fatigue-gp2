from datetime import datetime
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QObject, QStandardPaths, pyqtSignal

from models.user import UserProfile
from services import weekly_report
from services.email_service import EmailConfigError, EmailService
from services.pdf_report import build_weekly_pdf
from services.preferences import Preferences
from services.report_service import ReportService
from ui.translations.translator import translator
from ui.workers import TaskThread

CODE_SENT = "weekly.sent"
CODE_NO_DATA = "weekly.no_data"
CODE_NOT_CONFIGURED = "weekly.not_configured"
CODE_FAILED = "weekly.failed"
CODE_PDF_CREATED = "weekly.pdf_created"
CODE_PDF_FAILED = "weekly.pdf_failed"


def reports_folder() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or str(Path.home())
    folder = Path(base) / "Smart Eye Reports"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


class WeeklyReportController(QObject):
    """Builds the weekly PDF from the saved sessions and emails it to the signed-in user.

    Sent automatically from Sunday 09:00 (or the next time the app is running after that) and on demand.
    """

    finished = pyqtSignal(str, bool)      # message key, was it a manual request
    pdf_created = pyqtSignal(str)         # saved file path
    email_sent = pyqtSignal(str)          # recipient
    csv_created = pyqtSignal(str)         # saved file path

    def __init__(self, reports: ReportService, preferences: Preferences, parent=None):
        super().__init__(parent)
        self._reports = reports
        self._prefs = preferences
        self._thread: Optional[TaskThread] = None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def _summary(self, user: UserProfile, now: datetime):
        return weekly_report.build_summary(self._reports.history(user.id), now)

    def check_schedule(self, user: UserProfile, now: Optional[datetime] = None) -> None:
        now = now or datetime.now()
        if self.busy or not self._prefs.weekly_report(user.id):
            return
        stored = self._prefs.weekly_last_sent(user.id)
        if not stored:
            # first time on this account: the first report arrives with the next scheduled Sunday
            self._prefs.set_weekly_last_sent(user.id, now.isoformat(timespec="seconds"))
            return
        if weekly_report.is_due(datetime.fromisoformat(stored), now) and EmailService.is_configured():
            self.send(user, manual=False, now=now)

    def create_pdf(self, user: UserProfile, now: Optional[datetime] = None) -> Optional[Path]:
        now = now or datetime.now()
        summary = self._summary(user, now)
        if summary is None:
            self.finished.emit(CODE_NO_DATA, True)
            return None
        try:
            path = reports_folder() / f"SmartEye_Weekly_Report_{summary.end.isoformat()}.pdf"
            path.write_bytes(build_weekly_pdf(summary, user.name, user.email, now))
        except Exception:
            self.finished.emit(CODE_PDF_FAILED, True)
            return None
        self.pdf_created.emit(str(path))
        self.finished.emit(CODE_PDF_CREATED, True)
        return path

    def export_csv(self, user: UserProfile) -> Optional[Path]:
        """All of this user's saved sessions as a spreadsheet-friendly CSV (their own data, nothing else)."""
        import csv

        records = self._reports.history(user.id)
        if not records:
            self.finished.emit(CODE_NO_DATA, True)
            return None
        path = reports_folder() / f"SmartEye_Sessions_{datetime.now():%Y-%m-%d}.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:  # utf-8-sig: opens correctly in Excel
            writer = csv.writer(handle)
            writer.writerow(["start", "end", "duration_minutes", "blinks", "average_ear", "average_fatigue_score_0_100",
                             "fatigue_level", "breaks_taken", "reminders"])
            for r in records:
                writer.writerow([
                    r.started_at.isoformat(sep=" ", timespec="seconds"),
                    r.ended_at.isoformat(sep=" ", timespec="seconds") if r.ended_at else "",
                    "" if r.duration_minutes is None else round(r.duration_minutes, 1),
                    r.total_blinks,
                    "" if r.average_ear is None else round(r.average_ear, 3),
                    "" if r.average_efi is None else round(r.average_efi * 100),
                    r.fatigue_level or "", r.breaks_taken, len(r.alerts),
                ])
        self.csv_created.emit(str(path))
        return path

    def send(self, user: UserProfile, manual: bool = True, now: Optional[datetime] = None) -> None:
        if self.busy:
            return
        now = now or datetime.now()
        try:
            service = EmailService.from_environment()
        except EmailConfigError:
            self.finished.emit(CODE_NOT_CONFIGURED, manual)
            return
        summary = self._summary(user, now)
        if summary is None:
            if not manual:  # nothing to report this week: wait for the next Sunday instead of retrying
                self._prefs.set_weekly_last_sent(user.id, now.isoformat(timespec="seconds"))
            self.finished.emit(CODE_NO_DATA, manual)
            return
        try:
            pdf = build_weekly_pdf(summary, user.name, user.email, now)
        except Exception:
            self.finished.emit(CODE_PDF_FAILED, manual)
            return
        subject, text, html = weekly_report.render(summary, user.name, translator.language)
        filename = f"SmartEye_Weekly_Report_{summary.end.isoformat()}.pdf"
        thread = TaskThread(lambda: service.send_weekly_report_pdf(user.email, subject, text, html, pdf, filename), self)
        thread.succeeded.connect(lambda _r: self._done(user, now, True, manual))
        thread.failed.connect(lambda _e: self._done(user, now, False, manual))
        self._thread = thread
        thread.start()

    def _done(self, user: UserProfile, now: datetime, ok: bool, manual: bool) -> None:
        if ok:
            self._prefs.set_weekly_last_sent(user.id, now.isoformat(timespec="seconds"))
            self.email_sent.emit(user.email)
        self.finished.emit(CODE_SENT if ok else CODE_FAILED, manual)
