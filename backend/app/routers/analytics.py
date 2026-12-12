"""
Analytics API Router.

Fixes vs. the original:
  * counts are computed in SQL (GROUP BY) instead of loading every row into memory
  * plain `def` endpoint: SQLAlchemy Session is synchronous, and `async def` would
    block the event loop while querying
  * adds the "prove its value" numbers: runs, success rate, time saved, LLM usage
"""
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import config
from app.database.connection import get_db
from app.models.agent_run import AgentRun
from app.models.announcement import Announcement
from app.models.task import Task

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _counts(db: Session, column, default: str) -> dict[str, int]:
    rows = db.query(column, func.count()).group_by(column).all()
    out: dict[str, int] = {}
    for key, n in rows:
        k = key or default
        out[k] = out.get(k, 0) + n
    return out


@router.get("")
def get_analytics(db: Session = Depends(get_db)):
    runs_total = db.query(func.count(AgentRun.id)).scalar() or 0
    ok = db.query(func.count(AgentRun.id)).filter(AgentRun.status == "success").scalar() or 0
    saved_min = db.query(func.coalesce(func.sum(AgentRun.minutes_saved), 0.0)).scalar()
    agent_sec = db.query(func.coalesce(func.sum(AgentRun.duration_seconds), 0.0)).scalar()
    llm_runs = db.query(func.count(AgentRun.id)).filter(AgentRun.used_llm.is_(True)).scalar() or 0

    return {
        "announcements_by_category": _counts(db, Announcement.category, "Other"),
        "tasks_by_status": _counts(db, Task.status, "pending"),
        "runs_by_status": _counts(db, AgentRun.status, "unknown"),
        "value": {
            "items_processed": runs_total,
            "success_rate_pct": round(100 * ok / runs_total, 1) if runs_total else 0.0,
            "llm_runs": llm_runs,
            "rule_fallback_runs": runs_total - llm_runs,
            "manual_baseline_minutes_per_item": config.MANUAL_MINUTES_PER_ITEM,
            "manual_time_hours": round(runs_total * config.MANUAL_MINUTES_PER_ITEM / 60, 2),
            "agent_time_seconds": round(agent_sec, 2),
            "time_saved_hours": round(saved_min / 60, 2),
        },
    }
