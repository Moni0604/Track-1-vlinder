import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.database.connection import init_db
from app.routers import analytics, announcements, system

logging.basicConfig(level=logging.INFO)
init_db()

app = FastAPI(title="CampusFlow Autopilot")
app.include_router(announcements.router)
app.include_router(analytics.router)
app.include_router(system.router)

STATIC = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "llm_enabled": bool(config.GROQ_API_KEY),
            "email_mode": "smtp" if config.SMTP_HOST else "outbox"}
