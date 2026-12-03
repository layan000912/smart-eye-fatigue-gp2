import os
import smtplib
import ssl
from email.message import EmailMessage

from models.monitoring import efi_percent
from models.session import SessionRecord
from services.env import load_env


class EmailConfigError(Exception):
    pass


class EmailDeliveryError(RuntimeError):
    pass


class EmailService:
    def __init__(self, host: str, port: int, username: str, password: str, sender: str, use_tls: bool = True, use_ssl: bool = False, alert_recipient: str = ""):
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender
        self._use_tls = use_tls
        self._use_ssl = use_ssl
        self.alert_recipient = alert_recipient

    @classmethod
    def from_environment(cls) -> "EmailService":
        load_env()
        host = os.environ.get("SMTP_HOST", "").strip()
        port = os.environ.get("SMTP_PORT", "").strip()
        username = os.environ.get("SMTP_USERNAME", "").strip()
        password = "".join(os.environ.get("SMTP_PASSWORD", "").split())
        sender = os.environ.get("SMTP_FROM", "").strip() or username
        if not host or not port or not username or not password:
            raise EmailConfigError("Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME and SMTP_PASSWORD in .env.")
        try:
            port_number = int(port)
        except ValueError:
            raise EmailConfigError("SMTP_PORT must be a number.")
        use_tls = os.environ.get("SMTP_USE_TLS", "true").strip().lower() not in ("0", "false", "no")
        use_ssl = os.environ.get("SMTP_USE_SSL", "false").strip().lower() in ("1", "true", "yes")
        alert_recipient = os.environ.get("SMTP_ALERT_TO", "").strip()
        if use_ssl and use_tls:
            raise EmailConfigError("Enable either SMTP_USE_SSL or SMTP_USE_TLS, not both.")
        return cls(host, port_number, username, password, sender, use_tls, use_ssl, alert_recipient)

    def _send(self, message: EmailMessage) -> None:
        try:
            if self._use_ssl:
                with smtplib.SMTP_SSL(self._host, self._port, timeout=20, context=ssl.create_default_context()) as client:
                    client.login(self._username, self._password)
                    client.send_message(message)
                return
            with smtplib.SMTP(self._host, self._port, timeout=20) as client:
                client.ehlo()
                if self._use_tls:
                    client.starttls(context=ssl.create_default_context())
                    client.ehlo()
                client.login(self._username, self._password)
                client.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            raise EmailDeliveryError(f"SMTP delivery failed: {exc}") from exc

    def send_test_email(self, recipient: str) -> None:
        message = EmailMessage()
        message["Subject"] = "Smart Eye Fatigue - Email configuration test"
        message["From"] = self._sender
        message["To"] = recipient
        message.set_content("Your Smart Eye Fatigue email configuration is working.\n\nThis is a test message.")
        self._send(message)

    def send_alert(self, to_email: str, to_name: str, title: str, body: str) -> None:
        message = EmailMessage()
        message["Subject"] = f"Smart Eye Fatigue - {title}"
        message["From"] = self._sender
        message["To"] = to_email
        message.set_content(f"Hi {to_name},\n\n{body}\n\n- Smart Eye Fatigue")
        self._send(message)

    def send_session_report(self, recipient: str, user_name: str, record: SessionRecord) -> None:
        end = record.ended_at.strftime("%H:%M") if record.ended_at else "in progress"
        efi = "-" if record.average_efi is None else f"{efi_percent(record.average_efi)} / 100"
        rate = "-" if record.blink_rate is None else f"{record.blink_rate:.1f}"
        lines = [
            f"Hi {user_name},",
            "",
            "Here is your Smart Eye Fatigue session report.",
            "",
            f"Session: {record.started_at:%Y-%m-%d %H:%M} - {end}",
            f"Average fatigue score: {efi}",
            f"Blinks recorded: {record.total_blinks}",
            f"Blink rate (per minute): {rate}",
            f"Breaks taken: {record.breaks_taken}",
            f"Fatigue level: {record.fatigue_level or '-'}",
            "",
            "- Smart Eye Fatigue",
        ]
        message = EmailMessage()
        message["Subject"] = "Smart Eye Fatigue - Session report"
        message["From"] = self._sender
        message["To"] = recipient
        message.set_content("\n".join(lines))
        self._send(message)

    def send_weekly_report(self, recipient: str, user_name: str, records) -> None:
        """Send a concise summary of completed sessions from the previous seven days."""
        from datetime import datetime, timedelta

        cutoff = datetime.now() - timedelta(days=7)
        recent = [r for r in records if r.started_at and r.started_at >= cutoff and r.ended_at]
        total_minutes = sum(r.duration_minutes or 0 for r in recent)
        total_blinks = sum(r.total_blinks for r in recent)
        total_breaks = sum(r.breaks_taken for r in recent)
        scores = [efi_percent(r.average_efi) for r in recent if r.average_efi is not None]
        average_score = f"{sum(scores) / len(scores):.1f} / 100" if scores else "Not enough data"
        levels = [r.fatigue_level for r in recent if r.fatigue_level]
        level_summary = max(set(levels), key=levels.count) if levels else "Not enough data"

        message = EmailMessage()
        message["Subject"] = "Smart Eye Fatigue - Weekly eye wellness report"
        message["From"] = self._sender
        message["To"] = recipient
        message.set_content(
            f"Hi {user_name},\n\nYour Smart Eye Fatigue summary for the last seven days:\n\n"
            f"Completed monitoring sessions: {len(recent)}\n"
            f"Total monitored time: {total_minutes:.0f} minutes\n"
            f"Average fatigue score: {average_score}\n"
            f"Most common recorded fatigue level: {level_summary}\n"
            f"Total blinks recorded: {total_blinks}\n"
            f"Breaks taken: {total_breaks}\n\n"
            "This is a wellness summary based on app measurements, not a medical diagnosis.\n\n"
            "- Smart Eye Fatigue"
        )
        self._send(message)

    # ----- added for password reset and the weekly PDF report -----
    @staticmethod
    def is_configured() -> bool:
        try:
            EmailService.from_environment()
            return True
        except EmailConfigError:
            return False

    def send_reset_code(self, to_email: str, code: str, minutes: int) -> None:
        message = EmailMessage()
        message["Subject"] = "Smart Eye Fatigue - password reset code"
        message["From"] = self._sender
        message["To"] = to_email
        message.set_content(
            f"Your password reset code is {code}\n\nIt is valid for {minutes} minutes. "
            "If you did not ask for it, ignore this email.\n\n- Smart Eye Fatigue"
        )
        self._send(message)

    def send_weekly_report_pdf(self, to_email: str, subject: str, text: str, html: str, pdf_bytes: bytes, filename: str) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._sender
        message["To"] = to_email
        message.set_content(text)
        message.add_alternative(html, subtype="html")
        message.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=filename)
        self._send(message)
