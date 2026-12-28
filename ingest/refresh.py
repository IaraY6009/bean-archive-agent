"""국내 원두가 지금도 팔리는지 PC에서 손으로 다시 확인한다(10분쯤 걸린다).
배포한 서버가 밤마다 같은 확인을 하므로(server/sale.py), 목록을 새로 만들 때만 쓰면 된다.

사용: uv run ingest/refresh.py          확인만 하고 달라진 것을 보여 준다
      uv run ingest/refresh.py --write  korea_all.json에 적는다. 그 뒤 uv run ingest/parse.py로 목록을 다시 만든다
규칙은 crawl.py와 같다. 사이트마다 robots.txt를 지키고 1초에 한 번만 부르며, 그만하라는 응답이 오면 그 사이트는 멈춘다.
- 품절과 판매 종료만 고친다. 추출법의 숫자는 고치지 않고, 원문과 달라진 것이 보이면 사람이 볼 수 있게 이름만 적는다.
- 확인하지 못한 원두는 전에 적은 값과 날짜를 그대로 둔다.
"""
import argparse, collections, concurrent.futures as cf, datetime, html, json, re, sys, tempfile
from pathlib import Path
from urllib.parse import urlparse
import httpx
import korea_all as K
from crawl import UA, Polite
HERE = Path(__file__).parent


def options(raw):
    """언스페셜티 월픽의 선택지마다 (이름, 지금 살 수 있는가)."""
    sell = K.buyable(raw); return {K.N.names(re.sub(r"^(?:\[[^\]]*오픈\]\s*)?(?:#\d+\s+)?|\s*\([^)]*블렌드\)|\s*\[품절\]", "", o), "", None)[0]: ok and "품절" not in o for o, ok in sell.items()}


def look(url, r):
    """상품 페이지 하나에서 (품절인가, 선택지, 코케 추출법)."""
    raw = r.text; host = urlparse(url).netloc
    if host.endswith("koke.kr"):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / f"products_{url.rsplit('/', 1)[1]}.html"; f.write_text(f"<!--{url}-->\n" + raw, encoding="utf-8"); x = K.koke(f)
        return (x["ended"], None, [a[0] for a in x["recipes"]]) if x else (None, None, None)
    return K.ended(raw), options(raw) if "월픽" in K.title(raw) else None, None


def site(host, urls, client=None, gap=1.1):
    """한 사이트를 차례대로 본다. {주소: (품절, 선택지, 추출법)}. 확인하지 못한 주소는 넣지 않는다."""
    out = {}
    with client or httpx.Client(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as c:
        web = Polite(c, gap); fails = 0
        for u in urls:
            if web.stopped or fails >= 5: break
            try:
                if not web.allowed(u): continue
                r = web._get(u)
                if r.status_code in (401, 403, 429): web.stopped = r.status_code
                elif r.status_code in (404, 410): out[u] = (True, None, None)   # 상품이 내려갔다
                elif r.status_code == 200 and (str(r.url) == u or web.allowed(str(r.url))): out[u] = look(u, r); fails = 0
                else: fails += 1
            except httpx.HTTPError: fails += 1
    print(f"{host}: {len(urls)}개 중 {len(out)}개 확인" + (f", {web.stopped} 응답이 와서 멈춤" if web.stopped else ""), flush=True); return out


def apply(items, seen, today):
    """확인한 것을 반영하고 달라진 것을 돌려준다. 한 원두를 여러 곳에서 팔면 모두 끝났을 때만 품절이다."""
    off, on, changed, n = [], [], [], 0
    for k in items:
        got = []
        for u in (k["url"], *k["also"]):
            if u not in seen or seen[u][0] is None: got.append(None); continue
            end, opts, rs = seen[u]
            if opts and k["name_ko"] in opts: end = end or not opts[k["name_ko"]]
            elif opts: end = None if not end else True   # 선택지 이름이 달라져 어느 것인지 모르면 바꾸지 않는다
            got.append(end)
            if rs is not None and u == k["url"] and [{a: b for a, b in r.items() if a != "_ev"} for r in k["recipes"][:len(rs)]] != rs: changed.append(f"{k['roaster_ko']} {k['name_ko']}")
        now = False if False in got else True if None not in got else None
        if now is None: continue
        n += 1; k["checked"] = today
        if now != k["ended"]: (off if now else on).append(f"{k['roaster_ko']} {k['name_ko']}"); k["ended"] = now
    return {"확인": n, "품절이 됨": off, "다시 팖": on, "추출법이 달라짐": changed}


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--write", action="store_true"); a.add_argument("--save", type=Path); a = a.parse_args(); sys.stdout.reconfigure(encoding="utf-8")
    f = HERE / "korea_all.json"; items = json.loads(f.read_text(encoding="utf-8")); hosts = collections.defaultdict(list)
    for u in dict.fromkeys(u for k in items for u in (k["url"], *k["also"])): hosts[urlparse(u).netloc.removeprefix("www.")].append(u)
    with cf.ThreadPoolExecutor(12) as ex: seen = {u: v for r in ex.map(lambda h: site(h, hosts[h]), hosts) for u, v in r.items()}   # 사이트끼리만 동시에 본다
    if a.save: a.save.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
    r = apply(items, seen, datetime.date.today().isoformat())
    for k, v in r.items(): print(k, v if isinstance(v, int) else f"{len(v)}: {', '.join(v[:40])}")
    if a.write: f.write_text(json.dumps(items, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
