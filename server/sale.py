"""국내 원두가 지금도 팔리는가. 배포한 서버가 밤마다 오래 확인하지 않은 것부터 판매 페이지를 다시 본다.
확인한 지 KEEP일이 지나면 품절이라고도, 판매 중이라고도 말하지 않는다. 그래서 확인이 멈추면 문구도 저절로 사라진다."""
import concurrent.futures as cf, datetime, html, json, re, time
from urllib.parse import urlparse
import httpx
from .polite import UA, Polite

EVERY, KEEP, BUDGET = 3, 10, 230   # 며칠마다 다시 보는가, 며칠까지 믿는가, 한 번에 쓰는 시간(초). Vercel 함수는 300초에 끊긴다


def ended(raw):
    if re.search(r"is_soldout_icon\s*=\s*'T'|class=\"btn_add_soldout[^>]*disabled", raw): return True   # 카페24 새 화면: '구매 불가' 버튼만 남는다
    a = re.search(r'availability"?\s*[:=]\s*"?(?:https?:\\?/\\?/schema\.org\\?/)?(\w+)', raw)
    if a: return a[1] != "InStock"
    if m := re.search(r'data-productSoldOut="(\w+)"', raw): return m[1] == "soldOut"
    return bool(re.search(r'ENABLE:\s*"N"|"soldout"\s*:\s*(?:true|"Y")|class="[^"]*btn_?soldout[^"]*"(?![^>]*display:\s*none)', raw))


def buyable(raw):
    """선택지마다 지금 살 수 있는지. 상품은 판매 중이어도 원두 하나하나는 품절일 수 있다(카페24의 option_stock_data)."""
    m = re.search(r"option_stock_data\s*=\s*'((?:[^'\\]|\\.)*)'", raw); out = {}
    for v in (json.loads(re.sub(r"\\(.)", r"\1", m[1])) if m else {}).values():
        name = v.get("option_value_orginal")
        if not isinstance(name, list) or not name: continue   # 세트 상품은 이름 자리에 false가 온다
        n = html.unescape(name[0]).strip(); out[n] = out.get(n, False) or v.get("is_selling") == "T" and v.get("is_auto_soldout") != "T"
    return out


def look(url: str, raw: str) -> tuple[bool | None, dict | None]:
    """상품 페이지에서 (품절인가, 한 상품에 원두가 여럿이면 선택지마다 살 수 있는가). 알 수 없으면 None."""
    if urlparse(url).netloc.endswith("koke.kr"):
        t = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]+>", " ", raw)); ti = re.search(r"<title>([^<]*)", raw)
        return ("중지" in ti[1] or "일시 품절" in t[:1200], None) if ti and " - " in ti[1] else (None, None)
    return ended(raw), {k: v and "품절" not in k for k, v in buyable(raw).items()} if "월픽" in raw[:20000] else None


def visit(host, urls, save, until, client=None, gap=1.1):
    """한 사이트를 차례대로 본다. save(주소, 품절, 선택지)로 하나씩 적으므로 중간에 끊겨도 본 것은 남는다."""
    n = 0
    with client or httpx.Client(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        web, fails = Polite(c, gap), 0
        for u in urls:
            if web.stopped or fails >= 3 or time.time() > until: break
            try:
                if not web.allowed(u): save(u, None, None); continue
                r = web._get(u)
                if r.status_code in (401, 403, 429): web.stopped = r.status_code; save(u, None, None)
                elif r.status_code in (404, 410): save(u, True, None); n += 1; fails = 0   # 상품이 내려갔다
                elif r.status_code == 200 and (str(r.url) == u or web.allowed(str(r.url))): save(u, *look(u, r.text)); n += 1; fails = 0
                else: save(u, None, None); fails += 1
            except httpx.HTTPError: save(u, None, None); fails += 1
    return n


def nightly(store, items, budget=BUDGET, client=None, gap=1.1) -> dict:
    """본 지 오래된 주소부터 시간이 되는 만큼 확인한다. 사이트끼리만 동시에 본다."""
    now, rows, hosts = time.time(), store.sales(), {}; tried = lambda u: rows[u]["tried"] if u in rows else 0
    for u in sorted({u for p in items if p["country"] == "KR" for u in urls(p)}, key=lambda u: (tried(u), u)):
        if tried(u) < now - (EVERY - 0.5) * 86400: hosts.setdefault(urlparse(u).netloc, []).append(u)
    with cf.ThreadPoolExecutor(12) as ex: n = sum(ex.map(lambda h: visit(h, hosts[h], store.sold, now + budget, client, gap), hosts))
    return {"due": sum(map(len, hosts.values())), "checked": n, "seconds": round(time.time() - now)}


def urls(p): return [p["url"], *p.get("also", [])]


def refresh(items, rows, now=None):
    """확인한 것을 목록에 반영한다. p["seen"]은 확인한 날이고, 믿을 만큼 새로운 것이 없으면 None이다. 여러 곳에서 팔면 모두 끝났을 때만 품절이다."""
    now = now or time.time(); old = now - KEEP * 86400; sq = lambda s: re.sub(r"\W", "", s).lower(); date = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    for p in items:
        if p["country"] != "KR": p["ended"], p["seen"] = False, None; continue
        base = p.setdefault("_base", (p["ended"], datetime.datetime.fromisoformat(p["checked"] + "T12:00:00+09:00").timestamp())); got = []
        for u in urls(p):
            r = rows.get(u)
            if not r or r["ended"] is None or r["at"] < old: continue
            end = bool(r["ended"]); opts = json.loads(r["opts"]) if r["opts"] else None
            if opts and not end:   # 상품은 팔아도 원두 하나하나는 품절일 수 있다. 어느 선택지인지 모르면 말하지 않는다
                ok = {v for k, v in opts.items() if sq(p["name_ko"]) in sq(k)}
                if len(ok) != 1: continue
                end = not ok.pop()
            got.append((end, r["at"]))
        if any(not e for e, _ in got): p["ended"], p["seen"] = False, date(max(t for e, t in got if not e))
        elif got and len(got) == len(urls(p)): p["ended"], p["seen"] = True, date(min(t for _, t in got))
        elif base[1] >= old: p["ended"], p["seen"] = base[0], date(base[1])
        else: p["ended"], p["seen"] = False, None
