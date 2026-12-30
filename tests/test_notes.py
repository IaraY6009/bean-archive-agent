"""사용자가 원두마다 남기는 것(로스팅 날짜, 맛, 나만의 레시피)과 사진 판정, 목록 갱신 도구."""
import datetime, io, json, sys, time
from pathlib import Path
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from server import agent, look, tools, vision
from server.app import app
from server.store import Store
from server.tools import index, store
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ingest"))
NOW = datetime.date(2026, 12, 28)

@pytest.fixture(scope="module")
def c():
    with TestClient(app, base_url="http://127.0.0.1:8100") as x: yield x

def last(r): return json.loads(r.text.strip().split("\n\n")[-1][6:])
def new(c, *names):
    code = c.post("/api/shelf").json()["code"]
    for n in names: assert last(c.post("/api/find", data={"shelf": code, "text": n}))["type"] == "saved"
    return code
def put(c, code, what, **d): return c.post(f"/api/shelf/{code}/{what}", data=d)
def first(c, code): return c.get(f"/api/shelf/{code}").json()[0]
def my(**k): return {"base": "하리오 V60|", "at": 5, "own": True, "method": "filter", "tool": "하리오 V60", "dose_g": 18, "water_g": 270, "yield_g": None, "temp_c": [92, 92], "time_s": [150, 150], "grind": "코만단테 22클릭", "steps": [{"t": 0, "to_g": 50, "label": "뜸 들이기"}, {"t": 40, "to_g": 270, "label": "붓기"}]} | k

# 로스팅 날짜
@pytest.mark.parametrize("label,text,day", [
    ("로스팅 일자", "2026.12.20", "2026-12-20"), ("볶은 날", "26.12.20", "2026-12-20"), ("Roasted on", "20 DEC 2026", "2026-12-20"), ("Roasted on", "Dec 20, 2026", "2026-12-20"), ("로스팅", "12월 20일", "2026-12-20"), ("로스팅일", "20261220", "2026-12-20"),
    ("소비기한", "2027.12.20", None), ("로스팅일로부터 1년까지", "2026.12.20", None), (None, "2026.12.20", None), ("로스팅", "2027.01.05", None), ("로스팅", "2021.09.25", None), ("로스팅", "25.12.26", None), ("로스팅", "13.45.99", None)])
def test_roast_date_is_never_guessed(label, text, day): assert vision.roasted_on(label, text, NOW) == day

def test_roast_date_is_kept_changed_and_cleared(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]; assert first(c, code)["roasted"] is None
    assert put(c, code, "roasted", bean=b, on="2026-12-01").status_code == 200 and first(c, code)["roasted"] == "2026-12-01"
    for bad in ("2999-01-01", "2026-13-01", "어제", "20261201"): assert put(c, code, "roasted", bean=b, on=bad).status_code == 422
    put(c, code, "roasted", bean=b, on=""); assert first(c, code)["roasted"] is None
    assert put(c, code, "roasted", bean="kr-999999", on="2026-12-01").status_code == 404 and put(c, "AAAA-AAAA-AAAA", "roasted", bean=b, on="2026-12-01").status_code == 404

def test_date_read_from_a_photo_survives_choosing(c):
    """사진에서 읽은 날짜는 원두를 고른 뒤에 적힌다."""
    code = c.post("/api/shelf").json()["code"]; r = last(c.post("/api/find", data={"shelf": code, "text": "파나마 게이샤", "roasted": "2026-12-10"})); assert r["type"] == "choose" and r["roasted"] == "2026-12-10"
    last(c.post("/api/find", data={"shelf": code, "chosen": r["candidates"][0]["id"], "roasted": r["roasted"]})); assert first(c, code)["roasted"] == "2026-12-10"

# 맛
def test_taste_is_one_per_brew(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]
    for at, w in ((1000, "sour"), (2000, "good"), (1000, "bitter")): assert put(c, code, "taste", bean=b, at=at, word=w, tool="하리오 V60").status_code == 200
    assert [(t["at"], t["word"]) for t in first(c, code)["tastes"]] == [(2000, "good"), (1000, "bitter")]
    put(c, code, "taste", bean=b, at=2000, word=""); assert len(first(c, code)["tastes"]) == 1
    assert put(c, code, "taste", bean=b, at=1, word="최고").status_code == 422
    for at in range(10, 20): put(c, code, "taste", bean=b, at=at, word="good")
    assert len(first(c, code)["tastes"]) == 5

# 나만의 레시피
def test_own_recipe_is_checked_and_the_official_stays(c):
    code = new(c, "다크우드"); x = first(c, code); b, before = x["card"]["id"], x["card"]["recipes"]
    r = put(c, code, "mine", bean=b, recipes=json.dumps([my()])); assert r.status_code == 200 and r.json()["recipes"][0]["mode"] == "timed"
    x = first(c, code); assert x["mine"][0]["dose_g"] == 18 and x["card"]["recipes"] == before
    for bad in (my(dose_g=500), my(water_g=100), my(steps=[{"t": 40, "to_g": 200, "label": ""}, {"t": 10, "to_g": 270, "label": ""}]), my(temp_c=[96, 90]), my(own=False), my(dose_g="많이")): assert put(c, code, "mine", bean=b, recipes=json.dumps([bad])).status_code == 422
    assert put(c, code, "mine", bean=b, recipes="아님").status_code == 422 and first(c, code)["mine"][0]["dose_g"] == 18
    put(c, code, "mine", bean=b, recipes="[]"); assert first(c, code)["mine"] == []

def test_removing_a_bean_removes_its_notes(c):
    code = new(c, "다크우드"); x = first(c, code); b = x["card"]["id"]; put(c, code, "roasted", bean=b, on="2026-12-01"); put(c, code, "taste", bean=b, at=1, word="good"); put(c, code, "mine", bean=b, recipes=json.dumps([my()]))
    c.delete(f"/api/shelf/{code}/{x['item']}"); last(c.post("/api/find", data={"shelf": code, "text": "다크우드"})); y = first(c, code); assert (y["roasted"], y["mine"], y["tastes"]) == (None, [], [])

def test_joining_shelves_keeps_the_later_notes(c):
    a, b = new(c, "다크우드"), new(c, "다크우드", "커피리브레 배드블러드"); d = first(c, a)["card"]["id"]
    put(c, a, "roasted", bean=d, on="2026-12-01"); put(c, b, "roasted", bean=d, on="2026-12-15"); put(c, a, "taste", bean=d, at=1, word="sour"); put(c, b, "taste", bean=d, at=1, word="sour"); put(c, b, "taste", bean=d, at=2, word="good")
    put(c, a, "mine", bean=d, recipes=json.dumps([my(at=9, dose_g=20)])); put(c, b, "mine", bean=d, recipes=json.dumps([my(at=5), my(base="에스프레소 머신|", at=1)]))
    pin = c.post("/api/link", data={"shelf": a}).json()["pin"]; r = c.post("/api/join", data={"key": pin, "shelf": b}); assert r.status_code == 200, r.text
    x = next(x for x in c.get(f"/api/shelf/{a}").json() if x["card"]["id"] == d); assert x["roasted"] == "2026-12-15" and [t["at"] for t in x["tastes"]] == [2, 1] and {r["base"]: r["dose_g"] for r in x["mine"]} == {"하리오 V60|": 20, "에스프레소 머신|": 18}

# 레시피마다 적는 메모
def test_each_recipe_keeps_its_own_memo(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]; assert first(c, code)["jots"] == {}
    assert put(c, code, "jot", bean=b, recipe="하리오 V60|", words=" 더 굵게\r\n물 92도 ").status_code == 200; put(c, code, "jot", bean=b, recipe="mine|하리오 V60|", words="내 것")
    assert first(c, code)["jots"] == {"하리오 V60|": "더 굵게\n물 92도", "mine|하리오 V60|": "내 것"}
    put(c, code, "jot", bean=b, recipe="하리오 V60|", words="고침"); assert first(c, code)["jots"]["하리오 V60|"] == "고침"
    put(c, code, "jot", bean=b, recipe="하리오 V60|", words="  "); assert first(c, code)["jots"] == {"mine|하리오 V60|": "내 것"}
def test_a_memo_has_limits(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]
    assert put(c, code, "jot", bean=b, recipe="가", words="글" * 2001).status_code == 422 and put(c, code, "jot", bean=b, recipe="", words="글").status_code == 422 and put(c, code, "jot", bean="kr-999999", recipe="가", words="글").status_code == 404
    assert [put(c, code, "jot", bean=b, recipe=str(i), words="글").status_code for i in range(41)] == [200] * 40 + [422] and put(c, code, "jot", bean=b, recipe="3", words="고침").status_code == 200
def test_memos_go_with_the_bean_and_are_joined_not_lost(c):
    a, z = new(c, "다크우드"), new(c, "다크우드", "커피리브레 배드블러드"); x = first(c, a); b = x["card"]["id"]; other = next(i["card"]["id"] for i in c.get(f"/api/shelf/{z}").json() if i["card"]["id"] != b)
    for s, r, w in ((a, "가", "폰"), (z, "가", "PC"), (a, "나", "같은 글"), (z, "나", "같은 글"), (z, "다", "PC만")): put(c, s, "jot", bean=b, recipe=r, words=w)
    put(c, z, "jot", bean=other, recipe="가", words="다른 원두")
    pin = c.post("/api/link", data={"shelf": a}).json()["pin"]; assert c.post("/api/join", data={"key": pin, "shelf": z}).status_code == 200
    got = {i["card"]["id"]: i["jots"] for i in c.get(f"/api/shelf/{a}").json()}; assert got == {b: {"가": "폰\nPC", "나": "같은 글", "다": "PC만"}, other: {"가": "다른 원두"}}
    c.delete(f"/api/shelf/{a}/{x['item']}"); last(c.post("/api/find", data={"shelf": a, "text": "다크우드"})); assert next(i["jots"] for i in c.get(f"/api/shelf/{a}").json() if i["card"]["id"] == b) == {}

# 못 찾은 원두
def test_missing_beans_are_counted_without_who(c):
    code = c.post("/api/shelf").json()["code"]
    for _ in range(2): assert last(c.post("/api/find", data={"shelf": code, "text": "스타벅스 콜드브루 시험용"}))["type"] == "none"
    w = next(w for w in store().wants() if w["name"] == "스타벅스 콜드브루 시험용"); assert w["n"] == 2 and set(w) == {"name", "n", "at"}
    assert [agent.wanted(s) for s in ("010-1234-5678 홍길동", "https://a.b", "a@b.co", "가", "긴" * 60)] == [None] * 5

# 사진 판정
def bag(**k): return tools.search_bag(vision.BagReading(**({"several_bags": False, "raw": " ".join(filter(None, k.values()))} | k)))
def names(r): return [f"{x['roaster_ko']} {x['name_ko']}" for x in r["candidates"]]
def test_bag_plus_is_part_of_the_name():
    assert bag(roaster="FELT", product="Classic Espresso")["verdict"] == "confirm"
    r = bag(roaster="FELT", product="Classic Espresso +"); assert r["verdict"] == "choose" and any("플러스" in n for n in names(r))
def test_bag_of_another_roaster_is_not_confirmed():
    r = bag(roaster="FRANZ", product="Costa Rica Finca Macho", product_ko="코스타리카 핀카 마초", process="Double Washed"); assert r["verdict"] == "choose" and "폰트커피 코스타리카 핀카 마초 워시드" in names(r)
def test_bag_with_only_a_roaster_shows_its_beans():
    r = bag(roaster="REINDEER COFFEE COMPANY", roaster_ko="레인디어 커피 컴퍼니"); assert r["verdict"] == "choose" and all(x["sure"] and x["more"] == (n >= 8) and x["roaster_ko"] == "레인디어" for n, x in enumerate(r["candidates"])) and len(agent.top(r["candidates"])) == sum(p["roaster_ko"] == "레인디어" for p in index().items)
def test_bag_named_after_its_roaster(): assert "리밀커피 리밀 블렌드" in names(bag(product="LIMIL BLEND", product_ko="리밀 블렌드"))
def test_bag_without_a_name_is_never_confirmed():
    """봉투에 원두 이름을 여럿 인쇄하고 표시하는 로스터가 있다. 이름 칸을 못 읽었으면 고르게 한다."""
    r = bag(roaster="Gangyeul Coffee Roasters", raw="Gangyeul Coffee Roasters It's simple and neat Medium Night Snug house Forest"); assert r["verdict"] == "choose" and {x["roaster_ko"] for x in r["candidates"]} == {"간결 커피 로스터스"}
@pytest.mark.parametrize("k,want", [({"product": "Blue Dusk", "product_ko": "어느 푸른 저녁"}, "애크로매틱 커피 컴퍼니 어느푸른저녁"), ({"product": "Daily Beauty Blend", "product_ko": "데일리 뷰티 블렌드"}, "수수커피 데일리뷰티 블렌드"), ({"roaster": "CONNECTS COFFEE", "roaster_ko": "커넥츠 커피", "product": "New Common blend", "product_ko": "뉴 커먼 블렌드"}, "커넥츠커피 뉴커먼 블렌드"), ({"roaster": "FLÅM", "roaster_ko": "플롬"}, "카페플롬 딥 디플리 싱글 에스프레소")])
def test_bag_spacing_and_roaster_nickname(k, want): r = bag(**k); assert want in [f"{x['roaster_ko']} {x['name_ko']}" for x in agent.top(r["candidates"])]
def test_empty_bag_is_none(): assert bag(raw="SINGLE ORIGIN Roasted On")["verdict"] == "none"

def test_bag_words_point_to_the_roaster():
    """이름을 못 읽어도 봉투에 늘 인쇄된 글자로 로스터를 짐작해 고르게 한다. 저절로 확정하지는 않는다."""
    r = bag(raw="SINGLE ORIGIN Roasted On www.spost.co.kr"); assert r["verdict"] == "choose" and r["candidates"][0]["roaster_ko"] == "싸인포스트커피" and len(r["candidates"]) >= 40
    assert bag(raw="SINGLE ORIGIN")["verdict"] != "confirm" and index().signs("zzzz qqqq")[0] is None
def test_bag_words_are_words_of_known_beans():
    b = json.loads((Path(__file__).parent.parent / "data" / "bags.json").read_text(encoding="utf-8")); assert len(b) > 300 and all(x["id"] in index().by_id and x["words"] == sorted(set(x["words"])) for x in b)
def test_degree_sign_is_read_as_the_korean_name(): assert "55도 커피로스터스 66도 블렌드" in names(bag(roaster="55 degrees coffee roasters", roaster_ko="55도 커피로스터스", product="66° BLEND"))
def test_two_sides_of_one_bag_are_joined():
    a, b = vision.BagReading(several_bags=False, product="Forest Blend", raw="Forest Blend"), vision.BagReading(several_bags=False, roaster="Gangyeul", roaster_ko="간결 커피 로스터스", product="다른 것", raw="간결"); x = vision.joined(a, b)
    assert (x.roaster_ko, x.product, x.raw) == ("간결 커피 로스터스", "Forest Blend", "Forest Blend\n간결") and vision.joined(a, None) == a

def test_sibling_on_the_bag_blocks_a_wrong_confirm():
    """이름 칸에는 '와이칸'만 읽혔는데 봉투에 '다크'가 있고 '와이칸 다크'가 따로 있으면 정하지 않는다."""
    r = bag(roaster="NAMUSAIRO COFFEE", roaster_ko="나무사이로", product="GUATEMALA WAYKAN", product_ko="과테말라 와이칸", raw="NAMUSAIRO COFFEE 와이칸 다크 Huehuetenango Waykan Dark"); assert r["verdict"] == "choose" and "나무사이로 와이칸 다크" in names(r)[:8]
def test_beans_of_the_same_origin_are_offered_when_nothing_matches():
    r = bag(raw="Decaffeinated Coffee Colombia Washed"); far = r["candidates"]; assert far and all(x["more"] for x in far[8:]) and "스탠딩커피 콜롬비아 디카페인" in names(r)
def test_foreign_words_are_found_by_their_english_name(): assert "싸인포스트커피 싸우스폴 블렌드" in names(bag(raw="SOUTHPOLE Discover another side! Roasted On"))[:8]

READ = {"roaster": None, "roaster_ko": None, "product": None, "product_ko": None, "process": None, "recipe_on_bag": None, "roast_label": None, "roast_date": None, "several_bags": False, "raw": "HARVEST MOON zebra 010-1234-5678 kim@secret.kr guatemala huehuetenango comforting"}
def test_a_chosen_photo_is_remembered(c):
    """사진을 찍고 직접 고르면 그 봉투의 낱말을 기억해 다음에는 앞에 보여 준다. 저절로 확정하지는 않고, 목록에 없는 글자는 남기지 않는다."""
    ix = index(); had = {b["id"] for b in ix.bags}; p = next(p for p in ix.items if p["country"] == "KR" and p["id"] not in had and p["origin"] == "과테말라" and p["kind"] == "싱글오리진"); rank = lambda: [x["id"] for x in bag(**{k: v for k, v in READ.items() if isinstance(v, str)})["candidates"]]
    before = rank(); code = new(c); r = last(c.post("/api/find", data={"shelf": code, "chosen": p["id"], "before": json.dumps(READ)})); assert r["type"] == "saved"
    try:
        w, = [b["words"] for b in store().seen() if b["id"] == p["id"]]; assert "guatemala" in w and not {"zebra", "secret", "kim"} & set(w) and not any("1234" in x for x in w)
        now = rank(); assert p["id"] in now[:8] and (p["id"] not in before or now.index(p["id"]) <= before.index(p["id"])) and bag(raw=READ["raw"])["verdict"] == "choose"
        n = len(store().seen()); c.post("/api/find", data={"shelf": code, "chosen": p["id"], "before": json.dumps(READ)}); assert len(store().seen()) == n
        other = READ | {"roaster": "FELT", "roaster_ko": "펠트커피"}; c.post("/api/find", data={"shelf": code, "chosen": p["id"], "before": json.dumps(other)}); assert len(store().seen()) == n   # 다른 로스터의 봉투
    finally: store().db.execute("delete from seen"); ix.learn([])
def test_a_broken_reading_does_not_stop_the_search(c): code = new(c); assert last(c.post("/api/find", data={"shelf": code, "text": "다크우드", "before": "{망가짐"}))["type"] == "saved"

# 목록 갱신
def test_refresh_changes_only_what_was_seen():
    import refresh
    k = lambda n, u, *also, ended=False: {"roaster_ko": "가", "name_ko": n, "url": u, "also": list(also), "ended": ended, "recipes": []}
    xs = [k("하나", "u1"), k("둘", "u2", "u3"), k("셋", "u4", "u5"), k("넷", "u6"), k("다섯", "u7", ended=True)]
    r = refresh.apply(xs, {"u1": (True, None, None), "u2": (True, None, None), "u4": (True, None, None), "u5": (False, None, None), "u7": (False, None, None)}, "2026-12-28")
    assert [x["ended"] for x in xs] == [True, False, False, False, False] and [x.get("checked") for x in xs] == ["2026-12-28", None, "2026-12-28", None, "2026-12-28"] and r["확인"] == 3
def test_refresh_stops_when_told():
    import httpx, refresh
    hit = []
    def answer(q): hit.append(q.url.path); return httpx.Response(404) if q.url.path == "/robots.txt" else httpx.Response(429)
    with_ = httpx.Client(transport=httpx.MockTransport(answer)); assert refresh.site("a.kr", [f"https://a.kr/{i}" for i in range(5)], with_, gap=0) == {} and hit.count("/0") == 1 and "/1" not in hit

# 용량 지키기
def full_of(s):
    """쌓이는 자료를 한도 너머까지 넣는다."""
    now = time.time(); old = now - 100 * 86400; a, b, empty, fresh = (s.new_shelf() for _ in range(4)); q = s.db.execute
    for v in (1, 2, 3): q("insert into item(shelf,bean,version,card,saved,brewed,brews) values(?,?,?,?,?,?,?)", (a, "kr-1", v, '{"id": "kr-1", "recipes": []}', old, old + v if v < 3 else None, v))
    for c in (a, b, empty): q("update shelf set made=? where code=?", (old, c))
    s.keep_gear(b, "{}"); s.own(a, "kr-1", [{"base": "x", "at": 1}]); s.roast(a, "kr-1", "2026-12-01")
    for i in range(40): s.taste(a, "kr-1", i, "good", "v60")
    for i in range(6): s.log(shelf=a, brain="rules", kind="이름", result="none", ms=1, tools=1, steps=[])
    q("update run set at=? where id<=(select min(id)+2 from run)", (old,))
    for n in ("한번", "두번", "두번"): s.want(n)
    q("update wanted set at=? where name='한번'", (now - 200 * 86400,)); s.sold("https://a.kr/1", True, None); s.sold("https://a.kr/gone", True, None)
    for i in range(5): s.saw("kr-1", [f"낱말{i}"])
    s.saw("kr-없음", ["x"]); s.miss("누구"); q("update miss set at=?", (old,)); return a, b, empty, fresh

def test_tidy_keeps_only_so_much(tmp_path):
    s = Store(str(tmp_path / "s.db")); a, b, empty, fresh = full_of(s); assert len(s.seen()) == 4
    r = s.tidy([{"id": "kr-1", "url": "https://a.kr/1", "also": []}]); n = lambda t: s.db.execute(f"select count(*) n from {t}").fetchone()["n"]
    assert {k: v for k, v in r.items() if k != "mb"} == {"sale": 1, "seen": 1, "run": 3, "wanted": 1, "taste": 10, "miss": 1, "item": 2, "shelf": 1} and r["mb"] > 0
    i, = s.list(a); assert i["brews"] == 6 and i["brewed"] and i["version"] == 3 and i["roasted"] == "2026-12-01" and i["mine"] and i["tastes"][0]["at"] == 39   # 사용자가 남긴 것은 그대로
    assert s.has(a) and s.has(b) and s.has(fresh) and not s.has(empty) and n("run") == 3 and [x["words"] for x in s.seen()] == [["낱말2"], ["낱말3"], ["낱말4"]]
    assert set(s.tidy([{"id": "kr-1", "url": "https://a.kr/1"}])) == {"mb"}   # 두 번째에는 지울 것이 없다

def test_saving_again_does_not_grow(tmp_path):
    s = Store(str(tmp_path / "s.db")); a = s.new_shelf(); one = s.save(a, {"id": "x", "recipes": [1]}); s.brewed(a, one["item"])
    for i in range(20): s.save(a, {"id": "x", "recipes": [i]})
    assert s.db.execute("select count(*) n from item").fetchone()["n"] == 1 and s.list(a)[0]["brews"] == 1 and s.list(a)[0]["item"] == one["item"]

def test_checking_sales_every_night_does_not_grow(tmp_path):
    s = Store(str(tmp_path / "s.db")); [s.sold(f"u{i}", bool(n % 2), None) for i in range(100) for n in range(2)]; first = s.size(); [s.sold(f"u{i}", bool(n % 2), {"a": True}) for n in range(6) for i in range(100)]
    assert s.db.execute("select count(*) n from sale").fetchone()["n"] == 100 and s.size() < first + 200_000

def test_nearly_full_db_stops_extras_but_still_saves(tmp_path, monkeypatch):
    monkeypatch.setattr("server.store.FULL", 0); s = Store(str(tmp_path / "s.db")); a = s.new_shelf(); s.want("이름"); s.saw("x", ["y"]); s.log(shelf=a, brain="rules", kind="이름", result="none", ms=1, tools=1, steps=[])
    assert not s.wants() and not s.seen() and not s.runs(a) and s.save(a, {"id": "x", "recipes": []})["item"]
    s.log(shelf=a, brain="gemini", kind="사진", result="saved", ms=1, tools=1, tokens_in=5, steps=[]); assert s.asked() == 1   # AI 사용량은 계속 센다

def test_shelves_cannot_be_made_without_end(c, monkeypatch):
    monkeypatch.setattr(store(), "missed", lambda who, life: 300 if who.startswith("new:") else 0); assert c.post("/api/shelf").status_code == 429

# 남은 원두
@pytest.mark.parametrize("text,g", [("200g", 200), ("NET WT 12oz(340g)", 340), ("12 OZ", 340), ("1kg", 1000), ("1,000 g", 1000), ("0.5kg / 500g", 500), ("내용량 250그램", 250), ("200g / 500g", None), ("20g", None), ("9000g", None), ("", None), (None, None), ("200", None)])
def test_bag_weight_is_never_guessed(text, g): assert vision.weighs(text) == g

def test_weight_from_plain_text_needs_a_label():
    assert vision.weight_in("다크우드\n내용량 200g\n원두 20g 물 300g") == 200 and vision.weight_in("NET WT. 12OZ") == 340 and vision.weight_in("원두 20g 물 300g") is None

def test_beans_left_go_down_with_each_brew(c):
    code = new(c, "다크우드"); x = first(c, code); b, at = x["card"]["id"], f"/api/shelf/{code}/{x['item']}/brewed"; assert x["left"] is None
    c.post(at, params={"dose": 15}); assert first(c, code)["left"] is None   # 적어 두지 않았으면 만들지 않는다
    assert put(c, code, "left", bean=b, g="40").status_code == 200; c.post(at, params={"dose": 15}); assert first(c, code)["left"] == 25
    c.post(at); c.post(at, params={"dose": 9999}); y = first(c, code); assert y["left"] == 25 and y["brews"] == 4   # 옛 화면은 쓴 양을 보내지 않는다
    c.post(at, params={"dose": 15}); c.post(at, params={"dose": 15}); assert first(c, code)["left"] == 0
    for bad in ("-1", "99999", "nan", "많이"): assert put(c, code, "left", bean=b, g=bad).status_code == 422
    put(c, code, "left", bean=b, g=""); assert first(c, code)["left"] is None and put(c, code, "left", bean="kr-999999", g="200").status_code == 404
    put(c, code, "left", bean=b, g="200"); c.delete(f"/api/shelf/{code}/{x['item']}"); last(c.post("/api/find", data={"shelf": code, "text": "다크우드"})); assert first(c, code)["left"] is None

def test_same_bag_photographed_again_does_not_refill(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]; s = store(); left = lambda: first(c, code)["left"]
    s.filled(code, b, 200, "2026-12-01"); s.roast(code, b, "2026-12-01"); assert left() == 200
    s.left(code, b, 80); s.filled(code, b, 200, "2026-12-01"); s.filled(code, b, 200, None); assert left() == 80
    s.filled(code, b, 250, "2026-12-20"); assert left() == 250   # 더 나중에 볶은 새 봉투
    s.roast(code, b, "2026-12-20"); s.left(code, b, 5); s.filled(code, b, 200, "2026-12-20"); assert left() == 5
    s.filled(code, b, 200, None); assert left() == 200   # 다 마신 뒤에 찍은 봉투

def test_weight_read_from_a_photo_survives_choosing(c):
    code = c.post("/api/shelf").json()["code"]; r = last(c.post("/api/find", data={"shelf": code, "text": "파나마 게이샤"})); go = lambda **k: last(c.post("/api/find", data={"shelf": code, "chosen": r["candidates"][0]["id"], "before": json.dumps({"several_bags": False, "raw": "x", "weight": "200g"} | k)}))
    go(several_bags=True); assert first(c, code)["left"] is None   # 여러 봉투 가운데 어느 것의 무게인지 모른다
    go(); assert first(c, code)["left"] == 200

def test_joining_keeps_the_later_amount(c):
    a, b = new(c, "다크우드"), new(c, "다크우드"); d = first(c, a)["card"]["id"]; put(c, a, "left", bean=d, g="100"); put(c, b, "left", bean=d, g="180")
    pin = c.post("/api/link", data={"shelf": a}).json()["pin"]; assert c.post("/api/join", data={"key": pin, "shelf": b}).status_code == 200; assert first(c, a)["left"] == 180

# 내린 기록: 걸린 시간, 물 빠짐, 분쇄도, 사진에서 본 것
def log(c, code, b, at, **d): return put(c, code, "log", bean=b, at=at, data=json.dumps(d))
def test_a_brew_is_logged_once_and_corrected(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]; assert first(c, code).get("logs", []) == []
    assert log(c, code, b, 1000, tool="디셈버 드리퍼", s=181, flow="slow").status_code == 200; log(c, code, b, 1000, tool="디셈버 드리퍼", s=181, flow="ok", look={"surface": "mud"})
    got = first(c, code)["logs"]; assert len(got) == 1 and got[0] | {"at": 0} == {"at": 0, "tool": "디셈버 드리퍼", "s": 181, "flow": "ok", "look": {"surface": "mud"}}
    for i in range(8): log(c, code, b, 2000 + i, tool="디셈버 드리퍼", s=100 + i)
    assert [x["s"] for x in first(c, code)["logs"]] == [107, 106, 105, 104, 103]   # 화면에는 최근 다섯 번
def test_a_broken_log_is_refused(c):
    code = new(c, "다크우드"); b = first(c, code)["card"]["id"]
    for bad in ({"tool": "x", "s": 0}, {"tool": "x", "s": 99999}, {"tool": "x", "flow": "많이"}, {"tool": "x", "look": {"surface": "지어낸 말"}}, {"s": 5}): assert log(c, code, b, 5, **bad).status_code == 422
    assert put(c, code, "log", bean=b, at=5, data="망가짐").status_code == 422 and log(c, code, "kr-999999", 5, tool="x").status_code == 404 and not first(c, code).get("logs")
def test_logs_go_with_the_bean_and_move_with_the_shelf(c):
    a, z = new(c, "다크우드"), new(c, "다크우드"); x = first(c, a); b = x["card"]["id"]; log(c, a, b, 1000, tool="하리오 V60", s=100); log(c, z, b, 2000, tool="하리오 V60", s=200)
    pin = c.post("/api/link", data={"shelf": a}).json()["pin"]; assert c.post("/api/join", data={"key": pin, "shelf": z}).status_code == 200; assert [l["s"] for l in first(c, a)["logs"]] == [200, 100]
    c.delete(f"/api/shelf/{a}/{x['item']}"); last(c.post("/api/find", data={"shelf": a, "text": "다크우드"})); assert not first(c, a).get("logs")

# 가루 사진: 두 번 읽어 답이 같은 것만
def seen(kind="bed", **k): return look.Look(**{"seen": "", "kind": kind, "sharp": True, "dust": "unknown", "surface": "unknown", "shape": "unknown", "wall": "unknown", "water": "no"} | k)
def test_only_what_both_readings_agree_on_is_kept():
    t = look.tidy; assert t([seen(surface="mud", shape="crater", wall="much")] * 2) == {"kind": "bed", "sharp": True, "surface": "mud", "shape": "crater", "wall": "much"}
    assert t([seen(surface="mud", shape="crater"), seen(surface="mud", shape="flat")]) == {"kind": "bed", "sharp": True, "surface": "mud"}
    assert t([seen("ground", dust="many")] * 2)["dust"] == "many" and "dust" not in t([seen("ground", dust="many"), seen("ground", dust="few")])
    assert t([seen(), seen("other")]) == {"kind": "other", "sharp": True}
def test_a_blurry_or_wet_photo_says_nothing_about_the_grounds():
    t = look.tidy; assert t([seen(surface="mud", sharp=False), seen(surface="mud")]) == {"kind": "bed", "sharp": False}
    assert t([seen(surface="mud", shape="flat", water="yes")] * 2) == {"kind": "bed", "sharp": True, "water": "yes"}
    assert t([seen(surface="grain", shape="crater", water="yes"), seen(surface="grain", shape="crater")]) == {"kind": "bed", "sharp": True, "surface": "grain"}
    assert t([seen(surface="grain", shape="crater", wall="much")]) == {"kind": "bed", "sharp": True, "surface": "grain"}   # 한 번밖에 읽지 못했을 때
    assert t([seen("ground", dust="many", surface="mud", shape="flat")] * 2) == {"kind": "ground", "sharp": True, "dust": "many"}
def test_photo_of_grounds_api(c, monkeypatch):
    code = new(c); b = io.BytesIO(); Image.new("RGB", (300, 300), "#432").save(b, "JPEG"); send = lambda data=b.getvalue(), s=code: c.post("/api/look", data={"shelf": s}, files={"image": ("a.jpg", data, "image/jpeg")})
    async def read(ai, data): return {"kind": "ground", "sharp": True, "dust": "many"}, (1, 1)
    async def fail(ai, data): raise RuntimeError("끊김")
    monkeypatch.setattr("server.app.ai", lambda: type("AI", (), {"brain": "gemini"})()); monkeypatch.setattr(look, "look", read); r = send(); assert r.status_code == 200 and r.json()["dust"] == "many"
    assert send(b"not a photo").status_code == 400 and send(s="없는원두함").status_code in (404, 422)
    monkeypatch.setattr(look, "look", fail); assert send().status_code == 503
    monkeypatch.setattr("server.app.ai", lambda: None); assert send().status_code == 503
