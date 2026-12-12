"""Folder intake: any .txt/.md file dropped in ./inbox is processed, then MOVED to ./processed.
First line = title, rest = body. (A .json file may hold {"title","body"}.)"""
import json
import shutil
import time
from pathlib import Path

from app import config
from app.database.connection import SessionLocal, init_db
from app.services.agent import process_announcement


def _read(path: Path) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if path.suffix == ".json":
        d = json.loads(text)
        return d["title"], d["body"]
    first, _, rest = text.partition("\n")
    return first.strip(), (rest.strip() or first.strip())


def process_inbox() -> list[dict]:
    config.INBOX_DIR.mkdir(parents=True, exist_ok=True)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for f in sorted(config.INBOX_DIR.iterdir()):
        if f.suffix.lower() not in (".txt", ".md", ".json"):
            continue
        db = SessionLocal()
        try:
            title, body = _read(f)
            r = process_announcement(db, title, body, source=f"inbox:{f.name}")
            dest = config.PROCESSED_DIR / f.name
            if dest.exists():
                dest = config.PROCESSED_DIR / f"{int(time.time())}-{f.name}"
            shutil.move(str(f), str(dest))  # real-world action: file moved
            results.append({"file": f.name, **r})
        except Exception as e:  # bad file never blocks the rest
            results.append({"file": f.name, "status": "failed", "errors": [str(e)]})
        finally:
            db.close()
    return results


if __name__ == "__main__":
    import sys
    init_db()
    watch = "--watch" in sys.argv
    while True:
        for r in process_inbox():
            print(r["file"], "->", r["status"])
        if not watch:
            break
        time.sleep(5)
