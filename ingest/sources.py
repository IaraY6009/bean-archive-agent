"""데이터를 가져온 곳을 data/에 적힌 출처 주소에서 세어 docs/sources.md를 만든다.  uv run ingest/sources.py"""
import json, re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse
ROOT = Path(__file__).resolve().parent.parent
load = lambda n: json.loads((ROOT / "data" / f"{n}.json").read_text(encoding="utf-8"))
ONE = {"prod.danawa.com": "danawa.com", "search.danawa.com": "danawa.com", "mfront.homeplus.co.kr": "homeplus.co.kr"}   # 같은 곳의 다른 주소
FILES = {"redbrown.img4.kr", "cdn.shopify.com", "m.media-amazon.com"}   # 그림이나 설명서만 두는 서버. 사이트로 세지 않는다
NATION = dict(CA="캐나다", US="미국", CZ="체코", DE="독일", IN="인도", ZA="남아공", ES="스페인", CH="스위스", GB="영국", PL="폴란드", IT="이탈리아", IE="아일랜드", NL="네덜란드", JP="일본", SI="슬로베니아", AU="호주", SK="슬로바키아", FR="프랑스")


def site(u):
    h = urlparse(u or "").netloc.lower(); h = ONE.get(h, h); return None if h in FILES else re.sub(r"^(www|m)\.", "", h) or None


def sites(p): return {s for u in (p["url"], *p.get("also", []), *((r.get("source") or {}).get("url") for r in p["recipes"])) if (s := site(u))}


def by_site(items):
    """사이트마다 (원두 수, 로스터들). 원두가 많은 곳부터."""
    n, who = Counter(), defaultdict(Counter)
    for p in items:
        for s in sites(p): n[s] += 1; who[s][p["roaster_ko"]] += 1
    return [(s, k, [r for r, _ in who[s].most_common()]) for s, k in sorted(n.items(), key=lambda x: (-x[1], x[0]))]


def table(head, rows): return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows)])
def link(s): return f"[{s}](https://{s})"
def names(who): return ", ".join(who) if len(who) <= 3 else f"로스터·브랜드 {len(who)}곳"


def build():
    cat, tags, how, films, grind = load("catalog"), load("names"), load("methods"), load("videos"), load("grinders")
    kr, abroad = [p for p in cat if p["country"] == "KR"], [p for p in cat if p["country"] != "KR"]
    a, b, c = by_site(kr), by_site(abroad), by_site(tags); S = lambda t: {x[0] for x in t}; R = lambda ps: len({p["roaster_ko"] for p in ps}); nation = {s: NATION[p["country"]] for p in abroad for s in sites(p)}
    h = Counter(filter(None, (site(m["url"]) for m in how)))
    tv = Counter(v["channel"] for v in films); g = sorted({s for x in grind if (s := site(x.get("source")))})
    shops, own = [x for x in a if len(x[2]) > 1], [x for x in a if len(x[2]) == 1]
    return f"""# 데이터를 가져온 곳

[README](../README.md)로 돌아가기

원두 정보는 **사이트 {len(S(a) | S(b) | S(c))}곳**에서 모았습니다. 국내 {len(S(a) | S(c))}곳, 해외 {len(S(b))}곳입니다. 모은 방법과 이용 조건은 [데이터](data.md)에 있습니다. 이 문서는 `ingest/sources.py`가 데이터에 적힌 출처 주소를 세어 만듭니다.

{table(["무엇", "원두", "로스터·브랜드", "사이트"], [["국내, 추출법이 있는 원두", f"{len(kr):,}종", f"{R(kr)}곳", f"{len(a)}곳"], ["국내, 이름표만 있는 원두", f"{len(tags):,}종", f"{R(tags)}곳", f"{len(c)}곳"], ["해외, 추출법이 있는 원두", f"{len(abroad):,}종", f"{R(abroad)}곳", f"{len(b)}곳"]])}

이름표는 로스터가 추출법을 공개하지 않은 원두입니다. 국내의 두 줄에는 겹치는 사이트가 있습니다. 한 원두를 여러 곳에서 확인했으면 곳마다 셉니다.

## 국내: 추출법

### 여러 로스터의 원두를 파는 곳

{table(["사이트", "로스터·브랜드", "원두"], [[link(s), names(w), n] for s, n, w in shops])}

### 로스터와 브랜드의 사이트

{table(["로스터·브랜드", "사이트", "원두"], [[w[0], link(s), n] for s, n, w in own])}

## 국내: 이름표

{table(["로스터·브랜드", "사이트", "원두"], [[names(w), link(s), n] for s, n, w in c])}

## 해외: 추출법

{table(["나라", "로스터", "사이트", "원두"], [[nation[s], names(w), link(s), n] for s, n, w in b])}

## 도구별 레시피

제조사, 바리스타, 로스터가 공개한 레시피 {len(how)}개입니다. 사이트 {len(h)}곳에서 옮겼고, 괄호 안은 개수입니다.

{", ".join(f"{link(s)}({n})" for s, n in sorted(h.items(), key=lambda x: (-x[1], x[0])))}

## 공식 추출 영상

유튜브 채널 {len(tv)}곳의 영상 {len(films)}개입니다. 괄호 안은 개수입니다.

{", ".join(f"{k}({n})" for k, n in tv.most_common())}

## 그라인더 눈금

{", ".join(map(link, g))}
"""


if __name__ == "__main__":
    f = ROOT / "docs" / "sources.md"; f.write_text(build(), encoding="utf-8", newline="\n"); print(f.name, f.stat().st_size // 1024, "KB")
