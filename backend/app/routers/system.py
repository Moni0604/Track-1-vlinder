"""Demo/ops endpoints used by the dashboard: sample loader, inbox folder, outbox viewer, reset."""
import json
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app import config
from app.database.connection import Base, engine, get_db
from app.services.agent import process_announcement

router = APIRouter(prefix="/api", tags=["system"])
SAMPLE = Path("sample_data/announcements.json")


@router.post("/demo/load")
def load_sample(db: Session = Depends(get_db)):
    items = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return [{"title": i["title"], **process_announcement(db, i["title"], i["body"], "sample")} for i in items]


@router.post("/inbox/scan")
def scan_inbox(db: Session = Depends(get_db)):
    """Every .txt in ./inbox (line 1 = title, rest = body) is processed, then moved to inbox/processed."""
    inbox = Path(config.INBOX_DIR)
    done_dir = inbox / "processed"
    done_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for f in sorted(inbox.glob("*.txt")):
        lines = f.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
        if len(lines) < 2:
            results.append({"file": f.name, "status": "skipped_too_short"})
            continue
        r = process_announcement(db, lines[0].strip(), "\n".join(lines[1:]).strip(), f"inbox:{f.name}")
        if r["status"] != "failed":
            shutil.move(str(f), str(done_dir / f.name))
        results.append({"file": f.name, "status": r["status"]})
    return results


@router.get("/outbox")
def list_outbox():
    d = Path(config.OUTBOX_DIR)
    return [f.name for f in sorted(d.glob("*.eml"), reverse=True)] if d.exists() else []


@router.get("/outbox/{name}")
def read_email(name: str):
    p = (Path(config.OUTBOX_DIR) / Path(name).name)  # Path().name blocks ../ traversal
    if not p.exists():
        raise HTTPException(404, "not found")
    from email import policy
    from email.parser import BytesParser
    m = BytesParser(policy=policy.default).parsebytes(p.read_bytes())
    body = m.get_body(preferencelist=("plain",))
    ics = any(part.get_content_type() == "text/calendar" for part in m.walk())
    return PlainTextResponse(f"From: {m['From']}\nTo: {m['To']}\nCc: {m['Cc'] or '-'}\n"
                             f"Subject: {m['Subject']}\nCalendar invite attached: {ics}\n\n"
                             f"{body.get_content() if body else ''}")


@router.get("/tracker.xlsx")
def download_tracker():
    p = Path(config.TRACKER_PATH)
    if not p.exists():
        raise HTTPException(404, "No tracker yet - process an announcement first")
    return FileResponse(p, filename="campusflow_tracker.xlsx")


@router.post("/reset")
def reset():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    for d in (Path(config.OUTBOX_DIR),):
        if d.exists():
            for f in d.glob("*.eml"):
                f.unlink()
    Path(config.TRACKER_PATH).unlink(missing_ok=True)
    return {"reset": True}
