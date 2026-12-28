"""로스터 공식 사이트의 상품 페이지를 직접 받아 폴더에 저장한다(외부 크롤링 API를 쓰지 않는다).

사용: python ingest/crawl.py <저장할 폴더> [사이트 이름 ...] [--max 쪽수]     이어서: python ingest/parse.py ...
지키는 규칙
- 이름을 숨기지 않는다. 요청마다 자동 수집 프로그램이라고 밝힌다(UA).
- robots.txt가 막은 주소, agents.md에서 서명된 요청(Web Bot Auth)을 요구하는 사이트는 받지 않는다.
- 한 사이트에 1초에 한 번보다 자주 요청하지 않는다. Crawl-delay가 더 길면 그만큼 기다리고, 그만하라는 응답(401·403·429)이 오면 멈춘다.
- 앱은 이 파일을 쓰지 않는다. 앱은 만들어 둔 data/catalog.json만 읽는다.
"""
import argparse, concurrent.futures as cf, html, re, sys, urllib.parse
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server.polite import UA, Polite, Robots

# 사이트: 원두 상품 주소의 모양
SITES = {
    "www.backyard-coffee.com": r"(?i)(filterkaffee|espresso)[^/]*/C[DX]\.", "www.coffeecircle.com": r"/en/k/", "gardellicoffee.com": r"/coffees/\d", "keencoffee.com": r"/product/",
    "coffeelab.pl": r"/en/product/", "www.doubleshot.cz": r"/cs/products/", "www.nordbeans.cz": r"_z\d+/$", "www.candycane.coffee": r"/en/products/", "stow.si": r"/en/product/",
    "stoll-kaffee.ch": r"/produkt/", "henauer-kaffee.ch": r"/shop/kaffee/[^/]+/[^/]+", "badgeranddodo.ie": r"\.ie/coffee/[^/]+/$", "naivo.in": r"/product/", "curiouslifecoffee.com": r"\.com/product/[^/]+/$",
    "quaffee.co.za": r"/offerings/", "www.coffeein.sk": r"(?i)/detail/\d+/.*zrnkova", "www.terresdecafe.com": r"/en/", "somospuchero.com": r"/producto/"}


def product_urls(web: Polite, host: str, pattern: str) -> list[str]:
    """사이트맵과 첫 화면에서 상품 주소를 찾는다."""
    if not web.allowed(f"https://{host}/"): return []
    todo, seen, found = list(web.maps), set(), []
    while todo and len(seen) < 15:
        m = todo.pop(0)
        if m in seen or m.endswith(".gz"): continue
        seen.add(m); r = web.get(m); locs = [html.unescape(u.strip()) for u in re.findall(r"<loc>(?:<!\[CDATA\[)?([^<\]]+)", r.text)] if r else []
        todo += [u for u in locs if ".xml" in u and not re.search(r"(?i)image|post|blog|author|tag", u)]; found += [u for u in locs if ".xml" not in u]
    if not any(re.search(pattern, u) for u in found) and (r := web.get(f"https://{host}/")): found += [str(r.url.join(html.unescape(u))) for u in re.findall(r'href="([^"#]+)"', r.text)]
    return list(dict.fromkeys(u for u in found if re.search(pattern, u)))


def crawl(host: str, out: Path, limit: int, client=None, gap=1.1) -> str:
    d = out / host; d.mkdir(parents=True, exist_ok=True); n = 0
    with client or httpx.Client(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        web = Polite(c, gap)
        try:
            urls = product_urls(web, host, SITES[host])
            for u in urls[:limit]:
                f = d / (re.sub(r"[^\w-]", "_", u.split("//")[1])[-150:] + ".html")
                if not f.exists() and (r := web.get(u)): f.write_text(f"<!--{r.url}-->\n" + r.text, encoding="utf-8")
                n += f.exists()
        except httpx.HTTPError as e: return f"{host}: {n}쪽을 받고 연결이 끊겼습니다({type(e).__name__})"
    return f"{host}: 상품 주소 {len(urls)}개 중 {n}쪽" + (f", {web.stopped} 응답이 와서 멈춤" if web.stopped else "") + ("" if urls else " (허용하지 않거나 상품 주소를 찾지 못함)")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("out", type=Path); a.add_argument("sites", nargs="*"); a.add_argument("--max", type=int, default=150); a = a.parse_args()
    if bad := set(a.sites) - set(SITES): raise SystemExit(f"목록에 없는 사이트입니다: {', '.join(bad)}")
    with cf.ThreadPoolExecutor(len(SITES)) as ex:   # 사이트끼리만 동시에 받는다. 한 사이트 안에서는 차례대로 받는다.
        for line in ex.map(lambda h: crawl(h, a.out, a.max), a.sites or SITES): print(line, flush=True)
