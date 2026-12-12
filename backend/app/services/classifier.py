"""Turn a raw campus announcement into structured data.

Primary: Groq LLM (JSON mode). Fallback: keyword rules, so the workflow still
completes if the API is down, rate-limited, or returns garbage.
"""
import json
import logging
from typing import Optional
import re
from datetime import datetime

import httpx

from app import config

log = logging.getLogger("campusflow.classifier")

CATEGORIES = ["Exam", "Assignment", "Event", "Fees", "Placement", "Club", "Holiday", "Other"]
PRIORITIES = ["high", "medium", "low"]

SYSTEM_PROMPT = f"""You triage college announcements. Return ONLY a JSON object with keys:
- category: one of {CATEGORIES}
- priority: one of {PRIORITIES} (high = deadline within 3 days or money/exam related)
- audience: who it targets, e.g. "CSE Year 3", "All students", "Final years"
- deadline: ISO 8601 datetime (YYYY-MM-DDTHH:MM) if the text states one, else null
- action_required: true/false
- task_title: short imperative sentence for the to-do (e.g. "Pay exam fee"), or null
- summary: one sentence, max 25 words
Never invent dates that are not in the text."""

_RULES = [
    ("Fees", r"\b(fee|fees|payment|dues|scholarship)\b"),
    ("Exam", r"\b(exam|test|hall ticket|internal|viva|semester)\b"),
    ("Placement", r"\b(placement|recruit|interview|drive|internship|campus)\b"),
    ("Assignment", r"\b(assignment|submit|submission|lab record|project report)\b"),
    ("Club", r"\b(club|hackathon|workshop|society|chapter)\b"),
    ("Event", r"\b(fest|seminar|webinar|event|cultural|symposium)\b"),
    ("Holiday", r"\b(holiday|closed|vacation)\b"),
]
_DATE_PATTERNS = [
    (r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?", ["%Y-%m-%d"]),
    (r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", None),
    (r"(\d{1,2})(?:st|nd|rd|th)?\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*,?\s*(\d{4})", None),
]


def _parse_deadline_from_text(text: str) -> Optional[datetime]:
    m = re.search(_DATE_PATTERNS[0][0], text)
    if m:
        return parse_iso(f"{m.group(1)}T{m.group(2) or '17:00'}")
    m = re.search(_DATE_PATTERNS[1][0], text)
    if m:
        d, mo, y = map(int, m.groups())
        try:
            return datetime(y, mo, d, 17, 0)
        except ValueError:
            return None
    m = re.search(_DATE_PATTERNS[2][0], text, re.I)
    if m:
        try:
            return datetime.strptime(f"{m.group(1)} {m.group(2)[:3].title()} {m.group(3)} 17:00", "%d %b %Y %H:%M")
        except ValueError:
            return None
    return None


def parse_iso(value) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", ""))
        return dt.replace(tzinfo=None)
    except ValueError:
        return None


def classify_with_rules(title: str, body: str) -> dict:
    text = f"{title}\n{body}"
    category = next((c for c, pat in _RULES if re.search(pat, text, re.I)), "Other")
    deadline = _parse_deadline_from_text(text)
    days_left = (deadline - datetime.now()).days if deadline else None
    urgent = category in ("Exam", "Fees") or (days_left is not None and days_left <= 3)
    aud = re.search(r"\b(CSE|ECE|EEE|MECH|IT|CIVIL|AI&DS)\b[^.\n]{0,20}", text)
    return {
        "category": category,
        "priority": "high" if urgent else "medium" if deadline else "low",
        "audience": aud.group(0).strip() if aud else "All students",
        "deadline": deadline,
        "action_required": bool(deadline) or category in ("Fees", "Assignment", "Exam"),
        "task_title": title[:120] if (deadline or category in ("Fees", "Assignment")) else None,
        "summary": (body.strip().split(".")[0])[:160],
    }


def _normalise(raw: dict, title: str) -> dict:
    """Validate LLM output. Anything unexpected is coerced to a safe default."""
    category = raw.get("category") if raw.get("category") in CATEGORIES else "Other"
    priority = str(raw.get("priority", "")).lower()
    return {
        "category": category,
        "priority": priority if priority in PRIORITIES else "medium",
        "audience": str(raw.get("audience") or "All students")[:200],
        "deadline": parse_iso(raw.get("deadline")),
        "action_required": bool(raw.get("action_required")),
        "task_title": (raw.get("task_title") or None),
        "summary": str(raw.get("summary") or title)[:300],
    }


def classify_with_llm(title: str, body: str) -> dict:
    headers = {"Authorization": f"Bearer {config.GROQ_API_KEY}"}
    payload = {
        "model": config.GROQ_MODEL,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT + f"\nToday is {datetime.now():%Y-%m-%d}."},
            {"role": "user", "content": f"TITLE: {title}\n\nBODY:\n{body}"},
        ],
    }
    last_err = None
    for attempt in range(2):  # one retry for transient failures
        try:
            r = httpx.post("https://api.groq.com/openai/v1/chat/completions",
                           json=payload, headers=headers, timeout=20)
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
            return _normalise(json.loads(content), title)
        except (httpx.HTTPError, KeyError, json.JSONDecodeError, ValueError) as e:
            last_err = e
            log.warning("Groq attempt %d failed: %s", attempt + 1, e)
    raise RuntimeError(f"Groq failed: {last_err}")


def classify(title: str, body: str) -> tuple[dict, bool]:
    """Returns (result, used_llm)."""
    if config.GROQ_API_KEY:
        try:
            return classify_with_llm(title, body), True
        except RuntimeError as e:
            log.error("%s -> falling back to rules", e)
    return classify_with_rules(title, body), False
