"""넓은 말로 찾기, 틀린 정보 알리기, 화면 파일과 기본 보안 설정."""
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from server import agent, tools

ROOT = Path(__file__).resolve().parent.parent


def look(q): r = tools.search_bean(q); return r["verdict"], agent.top(r["candidates"])


@pytest.fixture
def c(tmp_path, monkeypatch):
    from server import app as a, store as s
    st = s.Store(str(tmp_path / "t.db")) if "path" in s.Store.__init__.__code__.co_varnames else s.Store(tmp_path / "t.db")
    monkeypatch.setattr(a, "store", lambda: st); monkeypatch.setattr(tools, "store", lambda: st)
    with TestClient(a.app) as x: x.st = st; x.shelf = x.post("/api/shelf").json()["code"]; yield x


@pytest.mark.parametrize("q", ["언스페셜티", "언스페셜티 원두", "Unspecialty"])
def test_store_name_shows_its_beans(q):
    v, h = look(q); want = {p["id"] for p in tools.index().items if "unspecialty.com" in json.dumps(p)}
    assert v == "choose" and {x["id"] for x in h} == want and len(want) > 100 and sum(not x["more"] for x in h) == 8


@pytest.mark.parametrize("q, word", [("게이샤", "게이샤"), ("디카페인", "디카페인"), ("예가체프", "예가체프"), ("케냐", "케냐"), ("에티오피아 내추럴", "에티오피아")])
def test_broad_word_can_show_more(q, word):
    v, h = look(q); first = [x for x in h if not x["more"]]
    assert v == "choose" and len(first) == 8 and len(h) > 20 and all(word in x["name_ko"] + (x["origin"] or "") + (x["process"] or "") for x in first) and len({x["id"] for x in h}) == len(h)


def test_on_sale_beans_come_first(): h = look("언스페셜티")[1][:8]; assert not any(x["ended"] for x in h) and len({x["roaster_ko"] for x in h}) >= 3

def test_part_of_roaster_name_shows_all():
    v, h = look("스티머스"); assert v == "choose" and len(h) >= 50 and {x["roaster_ko"] for x in h} == {"스티머스 커피팩토리"}

@pytest.mark.parametrize("q", ["배드 블러드", "Bad Blood", "올때 메로나"])
def test_bean_name_still_confirms(q): assert look(q)[0] == "confirm"

def test_typo_asks_one(): v, h = look("베드블러드"); assert v == "choose" and [x["name_ko"] for x in h if not x["more"]] == ["배드블러드"]

def test_nothing_is_dropped(): r = tools.search_bean("커피리브레")["candidates"]; assert {x["id"] for x in agent.top(r)} == {x["id"] for x in r}


def test_report_is_saved_without_who(c):
    p = tools.index().items[0]["id"]; r = c.post("/api/report", data={"shelf": c.shelf, "bean": p, "kind": "recipe", "recipe": "하리오 V60", "words": "물 온도가 다릅니다\r\n93도입니다 "})
    assert r.status_code == 200; got = c.st.reports(); assert len(got) == 1 and got[0]["words"] == "물 온도가 다릅니다\n93도입니다" and got[0]["bean"] == p and c.shelf not in json.dumps(got)

def test_report_refuses_bad(c):
    p = tools.index().items[0]["id"]; f = lambda **k: c.post("/api/report", data={"shelf": c.shelf, "bean": p, "kind": "etc"} | k).status_code
    assert f(kind="x") == 422 and f(bean="nope") == 404 and f(shelf="AAAA-AAAA-AAAA") == 404 and f(words="가" * 501) == 422 and not c.st.reports()

def test_report_has_a_limit(c):
    p = tools.index().items[0]["id"]; s = [c.post("/api/report", data={"shelf": c.shelf, "bean": p, "kind": "etc"}).status_code for _ in range(11)]; assert s == [200] * 10 + [429]


def test_safe_headers_on_api(c):
    h = c.get("/api/status").headers; assert "frame-ancestors 'self'" in h["content-security-policy"] and h["x-content-type-options"] == "nosniff"

@pytest.mark.skipif(not (ROOT / "web" / "dist" / "index.html").exists(), reason="web을 먼저 빌드해야 한다")
def test_screen_files(c):
    r = c.get("/"); assert r.status_code == 200 and 'property="og:image"' in r.text
    assert c.get("/og.png").headers["content-type"] == "image/png" and c.get("/robots.txt").text.startswith("User-agent") and c.get("/api/none").status_code == 404 and c.get("/none.js").status_code == 404


@pytest.mark.parametrize("q", ["예가체프 G1", "시다모 G1", "에티오피아 G1 내추럴", "에티오피아 구지 g1"])
def test_grade_comes_first(q):
    v, h = look(q); hit = [bool(tools.GRADE.search(x["name_ko"]) and "1" in tools.GRADE.search(x["name_ko"])[1]) for x in h]
    assert v == "choose" and all(hit[:8]) and hit == sorted(hit, reverse=True) and not all(hit)   # 등급이 적히지 않은 원두도 뒤에 남는다

@pytest.mark.parametrize("q, tool", [("하리오 V60", "V60"), ("v60", "V60"), ("케맥스", "케멕스"), ("모카포트 원두", "모카포트"), ("아이스로 마시기 좋은 원두", "아이스"), ("칼리타", "칼리타")])
def test_tool_shows_beans_with_that_recipe(q, tool):
    v, h = look(q); by = tools.index().by_id; own = [x for x in h if any(tool in r["tool"] for r in by[x["id"]]["recipes"])] if all(x["id"] in by for x in h) else []
    assert v == "choose" and len(own) == len(h) >= 40

def test_kind(): v, h = look("디카페인 블렌드"); assert v == "choose" and len(h) >= 20 and all(tools.bean_of(x["id"])["kind"] == "블렌드" for x in h)

@pytest.mark.parametrize("q, v", [("강배전 블렌드", "confirm"), ("강배전", "choose"), ("중배전", "choose"), ("아이스 커피 블렌드", "confirm")])
def test_roast_level_is_not_a_bean(q, v): assert look(q)[0] == v

@pytest.mark.parametrize("q", ["선물용 원두", "원두 추천", "맛있는 커피", "커피", "라떼용 원두", "드립백"])
def test_vague_words_are_answered_without_ai(c, q):
    before = len(c.st.wants()); r = json.loads(c.post("/api/find", data={"shelf": c.shelf, "text": q}).text.strip().split("\n\n")[-1][6:])
    assert r["type"] == "none" and r["vague"] and r["brain"] == "rules" and r["ms"] < 1500 and len(c.st.wants()) == before

@pytest.mark.parametrize("q", ["다크우드", "없는로스터리 별똥별", "모모스 에스쇼콜라", "배드 블러드"])
def test_names_are_not_vague(q): assert not tools.vague(q)

def test_server_does_not_install_pc_tools():
    import tomllib; t = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8")); assert t["tool"]["uv"]["default-groups"] == ["dev"] and not any(x.startswith(("rapidocr", "onnxruntime")) for x in t["project"]["dependencies"])
