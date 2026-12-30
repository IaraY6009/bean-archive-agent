"""웹 서버(8100)를 켜고 브라우저를 연다.  uv run --group ocr run.py"""
import os, sys, threading, time, urllib.request, webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent; os.chdir(HERE)
env = HERE / ".env"
if env.exists():
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        k, sep, v = line.partition("=")
        if sep and not k.strip().startswith("#") and v.strip(): os.environ.setdefault(k.strip(), v.strip().strip('"'))
PORT = int(os.environ.get("PORT", 8100)); HOST = os.environ.get("HOST", "127.0.0.1")


def opened():
    from server.llm import models
    for _ in range(120):
        try: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/status", timeout=1); break
        except Exception: time.sleep(0.5)
    print(f"\n  Bean Archive가 열렸습니다: http://127.0.0.1:{PORT}\n  AI: {' → '.join(m[1] for m in models()) or '규칙 모드 (환경변수나 .env에 OPENAI_API_KEY나 GEMINI_API_KEY를 넣으면 AI로 바뀝니다)'}\n", flush=True)
    if "--no-open" not in sys.argv: webbrowser.open(f"http://127.0.0.1:{PORT}")


if __name__ == "__main__":
    import uvicorn
    threading.Thread(target=opened, daemon=True).start()
    uvicorn.run("server.app:app", host=HOST, port=PORT, log_level="warning")
