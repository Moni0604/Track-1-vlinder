# CampusFlow Autopilot — Track 1 (Python + plain HTML only)

**Chore automated:** every college notice has to be read, classified, forwarded to the right
people, put on calendars, added to the club's tracker sheet and followed up. CampusFlow does the
whole thing in one click (or by dropping a `.txt` into `inbox/`).

```
notice -> classify (Groq LLM, rule fallback) -> route -> ACT -> log
                                                        |- create task (DB)
                                                        |- email to right lists + .ics invite
                                                        |- append row to Excel tracker
```

| Requirement | Where |
|---|---|
| **Acts** | real emails (SMTP or `.eml` files in `outbox/`), `.ics` invites, tasks, `data/campusflow_tracker.xlsx` |
| **Routes** | `app/services/routing.py` — department lists + category owner + HOD escalation for high priority |
| **Proves value** | dashboard "Before vs After" + `GET /api/analytics` (runs, success %, hours saved) |
| **Reliable** | duplicate detection, LLM->rules fallback, output validation, email failure never loses the task, every run logged |

## Run (Python 3.9 or newer)
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env  -> then add GROQ_API_KEY
python run.py                 # opens http://127.0.0.1:8000
```
Dashboard buttons: *Run Autopilot* (paste a notice), *Load 6 sample notices*, *Scan inbox/ folder*,
*Reset demo data*. API docs at `/docs`. Tests: `python -m pytest -q tests`.

## Make it real
1. Put your Groq key in `.env` (`GROQ_API_KEY=...`). Never put it in code or share it.
2. Replace the example addresses in `app/services/routing.py`.
3. For real mail set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` (Gmail: smtp.gmail.com + App Password).

## Demo script for judges (3 min)
1. Reset -> empty dashboard. 2. Paste one notice -> show classification, task, email, sheet row.
3. Load 6 samples -> before/after card. 4. Open an email preview (shows the calendar invite).
5. Download the Excel tracker. 6. Paste the same notice again -> "duplicate skipped".
