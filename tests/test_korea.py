"""국내 원두 시험: 추출법 숫자가 근거와 맞는지, 한국에서 살 수 있는 원두가 먼저 나오는지."""
import json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).parent.parent; sys.path[:0] = [str(ROOT / "ingest"), str(ROOT)]
import korea, korea_images, korea_name
from server.check import check
from server.search import Index

CAT = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8")); KR = [p for p in CAT if p["country"] == "KR"]

@pytest.fixture(scope="module")
def ix(): return Index()

def test_image_table_numbers_are_in_the_evidence():
    bad = [(h, m, ev) for h, m, rs in korea_images.IMAGES for r, ev in rs if not korea.evidence_ok(dict(r), ev)]; assert not bad

def test_wrong_number_is_rejected():
    h, m, rs = korea_images.IMAGES[0]; r, ev = rs[0]; key = "dose_g" if r["dose_g"] else "water_g"
    assert not korea.evidence_ok(dict(r) | {key: 77.7}, ev)

def test_korea_is_the_main_part():
    assert len(KR) > len(CAT) / 2 and len({p["roaster"] for p in KR}) >= 100 and all(p["url"].startswith("http") for p in KR)

def test_source_link_goes_where_the_recipe_is_written():
    """다른 곳에 실린 추출법을 로스터 홈페이지로 잇지 않는다."""
    for mark, host in (("[코케 홈카페", "koke.kr"), ("[언스페셜티", "unspecialty.com")):
        assert not [(p["id"], r["tool"]) for p in KR for r in p["recipes"] if r["evidence"].startswith(mark) and host not in (r.get("source") or {}).get("url", p["url"])]

def test_conflicting_numbers_are_never_guided():
    """검산에서 걸린 추출법은 모두 원문만 보여 주는 방식이어야 한다."""
    assert not [(p["id"], r["tool"]) for p in KR for r in p["recipes"] if r["mode"] != "source" and not check(r)["ok"]]

def test_domestic_first_when_query_matches_equally(ix):
    h = ix.search("에티오피아 예가체프", k=5); assert ix.by_id[h[0]["id"]]["country"] == "KR"

def test_on_sale_comes_before_sold_out(ix):
    s = [ix.by_id[i] for i in ix.suggest("예가체프")]; assert s and all(p["country"] == "KR" and not p["ended"] for p in s)
    h = ix.search("파나마 게이샤"); assert ix.decide(h) == "choose" and sum(not ix.by_id[x["id"]]["ended"] for x in h[:4]) >= 2

def test_one_letter_name_is_not_confused(ix):
    for q in ("챁챁커피 어~ 블렌드", "챁챁커피 어 블렌드", "챁챁커피 어블렌드"):
        h = ix.search(q); assert ix.decide(h) == "choose" and "어블렌드" in [ix.by_id[x["id"]]["name_ko"] for x in h[:2]]

def test_same_name_at_many_roasters_is_a_choice(ix): assert ix.decide(ix.search("콜롬비아 디카페인")) == "choose"
def test_roaster_picks_one_of_them(ix):
    h = ix.search("언더프레셔 콜롬비아 디카페인"); assert ix.by_id[h[0]["id"]]["roaster_ko"] == "언더프레셔"

@pytest.mark.parametrize("q", ["스타벅스 하우스 블렌드", "블루보틀 벨라 도노반", "이디야 페르소나 블렌드"])
def test_absent_brand_offers_nothing(ix, q): assert ix.decide(ix.search(q)) == "none"

@pytest.mark.parametrize("q", ["Patricia Calderón Espresso", "Centennial: A Route 66 Celebration Espresso"])
def test_brand_inside_other_words_is_not_a_brand(ix, q): assert ix.search(q)   # '…n Espresso'를 네스프레소로 읽지 않는다

def test_goods_are_not_beans(): assert korea_name.GOODS.search("드립백 선물세트") and not korea_name.GOODS.search("에티오피아 예가체프 워시드")


def test_ratio_on_a_captured_page_is_not_read_as_time():
    from server.vision import recipe_from_text as f
    r = f("하리오 V6O(02) / 원두량:30G / 물온도:약90C / 원두와물의비율:1:18 / 물투입량:540ML / 목표 추출 시간:3분")
    assert (r["dose_g"], r["water_g"], r["temp_c"], r["time_s"]) == (30, 540, [90, 90], [180, 180])
    assert f("Coffee 25g / Water 375g / Ratio 1:15 / Time 2:30")["time_s"] == [150, 150]


def test_common_guides_and_unspecialty_guides_match_their_evidence():
    import korea_sites as S
    for _, _, rs in korea_images.COMMON.values():
        for r, ev in rs: assert korea.evidence_ok(r, ev), ev[:80]
    for no in S.UNS["상품"]:
        for r, ev in S.unspecialty(no): assert korea.evidence_ok(r, ev), (no, ev[:80])


def test_one_product_with_many_beans_is_split_by_option():
    import korea_all as K
    raw = '<option>- [필수] 옵션을 선택해 주세요 -</option><option>메리 캔디 케인 (언스페셜티 블렌드)</option><option>#4 페루 라 폰데로사 게이샤 워시드 [품절]</option><option>보이져 드립백 (12g*6ea)</option><option>[기획상품] 카운트다운 세트 20g*7ea</option><option>150g</option>'
    out = K.picks(raw, "u", "[12월 커피 스몰월픽 (12/18~12/31)] 스티머스 커피", [({}, "ev", None)])
    assert [(x["title"], x["blend"], x["ended"]) for x in out] == [("메리 캔디 케인", True, False), ("페루 라 폰데로사 게이샤 워시드", False, True)]
    assert K.picks(raw, "u", "[12월 커피 월픽 (12/1~12/31)] 클라리멘토", []) == []   # 추출 안내가 없으면 원두를 만들지 않는다


@pytest.mark.parametrize("roaster", ["테라로사", "프릳츠", "듁스커피", "벙커컴퍼니", "리사르커피", "맥널티커피", "스티머스 커피팩토리", "커피화 로스터스"])
def test_newly_added_roasters_are_in_the_catalog(ix, roaster): assert any(p["roaster_ko"] == roaster and p["recipes"] for p in ix.by_id.values())


def test_roaster_wide_guide_is_marked_as_common(ix):
    for p in ix.by_id.values():
        if p["roaster_ko"] in ("듁스커피", "벙커컴퍼니"): assert all(r["scope"] == "roaster" for r in p["recipes"] if not (p["id"] in ("kr-1183", "kr-1237") and "듁스커피 한국 안내" in r["evidence"])) and "공통" in p["channel"]


def test_sold_out_option_is_not_shown_as_on_sale():
    import korea_all as K
    v = lambda n, sell, out: {"option_value_orginal": [n, "150g"], "is_selling": sell, "is_auto_soldout": out}
    data = json.dumps({"A": v("가 원두", "T", "F"), "B": v("나 원두", "T", "T"), "C": v("다 원두", "F", "F")}).replace("\\", "\\\\").replace('"', '\\"')
    assert K.buyable(f"var option_stock_data = '{data}';") == {"가 원두": True, "나 원두": False, "다 원두": False}


def test_tables_that_look_alike_keep_their_own_numbers(ix):
    """테라로사 한성 시그니처는 18g·93℃, 같은 모양의 표를 쓰는 예가체페 아리차는 19g·94℃다."""
    drip = {p["name_ko"]: next(r for r in p["recipes"] if r["tool"] == "드리퍼") for p in ix.by_id.values() if p["roaster_ko"] == "테라로사"}
    assert (drip["한성 시그니처 블렌드"]["dose_g"], drip["한성 시그니처 블렌드"]["temp_c"]) == (18, [93, 93])
    assert (drip["에티오피아 예가체페 아리차 토착종 워시드"]["dose_g"], drip["에티오피아 예가체페 아리차 토착종 워시드"]["temp_c"]) == (19, [94, 94])


def test_roaster_name_alone_does_not_confirm_a_photo(ix):
    q = "Dukes Ethiopia Sidama Bensa washed"; assert ix.decide(ix.search(q, photo=True), True) != "confirm"
    top = ix.search("DUKES COFFEE Honduras Oscar Alonso", photo=True)[0]; assert ix.by_id[top["id"]]["name_ko"] == "온두라스 오스카 알론소"


@pytest.mark.parametrize("q", ["fritz christmas blend", "프릳츠 크리스마스 블렌드"])
def test_added_brand_is_no_longer_absent(ix, q):
    h = ix.search(q); assert ix.decide(h) == "confirm" and ix.by_id[h[0]["id"]]["roaster_ko"] == "프릳츠"


def test_moka_pot_ratio_is_normal():
    r = dict(method="filter", dose_g=16, water_g=80, steps=[]); assert check(r | dict(tool="모카포트"))["ok"] and not check(r | dict(tool="드리퍼"))["ok"]


def test_no_recipe_is_attached_twice(ix):
    for p in ix.by_id.values():
        k = [json.dumps({a: b for a, b in r.items() if a != "evidence"}, sort_keys=True) for r in p["recipes"]]; assert len(k) == len(set(k)), p["name_ko"]


def test_right_bean_is_not_cut_from_the_candidates(ix):
    """글자가 조금 겹치는 원두가 수십 개여도 이름이 똑같은 원두가 비교에서 빠지지 않는다. 빠지면 다른 로스터의 원두가 확정된다."""
    h = ix.search("디카페인 콜롬비아 에스프레소"); assert ix.decide(h) == "choose" and "ca-099" in [x["id"] for x in h]


def test_word_across_two_words_does_not_count(ix):
    """'magenta blend'를 붙여 쓰면 'table'이 보이지만 같은 말이 아니다. 띄어쓰기만 다른 이름은 같은 말로 본다."""
    m = next(p["id"] for p in ix.items if p["name_ko"] == "마젠타 블렌드"); assert ix.overlap(["table"], m)["query"] == 0
    assert ix.decide(ix.search("센터커피 하시엔다필코카하 에티오페")) == "confirm"


NEW = json.loads((ROOT / "ingest" / "korea_new.json").read_text(encoding="utf-8"))


def test_numbers_of_the_newest_roasters_are_in_their_source():
    assert {p["roaster"] for p in NEW["new"]} == {"블랙업커피", "빌리프커피로스터스", "댑스커피"}
    for p in NEW["new"]:
        for r in p["recipes"]: assert korea.evidence_ok(r, r["_ev"]), (p["name"], r["tool"])


def test_ufo_guide_is_one_degree_below_the_v60_guide(ix):
    """'V60을 기준으로 1도 낮춰주세요'라고만 적혀 있어 계산해 넣은 온도다."""
    p = next(p for p in ix.items if p["roaster_ko"] == "블랙업커피" and "코토와" in p["name_ko"]); by = {r["tool"]: r for r in p["recipes"]}
    assert by["하리오 V60"]["temp_c"] == [90, 90] and by["UFO 드리퍼"]["temp_c"] == [89, 89] and [s["to_g"] for s in by["UFO 드리퍼"]["steps"]] == [45, 90, 135, 180, 225]


@pytest.mark.parametrize("q", ["블랙업커피 네로 블렌드", "빌리프커피 시다모", "댑스 시그니처 블렌드", "스티머스 딤투 에얼룸"])
def test_newest_beans_are_found_by_name(ix, q): assert ix.by_id[ix.search(q)[0]["id"]]["roaster_ko"].startswith(q.split()[0][:2])


def test_a_shop_name_written_as_one_word_can_be_shortened(ix):
    """'빌리프커피로스터스'를 '빌리프'라고만 해도 그 로스터이고, '커피로스터스'라는 말만으로는 어느 로스터도 아니다."""
    assert ix.by_id[ix.search("빌리프 브라질")[0]["id"]]["name_ko"].startswith("브라질") and not ix.roasters_in("보사노바 커피로스터스") & {"빌리프커피로스터스"}


ADDED = json.loads((ROOT / "ingest" / "korea_recipes.json").read_text(encoding="utf-8"))


def test_numbers_of_the_official_shop_recipes_are_in_their_source():
    assert len({p["roaster"] for p in ADDED["new"]}) == 7
    for p in ADDED["new"]:
        for r in p["recipes"]: assert korea.evidence_ok(r, r["_ev"]), (p["name"], r["tool"])


def test_recipes_whose_source_disagrees_with_itself_are_not_guided(ix):
    """나눠 붓는 양이나 비율이 원문 안에서 서로 다르면 까닭을 적고 자동 안내를 하지 않는다."""
    got = [(p, r) for p in ix.items if p["roaster_ko"] in ("메종 노트르테르", "시그니쳐로스터스") for r in p["recipes"] if r.get("conflict")]
    assert len(got) == 7 and all(r["mode"] == "source" for _, r in got)


@pytest.mark.parametrize("q,ro", [("메종 노트르테르 페루 치리로마", "메종 노트르테르"), ("시그니쳐로스터스 시너지 블렌드", "시그니쳐로스터스"), ("일디오 봄볕", "일디오커피로스터스"), ("올웨이즈어거스트 와테 워시드", "올웨이즈어거스트"), ("칼라스 밀키웨이 블렌드", "칼라스커피"), ("커피냅 겨울", "커피냅 로스터스"), ("커피창고 아리차 내추럴", "커피창고")])
def test_official_shop_beans_are_found_by_name(ix, q, ro): assert ix.by_id[ix.search(q)[0]["id"]]["roaster_ko"] == ro


def test_taste_keeps_what_was_read_when_the_pages_are_gone(tmp_path, monkeypatch):
    """받아 둔 페이지 없이 다시 돌려도 전에 옮긴 맛이 사라지지 않는다."""
    import taste
    before = json.loads((ROOT / "data" / "taste.json").read_text(encoding="utf-8")); kept = {}
    monkeypatch.setattr(taste, "save", lambda dest, C, out: (kept.update(out), (C, out))[1]); taste.main(); assert before.items() <= kept.items()
