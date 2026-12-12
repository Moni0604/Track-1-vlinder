"""Verify your Groq key works BEFORE the demo:   python check_groq.py"""
from app import config
from app.services.classifier import classify_with_llm

if not config.GROQ_API_KEY:
    raise SystemExit("GROQ_API_KEY missing. Create backend/.env (copy .env.example) and set it.")
try:
    print(classify_with_llm("Exam fee last date", "Pay the semester exam fee before 2026-12-14. CSE Year 3."))
    print("Groq OK")
except Exception as e:
    print("Groq FAILED:", e, "\n(401 = bad/revoked key, 429 = rate limit, 404/400 = wrong GROQ_MODEL)")
