"""평가표를 만든다.  uv run eval/run_eval.py [봉투 사진 폴더]
AI로 읽은 사진도 재려면  uv run --env-file .env eval/run_eval.py <봉투 사진 폴더>
사진 파일 이름은 코케 상품 번호다. 사진은 저작권 때문에 저장소에 넣지 않는다."""
import asyncio, json, random, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
from server import agent, llm, search as S, tools, vision
from server.check import check
from server.search import Index
from tests.test_core import BROKEN, OK

ix = Index(); random.seed(7); PARTS = 4
def typo(s):
    w = s.split(); i = max(range(len(w)), key=lambda k: len(w[k])); c = w[i]
    if len(c) > 3: k = random.randrange(1, len(c) - 1); w[i] = c[:k] + c[k + 1:]
    return " ".join(w)
KINDS = {"한국어 이름 + 로스터": lambda p: f"{p['roaster_ko']} {p['name_ko']}", "원래 이름 + 로스터": lambda p: f"{p['roaster']} {p['name']}", "한국어 이름만": lambda p: p["name_ko"], "한국어 이름에서 한 글자 빠짐": lambda p: f"{p['roaster_ko']} {typo(p['name_ko'])}"}
FAKE = [f"{r} {b}" for r in ["스타벅스", "블루보틀", "테라로사", "프릳츠", "모모스", "커피리브레", "세이커피", "팀윈들보"] for b in ["에티오피아 시다모 벤사", "콜롬비아 우일라 수프리모", "과테말라 엘 인헤르토", "하우스 블렌드", "케냐 키암부 AB"]]
# 국내 목록을 넓히면서 실제로 생긴 두 원두는 '없는 원두'에서 빼고 다른 이름으로 채운다
FAKE = [x for x in FAKE if x not in ("모모스 과테말라 엘 인헤르토", "커피리브레 에티오피아 시다모 벤사", "스타벅스 하우스 블렌드")] + ["이디야 하우스 블렌드", "모모스 하와이 코나 엑스트라 팬시", "커피리브레 자메이카 블루마운틴"]


def names(k, part):
    """이름을 바꿔 물은 결과 하나의 일부(part번째 조각)를 센다."""
    random.seed(7); Q = [(p, KINDS[k](p)) for p in ix.items]; ok = wrong = pick = miss = 0
    for p, q in Q[part::PARTS]:
        h = ix.search(q); d = ix.decide(h)
        if d == "confirm": ok += h[0]["id"] == p["id"]; wrong += h[0]["id"] != p["id"]
        elif d == "choose" and p["id"] in [x["id"] for x in h[:3]]: pick += 1
        else: miss += 1
    return dict(n=len(Q[part::PARTS]), confirmed=ok, wrong=wrong, in_top3=pick, missed=miss)


def queries(name):
    """다른 AI가 이 목록을 보지 않고 원래 상품명만 보고 쓴 한글 검색어."""
    raw = Index(); c = dict(n=0, confirmed=0, wrong=0, in_top3=0, missed=0, first=0, first_original_text=0)
    for p in raw.items: raw.db.execute("update f set body=? where id=?", (S.norm(f"{p['name']} {p['roaster']}"), p["id"]))
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        if "|" not in line: continue
        i, q = (x.strip() for x in line.split("|", 1))
        if i not in ix.by_id: continue   # 검토에서 뺀 상품(묶음 상품 등)
        h = ix.search(q); d = ix.decide(h); ids = [x["id"] for x in h[:3]]; c["n"] += 1
        c["confirmed" if d == "confirm" and ids[0] == i else "wrong" if d == "confirm" else "in_top3" if d == "choose" and i in ids else "missed"] += 1
        c["first"] += ids[:1] == [i]; c["first_original_text"] += raw.lexical(q)[:1] == [i]
    return c


def methods():
    """한국어 이름으로 물었을 때 1위 적중: 원래 상품명 글자 검색과 이 서비스."""
    raw = Index()
    for p in raw.items: raw.db.execute("update f set body=? where id=?", (S.norm(f"{p['name']} {p['roaster']}"), p["id"]))
    foreign = [p for p in ix.items if p["country"] != "KR"]; q = lambda p: p["name_ko"]; hit = lambda f: sum(bool(r := f(p)) and r[0] == p["id"] for p in foreign)
    return dict(n=len(foreign), original_text=hit(lambda p: raw.lexical(q(p))), combined=hit(lambda p: [h["id"] for h in ix.search(q(p))]))


def photos(folder, ai=False):
    """ai=False는 PC의 글자 인식, True는 AI로 읽는다. AI가 바빠 답하지 못한 사진은 verdict가 failed다."""
    rows = []; kr = {p["url"].rsplit("/", 1)[1]: p for p in ix.items if p["country"] == "KR"}; kr["119"] = ix.by_id["kr-198"]   # 119번은 다른 판매처 주소로 실려 있다
    for f in sorted(Path(folder).glob("*.jpg")):
        t = time.time(); data = vision.clean(f.read_bytes()); p = kr.get(f.stem)
        try: b = asyncio.run(vision.read_with_llm(llm.connect(), data))[0] if ai else None; text = "" if ai else vision.ocr(data)
        except RuntimeError: rows.append(dict(photo=f.stem, bean=p and p["name_ko"], verdict="failed", right=False, offered=False)); continue
        if ai: s = tools.search_bag(b); d, h = s["verdict"], agent.top(s["candidates"])   # 화면에 보이는 후보까지만 센다
        else: h = ix.search(text, photo=True); d = ix.decide(h, True); h = h[:3]
        rows.append(dict(photo=f.stem, bean=p and p["name_ko"], verdict=d, right=bool(p) and bool(h) and d == "confirm" and h[0]["id"] == p["id"], offered=bool(p) and d == "choose" and p["id"] in [x["id"] for x in h], seconds=round(time.time() - t, 2)))
        if ai: time.sleep(6)   # 무료 사용량은 1분에 몇 번으로 정해져 있다
    return rows


def korea_none():
    """다른 AI가 쓴, 목록에 없을 국내 원두 검색어. 확정하면 틀린 것이다."""
    q = [x for x in (HERE / "queries_korea_none.txt").read_text(encoding="utf-8").splitlines() if x.strip()]; d = [ix.decide(ix.search(x)) for x in q]
    return dict(n=len(q), wrong=d.count("confirm"), offered=d.count("choose"), none=d.count("none"))


def measure():
    """서로 기대지 않는 측정을 여러 프로세스로 나눠 함께 돌린다. 숫자는 차례로 돌릴 때와 같다."""
    with ProcessPoolExecutor(8) as ex:
        ns = {k: [ex.submit(names, k, i) for i in range(PARTS)] for k in KINDS}; m = ex.submit(methods)
        r = {k: ex.submit(queries, f"queries_{f}.txt") for k, f in (("korea", "korea"), ("unseen", "unseen"), ("unseen_world", "world"), ("tuned", "tuned"))}; none = ex.submit(korea_none)
        add = lambda fs: {x: sum(f.result()[x] for f in fs) for x in fs[0].result()}
        return {"korea": r["korea"].result(), "korea_none": none.result(), **{k: r[k].result() for k in ("unseen", "unseen_world", "tuned")}, "names": {k: add(v) for k, v in ns.items()}, "methods": m.result(), "unknown": dict(n=len(FAKE), wrong=sum(ix.decide(ix.search(q)) == "confirm" for q in FAKE)),
                "check": dict(n=len(BROKEN), blocked=sum(not check(OK | {k: [{"t": a, "to_g": b} for a, b in v] if k == "steps" else v})["ok"] for k, v in BROKEN))}


if __name__ == "__main__":
    r = measure()
    out = HERE / "results.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    if len(sys.argv) > 1:
        r["photos"] = photos(sys.argv[1])
        if llm.models(): r["photos_ai"] = photos(sys.argv[1], True)
    r = {k: old[k] for k in ("photos", "photos_ai") if k in old} | r   # 재지 않은 사진 결과는 지난번 것을 남긴다
    out.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
