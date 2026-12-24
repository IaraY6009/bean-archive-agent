"""data/videos.json의 공식 추출 영상이 아직 열리는지, 채널이 그대로인지 확인한다. 유튜브가 공개한 oEmbed만 쓰고 검색이나 영상 페이지는 받지 않는다.

uv run ingest/videos.py
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx

FILE = Path(__file__).resolve().parent.parent / "data" / "videos.json"


def look(c, v):
    for n in range(3):
        r = c.get("https://www.youtube.com/oembed", params={"format": "json", "url": f"https://www.youtube.com/watch?v={v['id']}"})
        if r.status_code != 429: break
        time.sleep(3 * (n + 1))
    if r.status_code != 200: return v["id"], f"열리지 않음({r.status_code})"
    return v["id"], None if r.json()["author_name"].strip() == v["channel"] else f"채널이 다름: {r.json()['author_name']}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); vs = json.loads(FILE.read_text(encoding="utf-8"))
    with httpx.Client(timeout=20) as c, ThreadPoolExecutor(4) as x: bad = [r for r in x.map(lambda v: look(c, v), vs) if r[1]]
    print(f"영상 {len(vs)}개, 문제 {len(bad)}개", *bad, sep="\n"); sys.exit(bool(bad))
