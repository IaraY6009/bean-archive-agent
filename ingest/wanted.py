"""사용자가 찾았지만 목록에 없던 원두를 많이 찾은 순서로 보여 준다. 다음에 무엇을 더할지 정할 때 쓴다.

사용: uv run --no-dev ingest/wanted.py                             PC의 기록
      uv run --no-dev --env-file .env.local ingest/wanted.py       배포한 서버의 기록(DATABASE_URL이 있을 때)
누가 찾았는지는 처음부터 저장하지 않는다. 이름과 횟수만 있다.
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server.tools import store

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); rows = store().wants(100)
    for r in rows: print(f"{r['n']}번  {r['name']}  (마지막 {time.strftime('%Y-%m-%d', time.localtime(r['at']))})")
    if not rows: print("아직 없습니다.")
