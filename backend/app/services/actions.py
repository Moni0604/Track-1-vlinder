"""Real-world side effects: email (with .ics invite attached) + DB tasks."""
import logging
from typing import Optional
import re
import smtplib
import threading
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from app import config

log = logging.getLogger("campusflow.actions")


def build_ics(title: str, start: datetime, description: str) -> str:
    fmt = "%Y%m%dT%H%M%S"
    esc = lambda s: s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CampusFlow//EN", "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@campusflow",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime(fmt)}Z",
        f"DTSTART:{start.strftime(fmt)}",
        f"DTEND:{(start + timedelta(hours=1)).strftime(fmt)}",
        f"SUMMARY:{esc(title)}",
        f"DESCRIPTION:{esc(description)}",
        "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", "",
    ])


def send_email(to: list[str], cc: list[str], subject: str, body: str, ics: Optional[str] = None) -> str:
    """Sends via SMTP if configured; otherwise writes a real .eml to ./outbox.
    Returns 'smtp' or 'outbox:<path>' so the run log says exactly what happened."""
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = config.SMTP_FROM, ", ".join(to), subject
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg.set_content(body)
    if ics:
        msg.add_attachment(ics.encode(), maintype="text", subtype="calendar",
                           filename="deadline.ics", params={"method": "PUBLISH"})

    if config.SMTP_HOST:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
            s.starttls()
            if config.SMTP_USER:
                s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg, to_addrs=to + cc)
        return "smtp"

    out = Path(config.OUTBOX_DIR)
    out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", subject.lower())[:40].strip("-")
    path = out / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}-{slug}.eml"
    path.write_bytes(bytes(msg))
    return f"outbox:{path}"


_sheet_lock = threading.Lock()


def append_to_sheet(row: dict) -> str:
    """Append one row to the Excel tracker (creates it on first use)."""
    from openpyxl import Workbook, load_workbook
    headers = ["Logged at", "Title", "Category", "Priority", "Audience", "Deadline", "Sent to", "Status"]
    path = Path(config.TRACKER_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _sheet_lock:
        if path.exists():
            wb = load_workbook(path)
            ws = wb.active
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "Announcements"
            ws.append(headers)
            for col, w in zip("ABCDEFGH", [20, 45, 12, 10, 24, 18, 50, 12]):
                ws.column_dimensions[col].width = w
        ws.append([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["title"], row["category"],
                   row["priority"], row["audience"], str(row["deadline"] or ""),
                   ", ".join(row["to"] + row["cc"]), row.get("status", "sent")])
        wb.save(path)
    return str(path)
