"""상품 사진의 봉투에 인쇄된 낱말을 모은다. 로스터 이름을 못 읽은 봉투가 어느 로스터의 것인지 짐작할 때 쓴다(server/search.py의 signs).
사용: uv run --env-file .env ingest/bags.py <사진 폴더>   사진 이름은 원두 id나 코케 상품 번호.jpg. AI로 읽고 → data/bags.json
      uv run ingest/bags.py --from 읽은것.json ...          이미 읽어 둔 것을 지금 있는 bags.json에 더한다(같은 원두는 새로 읽은 것으로 바꾼다). 값은 읽은 칸들이나 글자 하나
사진과 문장은 저장하지 않는다. 봉투에 있던 낱말을 가나다순으로만 둔다. 봉투가 아닌 사진(로고만 있는 그림 등)은 뺀다.
"""
import asyncio, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from server.search import Index, printed
NOT_BAG = {"make your own flavors koke"}


def build(reads: dict, skip=()) -> list[dict]:
    ix = Index(bags=[]); by = {u.rsplit("/", 1)[1]: p for p in ix.items for u in (p["url"], *p.get("also", [])) if "koke.kr/" in u} | ix.by_id; out = []
    for k, v in sorted(reads.items()):
        if isinstance(v, str): v = {"raw": v}
        w = printed(" ".join(v.get(f) or "" for f in ("roaster", "roaster_ko", "product", "raw")))
        if k in by and k not in skip and w and " ".join((v.get("raw") or "").lower().split()) not in NOT_BAG: out.append({"id": by[k]["id"], "words": sorted(w)})
    return out


async def read(folder):
    from server import llm, vision
    out = {}
    for f in sorted(Path(folder).glob("*.jpg")):
        try: out[f.stem] = (await vision.read_with_llm(llm.connect(), vision.clean(f.read_bytes())))[0].model_dump()
        except (RuntimeError, ValueError) as e: print(f.stem, e)
        time.sleep(4)   # 무료 사용량은 1분에 몇 번으로 정해져 있다
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); a = sys.argv[1:]; reads = {}
    if a[0] == "--from": [reads.update(json.loads(Path(f).read_text(encoding="utf-8"))) for f in a[1:]]
    else: reads = asyncio.run(read(a[0]))
    b = build(reads); had = ROOT / "data" / "bags.json"
    if a[0] == "--from" and had.exists(): b = sorted(({x["id"]: x for x in json.loads(had.read_text(encoding="utf-8"))} | {x["id"]: x for x in b}).values(), key=lambda x: x["id"])
    (ROOT / "data" / "bags.json").write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in b) + "\n]\n", encoding="utf-8", newline="\n"); print("봉투", len(b))
