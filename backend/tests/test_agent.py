import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["GROQ_API_KEY"] = ""
os.environ["OUTBOX_DIR"] = "/tmp/cf_outbox"

import pytest
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.models import agent_run, announcement, task  # noqa
from app.services import classifier
from app.services.agent import process_announcement
from app.routers.analytics import get_analytics


@pytest.fixture()
def db():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng, expire_on_commit=False)()
    yield s
    s.close()


def test_exam_routed_and_task_created(db):
    r = process_announcement(db, "CSE Year 3 internal test", "Internal test on 2026-12-18 09:30. CSE Year 3.")
    assert r["status"] == "success"
    steps = {a["step"] for a in r["actions"]}
    assert {"classified", "task_created", "email_sent"} <= steps
    mail = next(a for a in r["actions"] if a["step"] == "email_sent")
    assert "cse-students@college.example" in mail["to"]
    assert "exam-cell@college.example" in mail["cc"] and mail["calendar_invite"]


def test_duplicate_is_skipped(db):
    process_announcement(db, "Fee deadline", "Pay exam fee before 2026-12-14")
    assert process_announcement(db, "Fee deadline", "Pay exam fee before 2026-12-14")["status"] == "duplicate_skipped"
    assert get_analytics(db)["value"]["items_processed"] == 1


def test_llm_failure_falls_back_to_rules(db, monkeypatch):
    monkeypatch.setattr(classifier.config, "GROQ_API_KEY", "x")
    monkeypatch.setattr(classifier, "classify_with_llm", lambda t, b: (_ for _ in ()).throw(RuntimeError("down")))
    r = process_announcement(db, "Placement drive", "TCS placement drive, register by 2026-12-20")
    assert r["status"] == "success" and r["used_llm"] is False


def test_garbage_llm_output_is_sanitised():
    out = classifier._normalise({"category": "Nonsense", "priority": "ASAP", "deadline": "not-a-date"}, "T")
    assert out["category"] == "Other" and out["priority"] == "medium" and out["deadline"] is None


def test_analytics_empty_db(db):
    v = get_analytics(db)
    assert v["value"]["items_processed"] == 0 and v["announcements_by_category"] == {}


def test_exam_fee_is_fees_not_exam():
    assert classifier.classify_with_rules("Exam fee deadline", "Pay the semester exam fee by 2026-12-14")["category"] == "Fees"


def test_sheet_and_api_flow(tmp_path, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "TRACKER_PATH", str(tmp_path / "t.xlsx"))
    monkeypatch.setattr(config, "OUTBOX_DIR", str(tmp_path / "out"))
    from app.main import app
    from fastapi.testclient import TestClient
    c = TestClient(app)
    c.post("/api/reset")
    r = c.post("/api/demo/load").json()
    assert len(r) == 6 and all(x["status"] == "success" for x in r)
    assert len(c.get("/api/outbox").json()) == 6
    assert c.get("/api/tracker.xlsx").status_code == 200
    from openpyxl import load_workbook
    assert load_workbook(tmp_path / "t.xlsx").active.max_row == 7  # header + 6
    name = c.get("/api/outbox").json()[0]
    assert "Subject:" in c.get(f"/api/outbox/{name}").text
    assert c.get("/api/outbox/..%2f..%2fetc%2fpasswd").status_code == 404
    assert c.post("/api/demo/load").json()[0]["status"] == "duplicate_skipped"
    assert c.get("/").status_code == 200
    c.post("/api/reset")
