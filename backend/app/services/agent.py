"""The Autopilot pipeline: ingest -> classify -> route -> act -> log."""
import hashlib
import json
import logging
import time

from sqlalchemy.orm import Session

from app import config
from app.models.agent_run import AgentRun
from app.models.announcement import Announcement
from app.models.task import Task
from app.services import actions, classifier, routing

log = logging.getLogger("campusflow.agent")


def _hash(title: str, body: str) -> str:
    return hashlib.sha256(f"{title.strip().lower()}|{body.strip().lower()}".encode()).hexdigest()


def process_announcement(db: Session, title: str, body: str, source: str = "manual") -> dict:
    """Idempotent: submitting the same announcement twice does nothing the 2nd time."""
    h = _hash(title, body)
    existing = db.query(Announcement).filter_by(content_hash=h).first()
    if existing:
        return {"announcement_id": existing.id, "status": "duplicate_skipped"}

    start = time.perf_counter()
    ann = Announcement(content_hash=h, source=source, title=title, body=body)
    db.add(ann)
    db.commit()

    done: list[dict] = []
    errors: list[str] = []
    used_llm = False
    try:
        info, used_llm = classifier.classify(title, body)
        ann.category, ann.priority = info["category"], info["priority"]
        ann.audience, ann.deadline = info["audience"], info["deadline"]
        db.commit()
        done.append({"step": "classified", "category": info["category"], "priority": info["priority"],
                     "deadline": info["deadline"].isoformat() if info["deadline"] else None})

        dest = routing.route(info["category"], info["priority"], info["audience"])

        # Action 1: create a task when something is required of students
        if info["action_required"] and info["task_title"]:
            task = Task(announcement_id=ann.id, title=info["task_title"],
                        assignee=info["audience"], due_date=info["deadline"])
            db.add(task)
            db.commit()
            done.append({"step": "task_created", "task_id": task.id, "title": task.title})

        # Action 2: forward to the right people, with a calendar invite if dated
        try:
            ics = (actions.build_ics(info["task_title"] or title, info["deadline"], info["summary"])
                   if info["deadline"] else None)
            tag = "URGENT" if info["priority"] == "high" else info["category"]
            result = actions.send_email(
                dest["to"], dest["cc"], f"[{tag}] {title}",
                f"{info['summary']}\n\nAudience: {info['audience']}\n"
                f"Deadline: {info['deadline'] or 'none stated'}\n\n--- Original ---\n{body}", ics)
            done.append({"step": "email_sent", "via": result, "to": dest["to"], "cc": dest["cc"],
                         "calendar_invite": bool(ics)})
        except Exception as e:  # email failure must not lose the classified data/task
            errors.append(f"email: {e}")
            log.exception("email failed")

        # Action 3: log to the Excel tracker (the club's "source of truth" sheet)
        try:
            path = actions.append_to_sheet({"title": title, "category": info["category"],
                "priority": info["priority"], "audience": info["audience"],
                "deadline": info["deadline"], "to": dest["to"], "cc": dest["cc"]})
            done.append({"step": "sheet_updated", "file": path})
        except Exception as e:
            errors.append(f"sheet: {e}")
            log.exception("sheet failed")

        ann.processed = not errors
        db.commit()
    except Exception as e:
        db.rollback()
        errors.append(str(e))
        log.exception("pipeline failed")

    elapsed = time.perf_counter() - start
    status = "failed" if errors and not done else "partial" if errors else "success"
    saved = max(config.MANUAL_MINUTES_PER_ITEM - elapsed / 60, 0) if status != "failed" else 0.0
    db.add(AgentRun(announcement_id=ann.id, status=status, used_llm=used_llm,
                    actions=json.dumps(done), error="; ".join(errors) or None,
                    duration_seconds=round(elapsed, 3), minutes_saved=round(saved, 2)))
    db.commit()
    return {"announcement_id": ann.id, "status": status, "used_llm": used_llm,
            "actions": done, "errors": errors}
