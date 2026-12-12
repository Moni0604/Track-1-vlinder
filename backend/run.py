"""Start CampusFlow from anywhere:  python run.py   ->  http://127.0.0.1:8000"""
import os
import socket
import sys
import threading
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)                 # relative paths (db, inbox, outbox, static) must resolve here
sys.path.insert(0, HERE)

PORT = int(os.getenv("PORT", "8000"))


def _open_when_ready():
    for _ in range(60):        # wait up to ~30s for the server instead of guessing a delay
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)) == 0:
                webbrowser.open(f"http://127.0.0.1:{PORT}")
                return
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        import uvicorn
        import fastapi, sqlalchemy, httpx, dotenv, openpyxl  # noqa: F401
    except ImportError as e:
        sys.exit(f"Missing package: {e.name}\nRun:  pip install -r requirements.txt")
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"Port {PORT} is already in use. Close the other program or run:  set PORT=8001  (then python run.py)")
    threading.Thread(target=_open_when_ready, daemon=True).start()
    print(f"Starting CampusFlow on http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    uvicorn.run("app.main:app", host="127.0.0.1", port=PORT)
