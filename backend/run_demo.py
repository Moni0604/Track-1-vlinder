"""Run the whole workflow on sample data and print a before/after report.
    python run_demo.py
"""
import json
from app import config
from app.database.connection import SessionLocal, init_db
from app.services.agent import process_announcement
from app.routers.analytics import get_analytics

init_db()
db = SessionLocal()
items = json.load(open(str(__import__("pathlib").Path(__file__).parent / "sample_data" / "announcements.json")))

print(f"Mode: {'Groq LLM' if config.GROQ_API_KEY else 'rule-based fallback (no GROQ_API_KEY set)'}")
print(f"Email: {'SMTP' if config.SMTP_HOST else 'writing .eml files to ./' + config.OUTBOX_DIR}\n")
for it in items:
    r = process_announcement(db, it["title"], it["body"], "demo")
    print(f"- {it['title'][:48]:<48} -> {r['status']}")
    for a in r.get("actions", []):
        print("    ", a)

v = get_analytics(db)["value"]
print("\n=== BEFORE / AFTER ===")
print(f"Manual:    {v['items_processed']} items x {v['manual_baseline_minutes_per_item']} min = {v['manual_time_hours']} h")
print(f"Autopilot: {v['agent_time_seconds']} s total, success rate {v['success_rate_pct']}%")
print(f"Time saved: {v['time_saved_hours']} h")
