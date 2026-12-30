"""사용자가 알려 준 틀린 정보를 최근 것부터 보여 준다.

      uv run ingest/reports.py                                       PC의 기록
      uv run --no-dev --env-file .env.local ingest/reports.py       배포한 서버의 기록(DATABASE_URL이 있을 때)
"""
import sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
KIND = {"recipe": "추출법", "bean": "원두 설명", "sale": "판매 여부", "link": "링크", "etc": "그 밖에"}


def main():
    from server.tools import bean_of, store
    got = store().reports(); print(f"{len(got)}건")
    for r in got:
        try: p = bean_of(r["bean"]); name = f"{p['roaster_ko']} {p['name_ko']}"
        except KeyError: name = "목록에서 빠진 원두"
        print(time.strftime("%Y-%m-%d %H:%M", time.localtime(r["at"])), KIND.get(r["kind"], r["kind"]), "|", name, r["bean"], "|", r["recipe"], "|", r["words"].replace("\n", " / "))


if __name__ == "__main__": main()
