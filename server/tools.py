"""에이전트가 쓰는 도구 다섯 개. 찾기, 추출법, 검산, 비슷한 원두, 저장."""
import re, time
from functools import lru_cache
from .check import check, BATCH_TOOLS
from . import sale, taste
from .search import COMMON, DATA, LANDS, SHOW, WAYS, Index, like, printed, sound, squeeze, tokens
from .store import Store


@lru_cache(1)
def index(): return Index()
@lru_cache(1)
def store(): return Store()
@lru_cache(1)
def names():
    """추출법을 공개하지 않은 국내 원두의 이름표(ingest/korea_names.py). 추출법이 있는 목록과 섞지 않고 이름을 찾을 때만 함께 본다."""
    return Index(DATA / "names.json", [])
def bean_of(i): return index().by_id.get(i) or names().by_id.get(i)


_sale = [0.0]
def fresh_sale(now=None):
    """품절 여부를 가장 최근에 확인한 값으로 맞춘다. 10분에 한 번만 DB를 본다. DB가 안 되면 있던 값에서 오래된 것만 버린다."""
    if (now := now or time.time()) - _sale[0] < 600: return
    _sale[0] = now
    try: rows = store().sales()
    except Exception as e: print("품절 확인을 읽지 못함:", type(e).__name__, flush=True); rows = {}
    sale.refresh(index().items, rows, now)
    try: index().learn(store().seen())
    except Exception as e: print("봉투 글을 읽지 못함:", type(e).__name__, flush=True)


def learn(product_id, b):
    """사진을 찍은 뒤 정해진 원두와 그 봉투에서 읽은 낱말을 기억한다. 다음에 같은 봉투를 찍으면 후보로 먼저 나온다.
    사진과 문장은 남기지 않는다. 목록이나 다른 봉투에도 있는 낱말과 이름 칸의 낱말만 40개까지 둔다."""
    ix = index(); p = ix.by_id.get(product_id); who = ix.maker(" ".join(filter(None, (b.roaster, b.roaster_ko)))[:120])
    if not p or who and p["roaster"] not in who: return   # 다른 로스터의 봉투를 찍고 고른 것이면 잘못 고른 것일 수 있다
    title = printed(" ".join(filter(None, (b.roaster, b.roaster_ko, b.product, b.product_ko)))[:300]); w = title | printed(b.raw[:1500]) & ix.vocab; w = sorted(w, key=lambda x: (x not in title, x))[:40]
    if len(w) < 3 or any(x["id"] == product_id and set(w) <= set(x["words"]) for x in ix.bags): return
    try: store().saw(product_id, sorted(w)); ix.learn(store().seen())
    except Exception as e: print("봉투 글을 적지 못함:", type(e).__name__, flush=True)


def now_on_sale(card):
    """저장해 둔 카드의 품절 여부를 지금 아는 값으로 바꾼다. 목록에 없는 원두면 말하지 않는다."""
    p = index().by_id.get(card["id"]) or {}; return card | {"bean": card["bean"] | {"ended": bool(p.get("ended")), "seen": p.get("seen")} | {k: p[k] for k in EN if p.get(k)}}


EN = ("name_en", "roaster_en")   # 국내 원두의 영어 이름. 영어로 볼 때 쓴다
def brief(p): return {k: p[k] for k in EN if p.get(k)} | {"id": p["id"], "roaster": p["roaster"], "roaster_ko": p["roaster_ko"], "name": p["name"], "name_ko": p["name_ko"], "origin": p["origin"], "process": p["process"], "country": p["country"], "ended": p["ended"], "methods": sorted({r["method"] for r in p["recipes"]})} | ({} if p["recipes"] else {"bare": True, "ended": False})   # bare: 이름만 안다. 판매 여부는 다시 확인하지 않으므로 말하지 않는다


def card(p, refs=None):
    rs = []
    for r in p["recipes"]:
        c = check(r); rs.append(r | {"mode": c["mode"], "problems": c["problems"]})
    # 안내할 수 있는 것 → 원두 전용 → 원두에 맞는 방식 → 한두 잔용 순으로 보여 준다
    rs.sort(key=lambda r: (r["mode"] == "source", r["scope"] != "bean", r["method"] == "espresso" and "espresso" not in p["name"].lower(), r["tool"] in BATCH_TOOLS))
    return {"id": p["id"], "tier": p.get("tier", "official"), "bean": {k: p.get(k) for k in ("roaster", "roaster_ko", "country", "name", "name_ko", "kind", "origin", "process", "unstated", "partial", "notes", "ended", "seen")} | {k: p[k] for k in EN if p.get(k)},
            "source": {"url": p.get("url"), "label": p.get("channel"), "checked": p.get("checked")}, "recipes": rs, "refs": refs or []}


def says(w: str, i: str) -> bool:
    """물어본 낱말 하나가 그 원두의 이름에 있는가. 로스터 이름은 보지 않는다. 띄어쓰기와 적는 방식의 차이는 넘어간다."""
    x = index() if i in index().by_id else names(); p = x.by_id[i]; own = [squeeze(n) for n in (p["name_ko"], p["name"], p.get("name_en"), *(p.get("aka") or [])) if n]
    return any(squeeze(w) in n or sound(w, re.sub("블렌드$", "", n)) >= 0.75 for n in own) or any(like(w, t) >= 0.75 or sound(w, t) >= 0.75 for n in x.tok[i][0] for t in n)


CHANNELS = {"언스페셜티": "unspecialty.com", "unspecialty": "unspecialty.com", "코케홈카페": "koke.kr"}   # 여러 로스터의 원두를 파는 곳. 이름만 치면 그곳에서 추출법을 옮긴 원두를 모두 준다
ALL = 200   # 로스터, 판매처, 산지, 품종만 말했을 때 '더 보기'까지 합친 수


def spread(rows: list[dict], first=(), near=lambda p: 0) -> list[dict]:
    """넓은 말로 찾은 원두를 늘어놓는다. 국내에서 살 수 있고 추출법이 있는 것을 먼저, 앞자리는 한 로스터에 하나씩 준다. near는 작을수록 물어본 말에 가깝다."""
    rows = sorted(rows, key=lambda p: (p["id"] not in first, not p["recipes"], p["country"] != "KR", p["ended"], near(p), p["name_ko"])); front, back, seen = [], [], set()
    for p in rows: (front if len(front) < SHOW and (p["id"] in first or p["roaster"] not in seen and not p["ended"]) else back).append(p); seen.add(p["roaster"])
    front += back[:max(0, SHOW - len(front))]; got = {p["id"] for p in front}
    return [{"id": p["id"], "score": 1.0, "exact": p["id"] in first, "more": n >= SHOW} for n, p in enumerate((front + [p for p in back if p["id"] not in got])[:ALL])]


def sold_at(q: str) -> list[dict]:
    site = CHANNELS.get(squeeze(re.sub(r"(?:원두|커피|추천)\s*", "", q))); return spread([p for p in index().items if site in " ".join([p["url"] or "", *((r.get("source") or {}).get("url") or "" for r in p["recipes"])])]) if site else []


def part(q: str) -> set[str]:
    """'스티머스'처럼 '스티머스 커피팩토리'의 앞부분만 말한 로스터. 그런 로스터가 하나일 때만 준다."""
    z = squeeze(q); got = {p["roaster"] for x in (index(), names()) for p in x.items if any(n and squeeze(n.split()[0]) == z for n in (p["roaster_ko"], p["roaster"], p.get("roaster_en")))}
    return got if len(z) >= 3 and len(got) == 1 else set()


# 쓰임새로 찾는 말. 추출법에 적힌 도구와 원두의 종류를 본다. 같은 도구의 다른 표기는 목록에 적힌 이름으로 모은다
USES = [(re.compile(rx, re.I), word) for rx, word in ((r"아이스(?:커피)?|아아|시원하게|차갑게|\biced?\b", "아이스"), (r"하리오\s*브이\s*60|브이\s*60|\bv\s?60\b", "V60"), (r"케[맥멕]스|\bchemex\b", "케멕스"), (r"프렌치\s*프레스|\bfrench\s*press\b", "프렌치프레스"), (r"에어로\s*프레스|\baero\s*press\b", "에어로프레스"), (r"모카\s*포트|\bmoka\s*pot\b", "모카포트"), (r"에스프레소\s*머신|에스프레소|\bespresso\b", "에스프레소"), (r"칼리타\s*웨이브|\bkalita\s*wave\b", "칼리타 웨이브"), (r"블[렌랜]드|블렌딩|\bblends?\b", "=블렌드"), (r"싱글\s*오리진|\bsingle\s*origin\b", "=싱글오리진"), (r"(?:핸드\s*)?드립(?!백)|푸어\s*오버|\bpour[\s-]*over\b", "+filter"))]
GRADE, ROAST = re.compile(r"(?<![A-Za-z0-9])G\s?([1-4])(?![A-Za-z0-9])", re.I), re.compile(r"(?:약|중약|중|중강|강)배전")
FILL = re.compile(r"(?:원두|커피|추천|추천해줘|추천해|레시피|추출법|추출|드리퍼|찾아줘|찾기|용|용으로|으로|로|에|할|수|있는|하는|위한|마시기|마실|먹기|내리기|내려|내릴|좋은|맞는|어울리는|만들|만들기|쓰는|쓸)")
VAGUE = re.compile(r"(?:선물용?|선물하기|맛있는|맛|드립백|캡슐|분쇄|(?:약|중약|중|중강|강)배전|괜찮은|인기|인기있는|유명한|베스트|라떼용?|우유|아무거나|요즘|신상|신제품|새로운|가성비|저렴한|싼|비싼|입문|입문용|초보|초보자|집에서|홈카페|데일리|매일|스페셜티|좀|뭐|어떤|제일|가장|국내|한국)(?:로|으로|에|용)?")


@lru_cache(1)
def kit_words() -> set[str]:
    """추출법에 적힌 도구 이름의 낱말."""
    return {w for p in index().items for r in p["recipes"] for w in re.findall(r"[가-힣A-Za-z]{2,}\d*", r["tool"])}


def vague(q: str) -> bool:
    """'선물용 원두', '원두 추천'처럼 무엇을 찾는지 알 수 없는 말인가. AI에 물어도 답이 없으므로 바로 다른 말로 찾게 한다."""
    w = re.findall(r"\w+", q); return bool(w) and all(FILL.fullmatch(x) or VAGUE.fullmatch(x) or tokens(x) == [] or all(t in COMMON for t in tokens(x)) for x in w)


def broad(q: str) -> list[dict]:
    """'게이샤', '에티오피아 내추럴', '예가체프 G1', '하리오 V60', '아이스 블렌드'처럼 산지, 품종, 가공, 등급, 쓰임새만 말했으면 거기에 맞는 원두를 모두 준다.
    원두 이름을 가리키는 말이 하나라도 있으면 빈 목록이다. 등급은 맞는 것을 앞에 두고, 나머지도 뒤에 남긴다."""
    ix, nx = index(), names(); uses, left = [], q; grade = {m[1] for m in GRADE.finditer(q)}; roast = ROAST.findall(q); left = ROAST.sub(" ", GRADE.sub(" ", left))
    for rx, w in USES:
        if rx.search(left): uses.append(w); left = rx.sub(" ", left)
    kit = kit_words(); more = [w for w in left.split() if w in kit]; uses += more; left = " ".join(w for w in left.split() if w not in more and not FILL.fullmatch(w))
    words = [t for t in tokens(left) if t not in COMMON]; plain = ix.weak | set(WAYS) | {t for k, v in LANDS.items() for t in (k, *v.split())}
    if not (words or uses or grade or roast) or not all(t in plain for t in words) or not words and more and not all(w in kit for w in more): return []
    land = {t: k for k, v in LANDS.items() for t in v.split()}; words = [land.get(t, t) for t in words]; tools_ = [w for w in uses if w[0] not in "=+"]
    def fits(x, p):
        own = {land.get(t, t) for n in x.tok[p["id"]][0] for t in n} | {land.get(t, t) for t in tokens(f"{p['origin'] or ''} {p['process'] or ''}")}
        return all(w in own for w in words) and all(w in p["name_ko"] for w in roast) and all(p.get("kind") == w[1:] for w in uses if w[0] == "=") and (not any(w[0] == "+" for w in uses) or any(r["method"] == "filter" for r in p["recipes"])) and (not tools_ or any(all(w.lower() in r["tool"].lower() for w in tools_) for r in p["recipes"]))
    first = {i for x in (ix, nx) for i in x.same.get(squeeze(q), [])}; got = [p for x in (ix, nx) for p in x.items if fits(x, p)]; best = [p for p in got if grade <= set(GRADE.findall(p["name_ko"]))]
    near = lambda p: (not all(w in squeeze(p["name_ko"]) for w in words + tools_), (p["origin"] or "").count(","))   # 이름에 그 말이 있는 것, 여러 나라를 섞지 않은 것이 먼저다
    rows = spread(best, first, near); return rows if len(best) == len(got) or not (words or uses or roast) else [h | {"more": n >= SHOW} for n, h in enumerate((rows + spread([p for p in got if p not in best], first, near))[:ALL])]


def search_bean(query: str, roaster: str = "", from_photo: bool = False) -> dict:
    """원두 이름(한국어·영어·일본어)으로 목록을 찾는다. verdict는 코드가 정한 판정이다: confirm=확정, choose=후보 중 고르기, none=없음."""
    ix, nx = index(), names(); q = CALLED[0].sub(lambda m: CALLED[1][squeeze(m[0])], query[:600]); full = f"{q} {roaster[:80]}".strip(); mine = ix.roasters_in(full); who = set() if squeeze(full) in ix.same or squeeze(full) in nx.same else mine | nx.roasters_in(full)   # 이름이 똑같은 원두가 있으면 이름 속의 '라 테라사'를 테라로사로 읽지 않는다
    of = lambda i: bean_of(i)["roaster"]; out = lambda v, c: {"verdict": v, "candidates": [brief(bean_of(h["id"])) | {"score": h["score"], "exact": h.get("exact", False), "more": h.get("more", False)} for h in c], "roasters": sorted(who)}
    if not from_photo and (all_ := whole(full, who) or sold_at(full) or ROAST.fullmatch(re.sub(r"\s+|원두|커피|추천", "", full)) and broad(full)): return out("choose", all_)   # '중배전'은 '중배전 블렌드'가 아니라 볶은 정도다
    a, b = (x.search(q, roaster[:80], k=MANY, photo=from_photo) for x in (ix, nx)); v = ix.decide(a, from_photo); words = [w for w in re.findall(r"\w+", q) if w not in ("커피", "원두", "coffee")]
    if who and (mine or v != "confirm"): a = [h for h in a if of(h["id"]) in who]; v = ix.decide(a, from_photo)
    if who: b = [h for h in b if of(h["id"]) in who]
    w = nx.decide(b, from_photo); said = lambda c: c[0]["overlap"]["name" if from_photo else "query"] if c else 0
    if v == "confirm" and not a[0].get("exact") and a[0]["overlap"]["name"] < 0.1 and not from_photo and not any(says(x, a[0]["id"]) for x in words): return out("choose", whole("", {of(a[0]["id"])}))   # 'fritz'처럼 로스터만 맞은 것이다. 원두가 하나뿐이어도 그 원두라고 정하지 않는다
    same = lambda h: squeeze(re.sub(re.escape(bean_of(h["id"])["roaster_ko"]), "", full)) == squeeze(bean_of(h["id"])["name_ko"])   # 로스터를 빼면 물어본 말이 그 원두의 이름과 똑같은가
    if v == "confirm" and (twin := [h for h in b if h.get("exact") or same(h)]) and not a[0].get("exact") and not same(a[0]): return out("confirm", twin) if len(twin) == 1 and of(twin[0]["id"]) in who else out("choose", (twin + a)[:SHOW])   # '콜롬비아 디카페인'이 이름표에 똑같이 있으면 '콜롬비아 엘 트리운포 디카페인'으로 정하지 않는다
    if v == "confirm" and not (b and b[0].get("exact") and of(b[0]["id"]) != of(a[0]["id"])): return out(v, a[:SHOW])
    if w == "confirm" and said(b) >= said(a) + 0.06 and not any(h.get("exact") for h in a): return out(w, b[:SHOW])
    c = blend(a if v != "none" else [], b if w != "none" else []); best = c[0]["score"] if c else 0; odd = False
    rest = []; c = [h for h in c if h.get("exact") or h["score"] >= 0.6 * best]; near = [h for n, h in enumerate(c) if h.get("exact") or n < 3 or h["score"] >= 0.9 * best][:SHOW]
    if who and c and (rest := [w for w in words if not any(like(w.lower(), t) >= 0.75 or w in squeeze(r) for r in who for x in (ix, nx) for t in x.called(r))]):   # 로스터 말고 물은 말. 그 말이 이름에 있는 원두만 앞에 둔다
        fit = [h for h in c if any(says(w, h["id"]) or w in (bean_of(h["id"])["origin"] or "") for w in rest)]; near = [h for h in near if h in fit] or fit[:SHOW] or near
        odd = not fit and max(h["overlap"]["name"] for h in c) < 0.2   # 로스터만 맞고 이름은 하나도 안 맞는다. 찾은 것처럼 묻지 않고, 그 로스터의 다른 원두로 아래에 보여 준다
    if not from_photo and not odd:   # 로스터만, 또는 산지나 품종, 쓰임새만 말했다. 몇 개만 보여 주지 않고 모두 볼 수 있게 한다
        wide = (whole("", who) if c and len(who) == 1 and not rest else []) if who else broad(q) or whole("", part(q))
        if len(wide) > len(near): return out("choose", wide)
    return out("choose" if c and not odd else "none", near + [h | {"more": True} for h in c if h not in near])


_CALLED = {"폴바셋": "폴 바셋", "스벅": "스타벅스", "투썸": "투썸플레이스", "커클랜드": "커클랜드 시그니처", "블루 보틀": "블루보틀", "보헤미안": "보헤미안 박이추커피", "박이추커피": "보헤미안 박이추커피"}   # 사람들이 줄여 부르거나 붙여 쓰는 로스터 이름
CALLED = re.compile(r"(?<![가-힣])(?:폴바셋|스벅|투썸(?! ?플)|커클랜드(?! ?시그)|블루 보틀|보헤미안(?! ?박)|(?<!보헤미안 )박이추 ?커피)"), {squeeze(k): v for k, v in _CALLED.items()}


MANY = 24   # 이름으로 찾을 때 '더 보기'까지 합친 후보의 수


def blend(a, b):
    """추출법이 있는 원두(a) 사이에 이름만 아는 원두(b)를 끼운다. 물어본 말에 더 맞을 때만 앞에 둔다."""
    out, rest = [], list(b)
    for h in a:
        while rest and (rest[0].get("exact", False), rest[0]["overlap"]["query"] - 0.05) > (h.get("exact", False), h["overlap"]["query"]): out.append(rest.pop(0))
        out.append(h)
    return (out + rest)[:MANY]


def whole(q: str, who: set[str]) -> list[dict]:
    """로스터 이름만 말했으면 그 로스터의 원두를 모두 준다. 추출법이 있는 것과 지금 파는 것이 먼저다."""
    ix, z = index(), squeeze(q); same = {r for r in who for n in [r, next((p.get("roaster_en") or "" for x in (ix, names()) for p in x.items if p["roaster"] == r), "")] if n and (z == squeeze(n) or ix.core(q) and ix.core(q) == ix.core(n) and not re.search(r"\d", q))}
    if not q: same = who
    rows = sorted((p for x in (ix, names()) for p in x.items if p["roaster"] in same), key=lambda p: (not p["recipes"], p["ended"], p["name_ko"])) if same else []
    return [{"id": p["id"], "score": 1.0, "more": n >= SHOW} for n, p in enumerate(rows)]


def suggest(q: str) -> list[dict]:
    """입력하는 동안 보여 줄 후보. 추출법이 있는 원두를 먼저 두고, 이름만 아는 원두도 두 자리는 남긴다. 친 말과 이름이 똑같으면 그것이 먼저다."""
    a, b = index().suggest(q), names().suggest(q); b = b[:max(2, 5 - len(a))]
    return [brief(bean_of(i)) for i in (b + a if squeeze(q) in names().same and squeeze(q) not in index().same else a + b)]


def search_taste(query: str) -> dict:
    """'고소하고 산미 없는 원두'처럼 맛으로 찾는다. 판매자가 적은 맛 설명만 보고 코드가 고른다. 산지나 가공, 로스터를 함께 말하면 그 안에서 찾는다. 맛으로 찾는 말이 아니면 verdict가 none이다."""
    query = taste.korean(query[:120]); ix, w = index(), taste.wish(query); none = {"verdict": "none", "candidates": [], "roasters": []}
    if not w or ix.same.get(squeeze(query)) and not re.search(r"(?:커피|원두)$", query.strip()): return none   # '다크초콜릿 블렌드'처럼 그대로 원두 이름이면 이름으로 찾는다
    if w["rest"] and ix.decide(ix.search(query[:120], k=8)) == "confirm": return none
    own = lambda p: {squeeze(x) for k in ("origin", "process", "kind") for x in (p[k] or "").split(", ")} | {squeeze(p["roaster_ko"]), squeeze(p["roaster"])} | {t for n in ix.tok[p["id"]][0] for t in n if t in ix.weak}   # 게이샤처럼 여러 로스터가 이름에 쓰는 말
    kin = [p for p in ix.items if all(any(squeeze(x) in o for o in own(p)) for x in w["rest"])]   # 원두 이름을 말한 것이면 여기서 하나도 남지 않는다
    got = sorted(((f, p) for p in kin if (t := taste.notes().get(p["id"])) and (f := taste.fits(w, t)) is not None), key=lambda x: (x[1]["country"] != "KR", x[1]["ended"], len((x[1]["origin"] or "").split(", ")) if w["rest"] else 0, -round(x[0], 1), not taste.notes()[x[1]["id"]]["notes"], x[1]["id"]))
    if not got: return none
    front, back, n = [], [], {}
    for f, p in got:   # 한 로스터가 앞자리를 다 차지하지 않게 하나씩
        n[p["roaster"]] = n.get(p["roaster"], 0) + 1; (front if n[p["roaster"]] == 1 and len(front) < 5 else back).append((f, p))
    same = [(9, ix.by_id[i]) for i in ix.same.get(squeeze(query), [])]; rows = same + [x for x in front + back if x[1]["id"] not in {p["id"] for _, p in same}]   # '고소한 커피'라는 이름의 원두도 있다
    return {"verdict": "choose", "candidates": [brief(p) | {"score": round(f, 2), "exact": False, "sure": False, "more": i >= 5, "taste": taste.told(taste.notes().get(p["id"]) or {"notes": [], "kinds": []}, w)} for i, (f, p) in enumerate(rows[:20])], "roasters": []}


def search_bag(b) -> dict:
    """AI가 읽은 봉투(vision.BagReading)로 목록을 찾는다. search_bean과 같은 모양으로 답한다."""
    j = lambda *x: " ".join(filter(None, x)); ix, nx = index(), names(); read = (j(b.roaster, b.roaster_ko)[:120], j(b.product, b.product_ko)[:200], j(b.process, b.raw)[:600]); v, hits = ix.bag(*read)
    said = [t for t in (tokens(j(b.roaster_ko, b.product_ko)), tokens(j(b.roaster, b.product)), tokens(f"{read[0]} {read[1]}")) if t]; fit = lambda x, h: max((x.overlap(t, h["id"]) for t in said), key=lambda o: (o["query"], o["name"]))   # 한글 이름만 아는 원두도 있어 한글과 영어로 읽은 것을 따로 견준다
    if v == "confirm":   # 이름만 아는 같은 로스터의 원두가 읽은 이름과 더 잘 맞거나, '45'와 '65'처럼 숫자가 다르면 확정하지 않고 둘 다 보여 준다
        num = lambda x: set(re.findall(r"\d+", x)) - set(re.findall(r"\d+", " ".join(read))); o = fit(ix, hits[0]); odd = bool(num(ix.by_id[hits[0]["id"]]["name_ko"])); own = nx.maker(read[0])
        near = [(f["query"], x["id"]) for x in nx.items if x["roaster"] in own and not num(x["name_ko"]) and (f := fit(nx, x))["name"] >= 0.95 and (f["query"] > o["query"] + 0.05 or odd and f["query"] >= o["query"])]
        if near: v, hits = "choose", [{"id": i, "score": 1.0, "sure": True} for _, i in sorted(near, reverse=True)[:2]] + [hits[0] | {"sure": True}]
    elif read[0] or read[1]:   # 이름만 아는 원두에서도 찾는다. 로스터와 이름이 모두 맞으면 확정한다
        w, more = nx.bag(*read)
        have = [fit(ix, h) for h in hits]; best = max((o["query"] for o in have), default=0); top = fit(nx, more[0])["query"] if w == "confirm" else 0
        if w == "confirm" and not any(o["name"] >= 0.5 and o["query"] >= top - 0.15 for o in have): v, hits = w, more[:1]   # 추출법이 있는 쪽에도 읽은 말을 그만큼 설명하는 원두가 있으면 고르게 한다
        else:   # 읽은 말을 추출법이 있는 원두보다 더 잘 설명하는 것은 맨 앞, 이름이 맞는 것은 그다음, 같은 로스터의 나머지는 더 보기에 둔다
            own = nx.maker(read[0]); mine = lambda h: nx.by_id[h["id"]]["roaster"] in own; more = [h | {"sure": True} for h in more] if w == "confirm" else more; o = {h["id"]: fit(nx, h) for h in more}
            good = sorted((h for h in more if h.get("sure") and (o[h["id"]]["name"] >= 0.8 or mine(h)) or o[h["id"]]["name"] >= 0.55 and o[h["id"]]["query"] > best + 0.1), key=lambda h: -round(o[h["id"]]["query"], 2)); front = [h for h in good if o[h["id"]]["query"] > best + 0.1][:3]
            mid = [h for h in good if h not in front and (o[h["id"]]["name"] >= 0.8 or mine(h) and o[h["id"]]["query"] > best)][:2]; rest = sorted((h for h in good if h not in front + mid), key=lambda h: not mine(h)); sure = [h for h in hits if h.get("sure")][:5]; ids = {h["id"] for h in sure}; new = len(front + mid)
            hits = [h | {"more": n >= SHOW + new} for n, h in enumerate(front + sure + mid + [h for h in hits if h["id"] not in ids] + rest)]; v = "choose" if hits and (new or rest) else v
    return {"verdict": v, "candidates": [brief(bean_of(h["id"])) | {"score": h["score"], "exact": False, "more": h.get("more", False), "sure": h.get("sure", v == "confirm")} for h in hits], "roasters": []}


def get_recipe(product_id: str) -> dict:
    """원두 하나의 공식 추출법, 출처 주소, 확인 날짜를 가져온다."""
    p = index().by_id.get(product_id)
    return {"found": True, "card": card(p)} if p else {"found": False}


def check_recipe(recipe: dict) -> dict:
    """추출법의 물 합계, 시간 순서, 온도와 비율을 검산한다."""
    return check(recipe)


def find_similar(description: str, method: str = "filter") -> dict:
    """공식 추출법이 없을 때 산지와 가공방식이 비슷한 원두의 추출법을 찾는다. 참고용이며 공식이 아니다."""
    ix = index(); return {"references": [brief(ix.by_id[h["id"]]) | {"why": h["why"], "recipe": next(r for r in card(ix.by_id[h["id"]])["recipes"] if r["method"] == method and r["scope"] == "bean")} for h in ix.similar(description[:300], method)]}


def save_to_shelf(shelf: str, card: dict) -> dict:
    """원두함에 저장한다. 이미 있으면 기존 카드를 돌려준다."""
    if not re.fullmatch(r"[A-Z2-9]{4}(-[A-Z2-9]{4}){2}", shelf): return {"saved": False, "error": "원두함 코드 형식이 다릅니다."}
    try: return {"saved": True} | store().save(shelf, card)
    except KeyError as e: return {"saved": False, "error": str(e)}
