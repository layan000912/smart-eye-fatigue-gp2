"""Weekly eye-health summary (built from saved sessions) and the schedule it is sent on."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from html import escape
from typing import Dict, List, Optional, Sequence, Tuple

from models.session import SessionRecord

SEND_WEEKDAY_ANCHOR_HOUR = 9  # the report is due every Sunday from 09:00


@dataclass
class DaySummary:
    day: date
    hours: float
    efi: Optional[int]


@dataclass
class WeeklySummary:
    start: date
    end: date
    sessions: int
    hours: float
    avg_efi: Optional[int]
    blink_rate: Optional[float]
    breaks: int
    alerts: int
    high_sessions: int
    previous_avg_efi: Optional[int]
    days: List[DaySummary] = field(default_factory=list)
    alerts_by_type: Dict[str, int] = field(default_factory=dict)
    actions_by_type: Dict[str, int] = field(default_factory=dict)

    @property
    def level(self) -> str:
        if self.avg_efi is None:
            return "Low"
        return "High" if self.avg_efi >= 65 else "Moderate" if self.avg_efi >= 35 else "Low"


def _weighted_efi(records: Sequence[SessionRecord]) -> Optional[int]:
    total = weight = 0.0
    for record in records:
        minutes = record.duration_minutes
        if record.average_efi is None or not minutes:
            continue
        total += record.average_efi * minutes
        weight += minutes
    return round(total / weight * 100) if weight else None


def build_summary(records: Sequence[SessionRecord], now: datetime) -> Optional[WeeklySummary]:
    start = now - timedelta(days=7)
    window = [r for r in records if r.ended_at is not None and start <= r.started_at <= now]
    if not window:
        return None
    previous = [r for r in records if r.ended_at is not None and start - timedelta(days=7) <= r.started_at < start]
    minutes = sum(r.duration_minutes or 0 for r in window)
    blinks = sum(r.total_blinks for r in window)
    per_day: Dict[date, List[SessionRecord]] = {}
    for record in window:
        per_day.setdefault(record.started_at.date(), []).append(record)
    days = [
        DaySummary(day, sum(r.duration_minutes or 0 for r in items) / 60.0, _weighted_efi(items))
        for day, items in sorted(per_day.items())
    ]
    alerts_by_type: Dict[str, int] = {}
    actions: Dict[str, int] = {}
    for record in window:
        for alert in record.alerts:
            alerts_by_type[alert.alert_type] = alerts_by_type.get(alert.alert_type, 0) + 1
            if alert.user_action:
                actions[alert.user_action] = actions.get(alert.user_action, 0) + 1
    return WeeklySummary(
        start=start.date(),
        end=now.date(),
        sessions=len(window),
        hours=minutes / 60.0,
        avg_efi=_weighted_efi(window),
        blink_rate=blinks / minutes if minutes > 0 else None,
        breaks=sum(r.breaks_taken for r in window),
        alerts=sum(len(r.alerts) for r in window),
        high_sessions=sum(1 for r in window if r.fatigue_level == "High"),
        previous_avg_efi=_weighted_efi(previous),
        days=days,
        alerts_by_type=alerts_by_type,
        actions_by_type=actions,
    )


# ------------------------------------------------------------------ schedule
def last_due_moment(now: datetime) -> datetime:
    """The most recent Sunday 09:00 (local time) at or before `now`."""
    days_since_sunday = (now.weekday() + 1) % 7
    anchor = (now - timedelta(days=days_since_sunday)).replace(
        hour=SEND_WEEKDAY_ANCHOR_HOUR, minute=0, second=0, microsecond=0
    )
    return anchor - timedelta(days=7) if anchor > now else anchor


def is_due(last_sent: Optional[datetime], now: datetime) -> bool:
    return last_sent is not None and last_sent < last_due_moment(now)


# ------------------------------------------------------------------ text
STRINGS = {
    "en": {
        "subject": "Your weekly eye report - Smart Eye Fatigue",
        "hello": "Hi {name},",
        "intro": "Here is how your eyes did between {start} and {end}.",
        "sessions": "Monitoring sessions",
        "hours": "Time monitored",
        "efi": "Average fatigue score",
        "blink": "Blink rate (per minute)",
        "breaks": "Breaks taken",
        "alerts": "Reminders shown",
        "level": "Overall level",
        "levels": {"Low": "Comfortable", "Moderate": "Needs attention", "High": "Strained"},
        "daily": "Day by day",
        "day": "Day",
        "trend_better": "That is {n} points lower than the week before - great progress.",
        "trend_worse": "That is {n} points higher than the week before.",
        "trend_same": "About the same as the week before.",
        "tips": "Tips for next week",
        "tip_blink": "Your blink rate was low. Blink fully and often, especially while reading or coding.",
        "tip_breaks": "You took few breaks. Every 20 minutes look at something 20 feet away for 20 seconds.",
        "tip_strain": "Fatigue was high on several days. Lower screen brightness and avoid working in a dark room.",
        "tip_good": "Your habits look healthy. Keep taking regular breaks.",
        "footer": "- Smart Eye Fatigue. You can turn this report off in Settings > Notifications.",
        "dir": "ltr",
    },
    "ar": {
        "subject": "تقرير عينك الأسبوعي - Smart Eye Fatigue",
        "hello": "مرحباً {name}،",
        "intro": "هذا ملخص حالة عينك من {start} إلى {end}.",
        "sessions": "جلسات المراقبة",
        "hours": "مدة المراقبة",
        "efi": "متوسط مؤشر الإجهاد",
        "blink": "معدل الرمش (في الدقيقة)",
        "breaks": "الاستراحات المأخوذة",
        "alerts": "التذكيرات المعروضة",
        "level": "الحالة العامة",
        "levels": {"Low": "مريحة", "Moderate": "تحتاج انتباه", "High": "مجهدة"},
        "daily": "يوماً بيوم",
        "day": "اليوم",
        "trend_better": "أقل بمقدار {n} نقطة من الأسبوع الماضي - تقدم ممتاز.",
        "trend_worse": "أعلى بمقدار {n} نقطة من الأسبوع الماضي.",
        "trend_same": "مشابه تقريباً للأسبوع الماضي.",
        "tips": "نصائح للأسبوع القادم",
        "tip_blink": "معدل الرمش كان منخفضاً. ارمش بشكل كامل ومتكرر خصوصاً أثناء القراءة والبرمجة.",
        "tip_breaks": "أخذت استراحات قليلة. كل 20 دقيقة انظر لشيء بعيد 20 قدم لمدة 20 ثانية.",
        "tip_strain": "الإجهاد كان مرتفعاً في عدة أيام. خفّف سطوع الشاشة وتجنب العمل في غرفة مظلمة.",
        "tip_good": "عاداتك تبدو صحية. استمر في أخذ الاستراحات بانتظام.",
        "footer": "- Smart Eye Fatigue. تقدر توقف هذا التقرير من الإعدادات > الإشعارات.",
        "dir": "rtl",
    },
}


def _tips(summary: WeeklySummary, text: dict) -> List[str]:
    tips = []
    if summary.blink_rate is not None and summary.blink_rate < 12:
        tips.append(text["tip_blink"])
    if summary.hours > 0 and summary.breaks / summary.hours < 2:
        tips.append(text["tip_breaks"])
    if summary.avg_efi is not None and summary.avg_efi >= 50:
        tips.append(text["tip_strain"])
    return tips or [text["tip_good"]]


def _trend(summary: WeeklySummary, text: dict) -> Optional[str]:
    if summary.avg_efi is None or summary.previous_avg_efi is None:
        return None
    delta = summary.avg_efi - summary.previous_avg_efi
    if abs(delta) < 3:
        return text["trend_same"]
    return text["trend_better"].format(n=abs(delta)) if delta < 0 else text["trend_worse"].format(n=delta)


def render(summary: WeeklySummary, name: str, language: str = "en") -> Tuple[str, str, str]:
    """Returns (subject, plain text, html)."""
    text = STRINGS.get(language, STRINGS["en"])
    efi = "-" if summary.avg_efi is None else f"{summary.avg_efi} / 100"
    rate = "-" if summary.blink_rate is None else f"{summary.blink_rate:.1f}"
    rows = [
        (text["sessions"], str(summary.sessions)),
        (text["hours"], f"{summary.hours:.1f} h"),
        (text["efi"], efi),
        (text["blink"], rate),
        (text["breaks"], str(summary.breaks)),
        (text["alerts"], str(summary.alerts)),
        (text["level"], text["levels"][summary.level]),
    ]
    trend = _trend(summary, text)
    tips = _tips(summary, text)
    intro = text["intro"].format(start=summary.start.isoformat(), end=summary.end.isoformat())
    hello = text["hello"].format(name=name)
    day_lines = [
        f"{d.day.isoformat()}: {d.hours:.1f} h" + ("" if d.efi is None else f", {d.efi} / 100") for d in summary.days
    ]

    plain = [hello, "", intro, ""]
    plain += [f"{label}: {value}" for label, value in rows]
    if trend:
        plain += ["", trend]
    plain += ["", text["daily"] + ":"] + day_lines + ["", text["tips"] + ":"] + [f"- {tip}" for tip in tips]
    plain += ["", text["footer"]]

    accent = {"Low": "#2f8f68", "Moderate": "#d98b1e", "High": "#c9503f"}[summary.level]
    row_html = "".join(
        f'<tr><td style="padding:9px 14px;color:#5b6b78">{escape(label)}</td>'
        f'<td style="padding:9px 14px;font-weight:700;text-align:end">{escape(value)}</td></tr>'
        for label, value in rows
    )
    day_html = "".join(
        f'<tr><td style="padding:6px 14px;color:#5b6b78">{d.day.isoformat()}</td>'
        f'<td style="padding:6px 14px;text-align:end">{d.hours:.1f} h'
        f'{"" if d.efi is None else f" &middot; {d.efi}/100"}</td></tr>'
        for d in summary.days
    )
    tip_html = "".join(f"<li style='margin:6px 0'>{escape(tip)}</li>" for tip in tips)
    trend_html = f"<p style='color:#5b6b78'>{escape(trend)}</p>" if trend else ""
    html = f"""<!doctype html><html dir="{text['dir']}"><body style="margin:0;background:#f2f5f8;font-family:Segoe UI,Arial,sans-serif;color:#1b2a36">
<div style="max-width:560px;margin:24px auto;background:#fff;border-radius:16px;overflow:hidden;border:1px solid #e1e8ee">
<div style="background:#16293a;color:#fff;padding:22px 26px"><div style="font-size:12px;letter-spacing:2px;opacity:.7">SMART EYE FATIGUE</div>
<div style="font-size:22px;font-weight:700;margin-top:6px">{escape(text['subject'].split(' - ')[0])}</div></div>
<div style="padding:22px 26px"><p style="margin:0 0 6px">{escape(hello)}</p><p style="margin:0 0 16px;color:#5b6b78">{escape(intro)}</p>
<div style="border-left:4px solid {accent};border-right:4px solid {accent};background:#f7f9fb;border-radius:10px;padding:2px 0">
<table style="width:100%;border-collapse:collapse;font-size:14px">{row_html}</table></div>{trend_html}
<h3 style="margin:22px 0 6px;font-size:15px">{escape(text['daily'])}</h3><table style="width:100%;border-collapse:collapse;font-size:13px">{day_html}</table>
<h3 style="margin:22px 0 6px;font-size:15px">{escape(text['tips'])}</h3><ul style="padding-inline-start:20px;margin:0;font-size:14px">{tip_html}</ul>
<p style="margin:24px 0 0;font-size:12px;color:#8a98a5">{escape(text['footer'])}</p></div></div></body></html>"""
    return text["subject"], "\n".join(plain), html
