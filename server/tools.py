"""에이전트가 쓰는 도구 다섯 개. 찾기, 추출법, 검산, 비슷한 원두, 저장."""
import re
from functools import lru_cache
from .check import check, BATCH_TOOLS
from .search import Index
from .store import Store


@lru_cache(1)
def index(): return Index()
@lru_cache(1)
def store(): return Store()


def brief(p): return {"id": p["id"], "roaster": p["roaster"], "roaster_ko": p["roaster_ko"], "name": p["name"], "name_ko": p["name_ko"], "origin": p["origin"], "process": p["process"], "country": p["country"], "ended": p["ended"], "methods": sorted({r["method"] for r in p["recipes"]})}


def card(p, refs=None):
    rs = []
    for r in p["recipes"]:
        c = check(r); rs.append(r | {"mode": c["mode"], "problems": c["problems"]})
    # 안내할 수 있는 것 → 원두 전용 → 원두에 맞는 방식 → 한두 잔용 순으로 보여 준다
    rs.sort(key=lambda r: (r["mode"] == "source", r["scope"] != "bean", r["method"] == "espresso" and "espresso" not in p["name"].lower(), r["tool"] in BATCH_TOOLS))
    return {"id": p["id"], "tier": p.get("tier", "official"), "bean": {k: p.get(k) for k in ("roaster", "roaster_ko", "country", "name", "name_ko", "kind", "origin", "process", "unstated", "partial", "notes", "ended")},
            "source": {"url": p.get("url"), "label": p.get("channel"), "checked": p.get("checked")}, "recipes": rs, "refs": refs or []}


def search_bean(query: str, roaster: str = "", from_photo: bool = False) -> dict:
    """원두 이름(한국어·영어·일본어)으로 목록을 찾는다. verdict는 코드가 정한 판정이다: confirm=확정, choose=후보 중 고르기, none=없음."""
    ix = index(); q = query[:600]; hits = ix.search(q, roaster[:80], k=8, photo=from_photo)
    return {"verdict": ix.decide(hits, from_photo), "candidates": [brief(ix.by_id[h["id"]]) | {"score": h["score"], "exact": h.get("exact", False)} for h in hits], "roasters": sorted(ix.roasters_in(f"{q} {roaster}"))}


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
