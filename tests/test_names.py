"""이름만 아는 국내 원두(data/names.json)와 섞어 찾는 규칙."""
import json, re
import pytest
from server import tools, vision
from server.tools import index, names, search_bag, search_bean

def got(q): r = search_bean(q); return r["verdict"], [(c["roaster_ko"], c["name_ko"]) for c in r["candidates"]]
def bag(**k): return search_bag(vision.BagReading(**{"several_bags": False, "raw": " ".join(filter(None, k.values()))} | k))

def test_names_are_clean():
    urls = {u for p in index().items for u in (p["url"], *p.get("also", []))}
    for p in names().items: assert p["id"].startswith("nm-") and not p["recipes"] and (not p["url"] or p["url"] not in urls and p["url"].startswith("http")) and not re.search(r"개입|분말|믹스(?!드)|분쇄|캡슐|드립백", p["name_ko"]), p

@pytest.mark.parametrize("q,who,name", [("프릳츠 올드독", "프릳츠", "올드독"), ("앤트러사이트 공기와 꿈", "앤트러사이트", "공기와 꿈"), ("1kg커피 케냐 AA TOP", "1킬로커피", "케냐 AA TOP"), ("1킬로커피 케냐 AA TOP", "1킬로커피", "케냐 AA TOP"), ("맥널티 시그니처 블렌드", "맥널티커피", "시그니처 블렌드"), ("피코크 케냐 AA FAQ", "피코크", "케냐 에이에이 에프에이큐")])
def test_beans_without_recipes_are_found(q, who, name): v, c = got(q); assert v == "confirm" and c[0] == (who, name)

@pytest.mark.parametrize("q", ["커피리브레 배드블러드", "나무사이로 다크우드", "배드블러드"])
def test_recipe_comes_first(q): r = search_bean(q); assert r["verdict"] == "confirm" and not r["candidates"][0].get("bare")

def test_plain_name_is_not_decided():
    """여러 곳에서 파는 이름은 어느 한 곳으로 정하지 않는다."""
    v, c = got("케냐 AA TOP"); assert v == "choose" and len({r for r, _ in c[:5]}) > 2
    v, c = got("콜롬비아 수프리모"); assert v == "choose" and c[0][1] == c[1][1] == "콜롬비아 수프리모"

@pytest.mark.parametrize("q", ["fritz", "프릳츠", "커피리브레", "앤트러사이트"])
def test_roaster_alone_lists_its_beans(q): v, c = got(q); assert v == "choose" and len({r for r, _ in c}) == 1 and len(c) > 3

@pytest.mark.parametrize("product", ["에티오피아 예가체프 G2", "케냐 AA TOP", "콜롬비아 수프리모"])
@pytest.mark.parametrize("roaster", [None, "모르는집"])
def test_origin_alone_does_not_point_to_one_roaster(product, roaster):
    """산지와 등급만 적힌 봉투에서 로스터를 짐작해 그 로스터의 원두로 앞자리를 채우지 않는다."""
    r = bag(product=product, roaster=roaster); front = [c for c in r["candidates"] if not c["more"]]; land = product.split()[0]
    assert r["verdict"] == "choose" and all(land in c["name_ko"] or c["origin"] == land for c in front[:5]), [(c["roaster_ko"], c["name_ko"]) for c in front]
    assert max([c["roaster_ko"] for c in front].count(x) for x in {c["roaster_ko"] for c in front}) <= 3

def test_bag_with_a_twin_in_the_recipe_list_is_chosen(): r = bag(roaster="WERK", roaster_ko="베르크", product="SANTA BABY", product_ko="산타 베이비"); assert r["verdict"] == "choose" and r["candidates"][0]["name_ko"] == "산타 베이비 블렌드"

@pytest.mark.parametrize("q,first", [("테라로사 에티오피아", "에티오피아"), ("앤트러사이트 에티오피아", "에티오피아")])
def test_only_asked_words_come_first(q, first): r = search_bean(q); assert r["verdict"] == "choose" and all(first in c["name_ko"] for c in r["candidates"] if not c["more"]), [c["name_ko"] for c in r["candidates"]]

@pytest.mark.parametrize("q", ["테라로사 별똥별", "앤트러사이트 별똥별"])
def test_roaster_only_match_is_not_an_answer(q): """로스터만 맞고 이름이 하나도 안 맞으면 고르라고 묻지 않는다. 그 로스터의 원두는 아래에 보여 준다."""; r = search_bean(q); assert r["verdict"] == "none" and len({c["roaster_ko"] for c in r["candidates"]}) == 1


def seen(roaster, name, raw=""): return tools.search_bag(vision.BagReading(several_bags=False, roaster_ko=roaster, product_ko=name, raw=raw or name or ""))


def test_bag_does_not_confirm_a_sibling():
    """추출법이 있는 같은 로스터의 다른 원두로 확정하지 않는다."""
    for ro, n in (("커피화 로스터스", "고요 블렌드"), ("커피루소", "시그니처 브루잉"), ("인더매스", "#45 스케일 블렌드"), ("커피루소", "콜롬비아 안티오키아 디카페인")):
        r = seen(ro, n); assert r["candidates"][0]["name_ko"] == n, (n, r["verdict"], r["candidates"][0]["name_ko"])


def test_bag_finds_a_bean_known_only_by_name():
    """비슷한 이름의 원두가 목록에 있어도 로스터와 이름이 맞으면 바로 찾는다."""
    for ro, n in (("센터 커피", "에티오피아 구지 비샬라 워시드"), ("도화아파트 커피로스터스", "온두라스 쿠쿠루초 파카마라")):
        r = seen(ro, n); assert r["verdict"] == "confirm" and r["candidates"][0]["name_ko"] == n and r["candidates"][0]["bare"]


def test_bag_offers_everything_from_the_roaster():
    """봉투에 로스터만 적혀 있어도 그 로스터의 원두가 모두 후보에 있다."""
    ids = {c["id"] for c in seen("UFO 커피로스터스", None, "Single ufo")["candidates"]}; assert {p["id"] for p in tools.names().items if p["roaster_ko"] == "UFO 커피로스터스"} <= ids


def test_bag_puts_the_best_explained_name_first():
    """로스터가 안 적힌 봉투. '케냐 AA'보다 읽은 이름을 더 많이 설명하는 원두가 앞에 온다."""
    assert "케냐 AA TOP 카린 둔두 워시드" in [c["name_ko"] for c in seen(None, "케냐 AA 탑 카린 던 두 워시드")["candidates"][:3]]


def test_exact_name_wins_over_a_longer_sibling():
    """물어본 이름과 똑같은 원두가 이름표에 있으면, 추출법이 있는 비슷한 원두로 정하지 않는다."""
    for ro, n in (("브니엘 커피로스터스", "케냐 AA"), ("간결 커피 로스터스", "디카페인 블렌드"), ("스티머스 커피팩토리", "콜롬비아 디카페인"), ("펠트", "클래식 에스프레소 플러스")):
        r = search_bean(f"{ro} {n}"); assert r["verdict"] == "confirm" and r["candidates"][0]["name_ko"] == n, (n, r["candidates"][0]["name_ko"])


def test_bag_keeps_a_nearly_perfect_reading_in_front():
    """'구와까떼'를 '구아카테'로 읽어도, 같은 로스터의 비슷한 원두에 밀려 더 보기로 내려가지 않는다."""
    r = seen("센터 커피", "에콰도르 엘 아구아카테 티피카 메호라도 허니"); assert "에콰도르 엘 아구와까떼 티피카 메호라도 허니" in [c["name_ko"] for c in r["candidates"] if not c["more"]]


def test_two_people_at_once():
    """봉투는 스레드에서 견준다. 여럿이 동시에 찾아도 목록 연결이 충돌하지 않는다."""
    from concurrent.futures import ThreadPoolExecutor
    one = lambda n: (tools.index().search(f"콜롬비아 {n}"), tools.names().search(f"케냐 {n}"))
    with ThreadPoolExecutor(8) as ex: assert len(list(ex.map(one, range(200)))) == 200


def test_learning_while_reading():
    """누가 봉투를 견주는 동안 다른 사람이 고른 봉투를 배워도 멈추지 않는다."""
    from concurrent.futures import ThreadPoolExecutor
    ix = tools.index()
    with ThreadPoolExecutor(4) as ex: got = [ex.submit(ix.signs, "초콜릿 블렌드 로스터스 원두 커피 홈카페") if n % 2 else ex.submit(ix.learn, []) for n in range(16)]
    assert all(g.exception() is None for g in got)


def test_a_bean_is_not_listed_again_under_its_english_name():
    """'아이스브레이커 블렌드'가 추출법 목록에 있으면 이름표에 'Icebreaker'를 따로 두지 않는다. 같은 봉투가 두 원두로 갈린다."""
    ix, skip = tools.index(), {"esp", "blend", "coffee", "the", "washed", "natural", "honey", "decaf", "geisha"}; twice = []
    for p in tools.names().items:
        w = [x for x in re.findall("[a-z]{3,}", p["name_ko"].lower()) if x not in skip]
        if not w or re.search("[가-힣]", p["name_ko"]): continue
        twice += [(p["roaster_ko"], p["name_ko"], o["name_ko"]) for o in ix.items if o["roaster_ko"] == p["roaster_ko"] and ix.overlap(w, o["id"])["query"] >= .99]
    assert not twice


@pytest.mark.parametrize("q", ["이디야 페르소나 블렌드", "투썸 블랙그라운드", "폴바셋 시그니처 블렌드", "메가커피 원두", "컴포즈커피 원두", "빽다방 원두", "엔제리너스 디카페인", "파스쿠찌 에스프레소", "블루보틀 밸런스"])
def test_franchises_are_not_offered(q):
    """핸드드립 방법을 알리지 않은 프랜차이즈는 목록에 없고, 물으면 다른 로스터의 비슷한 원두를 대신 권하지 않는다."""
    r = search_bean(q); assert r["verdict"] == "none" and not r["candidates"]


@pytest.mark.parametrize("q,name", [("스타벅스 베로나", "카페 베로나"), ("스벅 하우스블렌드", "하우스 블렌드"), ("starbucks pike place roast", "파이크 플레이스 로스트"), ("전광수커피 남산 262", "남산 262"), ("커피명가 청라언덕 꽃 필적에", "청라언덕, 꽃 필적에"), ("유동커피 남쪽 섬", "브루잉 블렌드 남쪽 섬")])
def test_franchise_with_a_hand_drip_guide_is_found(q, name):
    r = search_bean(q); got = [index().by_id[x["id"]]["name_ko"] for x in r["candidates"][:3]]; assert r["verdict"] != "none" and name in got


def test_listed_franchises_have_a_hand_drip_recipe():
    """남긴 프랜차이즈의 원두에는 모두 공식 핸드드립 추출법이 있다. 이름표에만 있는 원두는 없다."""
    kept = {"스타벅스", "커피명가", "전광수커피", "유동커피"}; beans = [p for p in index().items if p["roaster_ko"] in kept]
    assert {p["roaster_ko"] for p in beans} == kept and not [p for p in names().items if p["roaster_ko"] in kept]
    for p in beans: assert any(re.match("드리퍼|하리오|칼리타|고노|멜리타", r["tool"]) for r in p["recipes"]) and all(r["evidence"].startswith("[로스터 공통 안내]") for r in p["recipes"]), p["name_ko"]


def test_no_franchise_is_listed():
    import sys; sys.path.insert(0, "ingest"); import korea_names
    assert not {p["roaster_ko"] for p in names().items + index().items} & korea_names.CHAIN


def test_source_list_matches_data():
    """데이터를 고치고 출처 문서를 다시 만들지 않으면 알려 준다: uv run ingest/sources.py"""
    import sys; from pathlib import Path; root = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(root / "ingest")); import sources
    assert (root / "docs/sources.md").read_text(encoding="utf-8") == sources.build()
