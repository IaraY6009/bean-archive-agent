"""검토 에이전트가 찾은 오류가 다시 생기지 않는지 보는 시험."""
import collections, json, re, shutil, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).parent.parent; sys.path[:0] = [str(ROOT / "ingest"), str(ROOT)]
import korea_all, korea_name, parse
from server.check import check
from server.search import SAME

CAT = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8")); BY = {p["id"]: p for p in CAT}
RECIPES = [(p, r) for p in CAT for r in p["recipes"]]


def test_every_tool_of_a_koke_page_is_read():
    """코케 화면에는 첫 도구만 보인다. 둘째 도구는 페이지 데이터에만 있다."""
    data = json.dumps('x"recipes":[{"key":"핸드드립","value":"원두 20g"},{"key":"에스프레소","value":"원두 18g"}],"y":1', ensure_ascii=False)[1:-1]
    cut = len(data) // 2 - (data[len(data) // 2 - 1] == "\\")
    raw = "".join(f'<script>self.__next_f.push([1,"{x}"])</script>' for x in (data[:cut], data[cut:]))
    assert korea_all.flight(raw) == ["핸드드립\n원두 20g", "에스프레소\n원두 18g"]


@pytest.mark.parametrize("raw,out", [("var is_soldout_icon = 'T';", True), ('<a class="btn_add_soldout" disabled>구매 불가</a>', True), ('<meta availability="https://schema.org/InStock">', False)])
def test_sold_out_marks(raw, out): assert korea_all.ended(raw) is out


@pytest.mark.parametrize("a,b", [("V60", "하리오 V60"), ("핸드드립", "드리퍼"), ("Orea V4", "오레아 V4")])
def test_tool_names_are_written_one_way(a, b):
    parse.spell(r := dict(tool=a, grind="코만단테 C40 25-29, 700 ㎛")); assert r == dict(tool=b, grind="코만단테 C40 25~29클릭, 700μm")


def test_catalog_uses_one_spelling():
    assert not [(p["id"], r["tool"]) for p, r in RECIPES if r["tool"] in parse.TOOL]
    assert not [p["id"] for p in CAT if re.search("내츄럴|네추럴|블랜드|블랜딩", p["name_ko"])] and not [p["id"] for p in CAT if p["process"] == "무산소 발효"]
    ko, en = collections.defaultdict(set), collections.defaultdict(set)
    for p in CAT: e = p.get("roaster_en") or p["roaster"]; ko[p["roaster_ko"]].add(e); en[e.lower()].add(p["roaster_ko"])
    assert not {k: v for d in (ko, en) for k, v in d.items() if len(v) > 1}


def test_same_bean_is_listed_once():
    assert not [k for k, n in collections.Counter((p["roaster_ko"], parse.same(p["name_ko"])) for p in CAT).items() if n > 1]


def test_domestic_name_is_the_korean_name(): assert not [p["id"] for p in CAT if p["country"] == "KR" and p["name"] != p["name_ko"]]


def test_reviewed_values_are_in_the_catalog():
    """review.json과 review_recipes.json의 고침이 실제 목록에 들어 있다."""
    last = {(x["id"], x.get("field")): x for x in json.loads((ROOT / "ingest/review.json").read_text(encoding="utf-8"))}   # 같은 칸을 두 번 고쳤으면 마지막 값
    for x in last.values():
        assert x["id"] not in BY if x.get("drop") else x["id"] not in BY or BY[x["id"]][x["field"]] in (x["to"], f"{x['to']}, 디카페인"), x
    for x in json.loads((ROOT / "ingest/review_recipes.json").read_text(encoding="utf-8")):
        if a := x.get("add"):
            for i in x["ids"]: assert i not in BY or any((r["dose_g"], r["water_g"], r["yield_g"], r["temp_c"], r["time_s"]) == (a["dose_g"], a["water_g"], a["yield_g"], a["temp_c"], a["time_s"]) for r in BY[i]["recipes"]), (i, a["tool"])


def test_build_stops_when_the_source_changed(tmp_path, monkeypatch):
    p = lambda: [dict(id="a", process="워시드", recipes=[dict(tool="드리퍼", dose_g=20, water_g=300, note=None)])]; monkeypatch.setattr(parse, "HERE", tmp_path)
    (tmp_path / "review.json").write_text(json.dumps([dict(id="a", field="process", was="허니", to="내추럴")]), encoding="utf-8")
    with pytest.raises(SystemExit): parse.review(p())
    (tmp_path / "review_recipes.json").write_text(json.dumps([dict(ids=["a"], tool="드리퍼", set=dict(dose_g=19), was=dict(dose_g=18))]), encoding="utf-8")
    with pytest.raises(SystemExit): parse.review_recipes(p())


def test_added_recipe_needs_its_numbers_in_the_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(parse, "HERE", tmp_path); a = dict(method="filter", tool="드리퍼", dose_g=20, water_g=300, yield_g=None, temp_c=None, time_s=[150, 150], grind=None, steps=[])
    def run(ev):
        (tmp_path / "review_recipes.json").write_text(json.dumps([dict(ids=["a"], add=a | dict(_ev=ev))]), encoding="utf-8"); q = [dict(id="a", recipes=[])]; parse.review_recipes(q); return q[0]["recipes"]
    assert len(run("20g / 300g / 2분 30초")) == 1
    with pytest.raises(SystemExit): run("20g / 310g / 2분 30초")


def test_bypass_aeropress_is_normal_but_a_broken_one_is_not():
    r = dict(method="filter", tool="에어로프레스", steps=[]); assert check(r | dict(dose_g=17, water_g=100))["ok"] and not check(r | dict(dose_g=15, water_g=45))["ok"]


def test_moka_and_cezve_tabs_are_not_mixed():
    r = {x["tool"]: x for x in BY["si-354"]["recipes"]}; assert r["모카포트"]["time_s"] == [180, 180] and r["체즈베"]["time_s"] == [180, 240]


@pytest.mark.parametrize("a,b", [("버본", "버번"), ("아나에어로빅", "무산소"), ("후일라", "우일라")])
def test_common_other_spellings_are_searchable(a, b): assert SAME[a] == b


@pytest.fixture(scope="module")
def ix():
    from server.search import Index
    return Index()


def test_other_name_of_a_merged_bean_still_works(ix):
    """코케의 'Classic Blend'와 자사몰의 '클래식 에스프레소'는 같은 원두라 합쳤다. 두 이름 모두로 찾을 수 있어야 한다."""
    for q in ("펠트 클래식 블렌드", "펠트 클래식 에스프레소"): h = ix.search(q); assert h[0]["id"] == "kr-1153" and ix.decide(h) != "none"


@pytest.mark.parametrize("q,other", [("테라로사 하우스 블렌드", "하우스 드립 블렌드"), ("언더프레셔 데일리 스윗", "데일리 스윗 플러스")])
def test_a_different_version_is_not_confirmed(ix, q, other): h = ix.search(q); assert ix.decide(h) != "confirm" or ix.by_id[h[0]["id"]]["name_ko"] != other


def test_no_silent_blanks():
    """산지나 가공방식이 비어 있으면, 확인했는데 적혀 있지 않다는 표시가 반드시 있어야 한다."""
    assert not [(p["id"], k) for p in CAT for k in ("origin", "process") if not p[k] and k not in (p.get("unstated") or [])]
    assert not [p["id"] for p in CAT for k in (p.get("unstated") or []) if p[k]] and not [p["id"] for p in CAT for k in (p.get("partial") or []) if not p[k]]


def test_origin_and_process_words():
    """여러 나라와 가공방식은 ', '로 잇고, 같은 말을 두 번 쓰거나 다른 표기를 섞지 않는다."""
    process = {"워시드", "내추럴", "허니", "무산소", "카보닉 매서레이션", "웻 헐링", "펄프드 내추럴", "세미 워시드", "코퍼먼트", "디카페인", "이스트 발효", "몬순", "배럴 에이징", "체리 레포사도"}
    for p in CAT:
        for k in ("origin", "process"):
            v = (p[k] or "").split(", ") if p[k] else []; assert len(v) == len(set(v)) and all(re.fullmatch("[가-힣]+(?: [가-힣]+)*", x) for x in v), (p["id"], p[k])
        assert set((p["process"] or "워시드").split(", ")) <= process, (p["id"], p["process"])


def test_blend_counts_only_for_its_share(ix, monkeypatch):
    """네 나라를 섞은 블렌드보다 산지와 가공이 모두 같은 원두를 먼저 참고로 보여 준다."""
    r = dict(method="filter", scope="bean", mode="timed"); a, b = (dict(id=i, origin=o, process=c, country="KR", ended=False, recipes=[r]) for i, o, c in (("mix", "브라질, 콜롬비아, 과테말라, 에티오피아", "워시드, 내추럴"), ("one", "에티오피아", "워시드")))
    monkeypatch.setattr(ix, "by_id", {"mix": a, "one": b}); monkeypatch.setattr(ix, "overlap", lambda q, i: {"query": {"mix": 0.8, "one": 0.7}[i]})
    out = ix.similar("에티오피아 시다모 워시드"); assert [x["id"] for x in out] == ["one", "mix"] and out[1]["why"] == ["에티오피아", "워시드"]


def test_catalog_is_rebuilt_from_the_repository_alone(tmp_path, monkeypatch):
    """원본 페이지가 없는 컴퓨터에서도 저장소의 자료만으로 같은 목록이 나온다. catalog.json만 직접 고치면 여기서 걸린다."""
    (tmp_path / "ingest").mkdir(); (tmp_path / "data").mkdir()
    for f in (ROOT / "ingest").iterdir():
        if f.suffix in (".json", ".txt"): shutil.copy2(f, tmp_path / "ingest" / f.name)
    monkeypatch.setattr(parse, "HERE", tmp_path / "ingest"); parse.main()
    assert json.loads((tmp_path / "data/catalog.json").read_text(encoding="utf-8")) == CAT
