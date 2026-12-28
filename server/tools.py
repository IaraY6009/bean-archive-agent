"""에이전트가 쓰는 도구 다섯 개. 찾기, 추출법, 검산, 비슷한 원두, 저장."""
import re, time
from functools import lru_cache
from .check import check, BATCH_TOOLS
from . import sale
from .search import Index, printed
from .store import Store


@lru_cache(1)
def index(): return Index()
@lru_cache(1)
def store(): return Store()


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
    p = index().by_id.get(card["id"]) or {}; return card | {"bean": card["bean"] | {"ended": bool(p.get("ended")), "seen": p.get("seen")}}


def brief(p): return {"id": p["id"], "roaster": p["roaster"], "roaster_ko": p["roaster_ko"], "name": p["name"], "name_ko": p["name_ko"], "origin": p["origin"], "process": p["process"], "country": p["country"], "ended": p["ended"], "methods": sorted({r["method"] for r in p["recipes"]})}


def card(p, refs=None):
    rs = []
    for r in p["recipes"]:
        c = check(r); rs.append(r | {"mode": c["mode"], "problems": c["problems"]})
    # 안내할 수 있는 것 → 원두 전용 → 원두에 맞는 방식 → 한두 잔용 순으로 보여 준다
    rs.sort(key=lambda r: (r["mode"] == "source", r["scope"] != "bean", r["method"] == "espresso" and "espresso" not in p["name"].lower(), r["tool"] in BATCH_TOOLS))
    return {"id": p["id"], "tier": p.get("tier", "official"), "bean": {k: p.get(k) for k in ("roaster", "roaster_ko", "country", "name", "name_ko", "kind", "origin", "process", "unstated", "partial", "notes", "ended", "seen")},
            "source": {"url": p.get("url"), "label": p.get("channel"), "checked": p.get("checked")}, "recipes": rs, "refs": refs or []}


def search_bean(query: str, roaster: str = "", from_photo: bool = False) -> dict:
    """원두 이름(한국어·영어·일본어)으로 목록을 찾는다. verdict는 코드가 정한 판정이다: confirm=확정, choose=후보 중 고르기, none=없음."""
    ix = index(); q = query[:600]; hits = ix.search(q, roaster[:80], k=8, photo=from_photo)
    return {"verdict": ix.decide(hits, from_photo), "candidates": [brief(ix.by_id[h["id"]]) | {"score": h["score"], "exact": h.get("exact", False)} for h in hits], "roasters": sorted(ix.roasters_in(f"{q} {roaster}"))}


def search_bag(b) -> dict:
    """AI가 읽은 봉투(vision.BagReading)로 목록을 찾는다. search_bean과 같은 모양으로 답한다."""
    j = lambda *x: " ".join(filter(None, x)); ix = index(); v, hits = ix.bag(j(b.roaster, b.roaster_ko)[:120], j(b.product, b.product_ko)[:200], j(b.process, b.raw)[:600])
    return {"verdict": v, "candidates": [brief(ix.by_id[h["id"]]) | {"score": h["score"], "exact": False, "more": h.get("more", False), "sure": h.get("sure", v == "confirm")} for h in hits], "roasters": []}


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
