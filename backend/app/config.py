"""Central config. All secrets come from environment / .env, never from code."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # .../backend
load_dotenv(BASE_DIR / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(BASE_DIR / 'campusflow.db').as_posix()}"

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "campusflow@example.com")

# Baseline for "time saved": minutes a person spends reading, classifying,
# deciding who needs it, writing the forward and adding the calendar entry.
MANUAL_MINUTES_PER_ITEM = float(os.getenv("MANUAL_MINUTES_PER_ITEM", "6"))
OUTBOX_DIR = os.getenv("OUTBOX_DIR") or str(BASE_DIR / "outbox")
INBOX_DIR = Path(os.getenv("INBOX_DIR") or BASE_DIR / "inbox")
PROCESSED_DIR = Path(os.getenv("PROCESSED_DIR") or BASE_DIR / "processed")

TRACKER_PATH = os.getenv("TRACKER_PATH", "data/campusflow_tracker.xlsx")
INBOX_DIR = os.getenv("INBOX_DIR", "inbox")
