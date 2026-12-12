from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.agent_run import AgentRun
from app.models.announcement import Announcement
from app.models.task import Task
from app.services.agent import process_announcement

router = APIRouter(prefix="/api", tags=["announcements"])


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=3)
    source: str = "manual"


@router.post("/announcements")
def ingest(payload: AnnouncementIn, db: Session = Depends(get_db)):
    return process_announcement(db, payload.title, payload.body, payload.source)


@router.get("/announcements")
def list_announcements(db: Session = Depends(get_db)):
    rows = db.query(Announcement).order_by(Announcement.id.desc()).limit(100).all()
    return [{"id": a.id, "title": a.title, "category": a.category, "priority": a.priority,
             "audience": a.audience, "deadline": a.deadline, "processed": a.processed} for a in rows]


@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db)):
    return [{"id": t.id, "title": t.title, "assignee": t.assignee, "due_date": t.due_date,
             "status": t.status} for t in db.query(Task).order_by(Task.due_date).all()]


@router.patch("/tasks/{task_id}/done")
def complete_task(task_id: int, db: Session = Depends(get_db)):
    t = db.get(Task, task_id)
    if not t:
        return {"error": "not found"}
    t.status = "done"
    db.commit()
    return {"id": t.id, "status": t.status}


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)):
    rows = db.query(AgentRun).order_by(AgentRun.id.desc()).limit(100).all()
    return [{"id": r.id, "announcement_id": r.announcement_id, "status": r.status,
             "used_llm": r.used_llm, "duration_seconds": r.duration_seconds,
             "minutes_saved": r.minutes_saved, "error": r.error} for r in rows]
