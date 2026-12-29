"""맛으로 찾기. 판매자가 적은 맛만 보고, AI 없이 코드가 고른다."""
import importlib.util, json, sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from server import taste
from server.app import app
from server.tools import index, search_taste

ROOT = Path(__file__).resolve().parent.parent
def ids(q): return [c["id"] for c in search_taste(q)["candidates"]]
def w(q): return {k: v for k, v in (taste.wish(q) or {}).items() if v}

@pytest.mark.parametrize("q,want", [
    ("고소하고 산미 없는 원두", {"want": [("nut", "roast")], "acid": -1}), ("산미가 강하지 않은 고소한 원두", {"want": [("nut", "roast")], "acid": -1}), ("신맛 싫어", {"acid": -1}), ("안 신 커피", {"acid": -1}), ("시지 않은 커피", {"acid": -1}),
    ("산미 있는 커피 추천해줘", {"acid": 1}), ("산미랑 쓴맛 둘 다 적은 커피", {"acid": -1, "bitter": -1}), ("묵직하고 쓰지 않은 원두", {"body": 1, "bitter": -1}), ("고소하지 않은 원두", {"avoid": [("nut", "roast")]}),
    ("디카페인 고소한 원두", {"want": [("nut", "roast")], "rest": ["디카페인"]}), ("에티오피아 산미 없는", {"acid": -1, "rest": ["에티오피아"]})])
def test_what_is_asked(q, want): assert w(q) == want

@pytest.mark.parametrize("q", ["디카페인", "크리스마스 블렌드", "에티오피아 예가체프", "허니", "신성한 커피", "다크우드", ""])
def test_a_name_is_not_a_taste(q): assert taste.wish(q) is None

def test_what_is_found_fits():
    t = taste.notes()
    for i in ids("고소하고 산미 없는 원두"): assert {"nut", "roast"} & set(t[i]["kinds"]) and t[i]["acid"] <= 2
    for i in ids("산미 있는 커피"): assert t[i].get("acid", 5) >= 4
    for i in ids("고소하지 않은 원두"): assert not {"nut", "roast"} & set(t[i]["kinds"])
    got = search_taste("고소하고 산미 없는 원두")["candidates"]; assert len({c["roaster"] for c in got[:5]}) == 5 and [c["more"] for c in got[:6]] == [False] * 5 + [True] and all("산미 적음" in c["taste"] and c["country"] == "KR" for c in got[:5])

def test_an_origin_or_a_roaster_narrows_it():
    p = index().by_id; assert (a := ids("에티오피아 산미 없는")) and all("에티오피아" in p[i]["origin"] for i in a)
    assert (a := ids("디카페인 고소한 원두")) and all("디카페인" in json.dumps(p[i], ensure_ascii=False) for i in a)

def test_a_bean_name_is_never_taken_for_a_taste():
    """원두 이름을 그대로 적으면 맛으로 빠지지 않는다. '고소한 커피'처럼 맛과 이름이 같은 것은 그 원두를 맨 앞에 둔다."""
    for p in index().items:
        for n in {p["name_ko"], p["name"], f"{p['roaster_ko']} {p['name_ko']}"} - {None, ""}:
            r = search_taste(n); assert r["verdict"] == "none" or r["candidates"][0]["id"] == p["id"] or n in {x["name_ko"] for x in map(index().by_id.get, (c["id"] for c in r["candidates"][:3]))}, n

def test_every_note_belongs_to_a_known_bean_and_is_on_the_scale():
    t = taste.notes(); assert len(t) > 500 and set(t) <= set(index().by_id)
    for v in t.values(): assert (v["notes"] or v["kinds"] or v.keys() & {"acid", "body", "bitter"}) and set(v["kinds"]) <= set(taste.KINDS) and all(1 <= v[k] <= 5 for k in ("acid", "body", "bitter") if k in v)

def test_a_bean_named_only_by_its_process_is_not_offered_for_every_bag():
    say = lambda **k: [h["id"] for h in index().bag(k.get("roaster", ""), k["name"], k.get("raw", ""))[1][:5]]
    plain = next(p["id"] for p in index().items if p["name_ko"] == "내추럴 커피"); assert plain not in say(name="Guatemala Maracatu Montha Natural") and plain == say(roaster="블랙로드커피", name="내추럴 커피")[0]

def test_taste_is_deployed(): assert "!/data/taste.json" in (ROOT / ".vercelignore").read_text(encoding="utf-8").split()

def test_the_agent_answers_without_ai():
    with TestClient(app, base_url="http://127.0.0.1:8100") as c:
        code = c.post("/api/shelf").json()["code"]; ask = lambda q: json.loads(c.post("/api/find", data={"shelf": code, "text": q}).text.strip().split("\n\n")[-1][6:])
        r = ask("고소하고 산미 없는 원두"); assert r["type"] == "choose" and all(x["taste"] for x in r["candidates"]); assert ask("다크우드")["type"] == "saved"


def test_most_domestic_beans_on_sale_have_a_taste():
    live = [p for p in index().items if p["country"] == "KR" and not p["ended"]]; none = [p for p in live if not (t := taste.notes().get(p["id"])) or not (t["notes"] or t["kinds"])]
    assert len(none) * 20 < len(live)


def test_short_labels_in_a_page_are_read():
    sys.path.insert(0, str(ROOT / "ingest")); u = importlib.util
    s = u.spec_from_file_location("ingest_taste", ROOT / "ingest" / "taste.py"); m = u.module_from_spec(s); s.loader.exec_module(m)
    assert m.words("Cup: 럼. 파인애플. 옐로 플라워. 코코넛 워터")[:2] == ["럼", "파인애플"]
    assert m.words("관능: 볶은 아몬드 · 호두 · 카라멜 (시티 로스팅)") == ["볶은 아몬드", "호두", "카라멜"]
    assert m.words("#복숭아 #구아바 #밀크초콜릿") == ["복숭아", "구아바", "밀크초콜릿"]
