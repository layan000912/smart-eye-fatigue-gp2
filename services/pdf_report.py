"""Weekly eye-health report as a PDF, built only from numbers saved in the database."""
import math
from datetime import datetime
from typing import Optional

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.weekly_report import STRINGS, WeeklySummary, _tips, _trend

NAVY = colors.HexColor("#16293a")
ACCENT = colors.HexColor("#1f87c9")
SOFT = colors.HexColor("#f2f5f8")
MUTED = colors.HexColor("#5b6b78")
LEVEL_COLORS = {"Low": "#2f8f68", "Moderate": "#d98b1e", "High": "#c9503f"}
LEVEL_TEXT = {"Low": "Comfortable", "Moderate": "Needs attention", "High": "Strained"}
ALERT_NAMES = {
    "20-20-20": "20-20-20 break reminder",
    "Fatigue": "Fatigue reminder",
    "Drowsiness": "Drowsiness",
    "Stare": "Staring / dry eyes",
    "Proximity": "Too close to screen",
    "ProximityPersistent": "Too close (persistent)",
    "LongSitting": "Long sitting",
    "Away": "Away from screen",
}
ACTION_NAMES = {"Completed": "completed", "Skip": "skipped", "Snooze": "snoozed"}


def _latin(text: str) -> str:
    """The built-in PDF fonts are Latin only; keep what they can draw, never print broken boxes."""
    cleaned = "".join(ch for ch in text if ord(ch) < 256).strip()
    return cleaned


def _chart(title: str, labels, values, color, max_value=None) -> Drawing:
    width, height = 480, 150
    drawing = Drawing(width, height)
    drawing.add(String(0, height - 12, title, fontName="Helvetica-Bold", fontSize=10, fillColor=NAVY))
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 34, 22, width - 50, height - 48
    chart.data = [list(values)]
    chart.categoryAxis.categoryNames = list(labels)
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.labels.fontSize = 8
    chart.valueAxis.valueMin = 0
    top = max_value if max_value else max(1.0, math.ceil(max(values + [0.5]) * 1.1 * 2) / 2)
    chart.valueAxis.valueMax = top
    chart.valueAxis.valueStep = top / 4
    chart.bars[0].fillColor = color
    chart.bars[0].strokeColor = None
    chart.barWidth = 14
    chart.groupSpacing = 10
    chart.valueAxis.gridStrokeColor = colors.HexColor("#d8e0e6")
    chart.valueAxis.visibleGrid = True
    drawing.add(chart)
    return drawing


def build_weekly_pdf(summary: WeeklySummary, user_name: str, user_email: str = "", generated_at: Optional[datetime] = None) -> bytes:
    from io import BytesIO

    generated_at = generated_at or datetime.now()
    text = STRINGS["en"]
    styles = getSampleStyleSheet()
    base = ParagraphStyle("base", parent=styles["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=colors.HexColor("#1b2a36"))
    small = ParagraphStyle("small", parent=base, fontSize=8.5, leading=12, textColor=MUTED)
    h2 = ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=NAVY, spaceBefore=12, spaceAfter=6)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Smart Eye Fatigue - Weekly Eye Report", author="Smart Eye Fatigue")
    story = []

    eyebrow = ParagraphStyle("eyebrow", parent=base, fontSize=8, leading=11, textColor=colors.HexColor("#8fb4cf"))
    title = ParagraphStyle("title", parent=base, fontName="Helvetica-Bold", fontSize=19, leading=24, textColor=colors.white)
    banner = Table(
        [[Paragraph("SMART EYE FATIGUE", eyebrow)], [Paragraph("Weekly Eye Health Report", title)]],
        colWidths=[174 * mm],
    )
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 14), ("TOPPADDING", (0, 0), (-1, 0), 12), ("TOPPADDING", (0, 1), (-1, 1), 2), ("BOTTOMPADDING", (0, 1), (-1, 1), 14)]))
    story += [banner, Spacer(1, 10)]

    name = _latin(user_name)
    who = [f"<b>User:</b> {name}" if name else "", f"<b>Account:</b> {user_email}" if user_email else ""]
    story.append(Paragraph("&nbsp;&nbsp;&nbsp;".join(p for p in who if p) or " ", base))
    story.append(Paragraph(f"<b>Period:</b> {summary.start.isoformat()} to {summary.end.isoformat()} &nbsp;&nbsp; <b>Generated:</b> {generated_at:%Y-%m-%d %H:%M}", base))
    story.append(Spacer(1, 8))

    level_color = LEVEL_COLORS[summary.level]
    efi = "n/a" if summary.avg_efi is None else f"{summary.avg_efi} / 100"
    rate = "n/a" if summary.blink_rate is None else f"{summary.blink_rate:.1f} per minute"
    rows = [
        ["Monitoring sessions", str(summary.sessions)],
        ["Time monitored", f"{summary.hours:.1f} hours"],
        ["Average fatigue score (EFI)", efi],
        ["Average blink rate", rate],
        ["Breaks taken", str(summary.breaks)],
        ["Reminders shown", str(summary.alerts)],
        ["Sessions ending at High fatigue", str(summary.high_sessions)],
    ]
    table = Table(rows, colWidths=[100 * mm, 74 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica"), ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (0, -1), MUTED), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [SOFT, colors.white]), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(level_color)),
    ]))
    story.append(Paragraph("Summary", h2))
    story.append(Paragraph(
        f'Overall level this week: <font color="{level_color}"><b>{LEVEL_TEXT[summary.level]}</b></font>'
        + ("" if summary.avg_efi is None else f" (average fatigue score {summary.avg_efi} / 100)."), base))
    trend = _trend(summary, text)
    if trend:
        story.append(Paragraph(trend, base))
    story += [Spacer(1, 6), table]

    if summary.days:
        labels = [d.day.strftime("%a %d") for d in summary.days]
        hours_chart = _chart("Time monitored per day (hours)", labels, [round(d.hours, 2) for d in summary.days], ACCENT)
        story.append(Paragraph("Day by day", h2))
        story.append(KeepTogether([hours_chart]))
        efi_days = [(d.day.strftime("%a %d"), d.efi) for d in summary.days if d.efi is not None]
        if efi_days:
            story.append(Spacer(1, 6))
            story.append(KeepTogether([_chart("Average fatigue score per day (0-100, lower is better)", [e[0] for e in efi_days], [e[1] for e in efi_days], colors.HexColor(level_color), max_value=100)]))

    if summary.alerts_by_type:
        alert_rows = [["Type", "Count"]] + [[ALERT_NAMES.get(k, k), str(v)] for k, v in sorted(summary.alerts_by_type.items(), key=lambda kv: -kv[1])]
        if summary.actions_by_type:
            actions = ", ".join(f"{v} {ACTION_NAMES.get(k, k.lower())}" for k, v in sorted(summary.actions_by_type.items()))
            alert_rows.append(["Your responses", actions])
        alerts_table = Table(alert_rows, colWidths=[100 * mm, 74 * mm])
        alerts_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9.5), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SOFT]),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(KeepTogether([Paragraph("Reminders", h2), alerts_table]))

    story.append(Paragraph("Suggestions for next week", h2))
    for tip in _tips(summary, text):
        story.append(Paragraph(f"&bull; {tip}", base))
    story += [Spacer(1, 16), Paragraph(
        "This report is generated from the measurements saved by Smart Eye Fatigue on this computer. It is a wellness estimate to support eye comfort, "
        "not a medical diagnosis. If you have persistent eye pain or vision changes, see an eye-care professional.", small)]

    doc.build(story)
    return buffer.getvalue()
