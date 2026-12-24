"""로스터 공식 사이트의 상품 페이지를 직접 받아 폴더에 저장한다(외부 크롤링 API를 쓰지 않는다).

사용: python ingest/crawl.py <저장할 폴더> [사이트 이름 ...] [--max 쪽수]     이어서: python ingest/parse.py ...
지키는 규칙
- 이름을 숨기지 않는다. 요청마다 자동 수집 프로그램이라고 밝힌다(UA).
- robots.txt가 막은 주소, agents.md에서 서명된 요청(Web Bot Auth)을 요구하는 사이트는 받지 않는다.
- 한 사이트에 1초에 한 번보다 자주 요청하지 않는다. Crawl-delay가 더 길면 그만큼 기다리고, 그만하라는 응답(401·403·429)이 오면 멈춘다.
- 앱은 이 파일을 쓰지 않는다. 앱은 만들어 둔 data/catalog.json만 읽는다.
"""
import argparse, concurrent.futures as cf, html, re, time, urllib.parse, urllib.robotparser as rp
from pathlib import Path
import httpx

UA = "coffee-recipe-indexer/1.0 (automated crawler; non-commercial study; recipe facts only)"
# 사이트: 원두 상품 주소의 모양
SITES = {
    "www.backyard-coffee.com": r"(?i)(filterkaffee|espresso)[^/]*/C[DX]\.", "www.coffeecircle.com": r"/en/k/", "gardellicoffee.com": r"/coffees/\d", "keencoffee.com": r"/product/",
    "coffeelab.pl": r"/en/product/", "www.doubleshot.cz": r"/cs/products/", "www.nordbeans.cz": r"_z\d+/$", "www.candycane.coffee": r"/en/products/", "stow.si": r"/en/product/",
    "stoll-kaffee.ch": r"/produkt/", "henauer-kaffee.ch": r"/shop/kaffee/[^/]+/[^/]+", "badgeranddodo.ie": r"\.ie/coffee/[^/]+/$", "naivo.in": r"/product/", "curiouslifecoffee.com": r"\.com/product/[^/]+/$",
    "quaffee.co.za": r"/offerings/", "www.coffeein.sk": r"(?i)/detail/\d+/.*zrnkova", "www.terresdecafe.com": r"/en/", "somospuchero.com": r"/producto/"}


class Robots:
    """robots.txt 한 벌(RFC 9309). 파이썬 기본 도구는 '*'와 '$'가 든 규칙을 글자 그대로 읽어 막힌 주소를 허용으로 본다. 그래서 직접 읽는다.
    가장 긴 규칙이 이기고, 길이가 같으면 허용이 이긴다."""
    def __init__(self, body: str, agent: str):
        groups, names, open_ = {}, [], False
        for line in body.lstrip("\ufeff").splitlines():
            k, _, v = line.split("#", 1)[0].partition(":"); k, v = k.strip().lower(), v.strip()
            if k == "user-agent":
                names = [*names, v.lower()] if open_ else [v.lower()]; open_ = True; groups.setdefault(v.lower(), [])
            elif k in ("allow", "disallow"):
                open_ = False
                if v: [groups[n].append((len(v), k == "allow", re.compile(".*".join(map(re.escape, v.removesuffix("$").split("*"))) + ("$" if v.endswith("$") else "")))) for n in names]
        name = agent.split("/")[0].lower(); self.rules = groups.get(name, groups.get("*", []))

    def allows(self, url) -> bool:
        path = httpx.URL(url).raw_path.decode("ascii"); hit = [(n, ok) for n, ok, rx in self.rules if rx.match(path) or rx.match(urllib.parse.unquote(path))]
        return max(hit)[1] if hit else True


class Polite:
    """한 사이트에 요청하는 유일한 통로. 허용 여부 확인과 속도 제한을 여기서만 한다."""
    def __init__(self, client, gap=1.1): self.c, self.gap, self.rules, self.last, self.stopped = client, gap, {}, 0.0, None

    def _get(self, url):
        time.sleep(max(0, self.last + self.gap - time.time())); r = self.c.get(url); self.last = time.time()
        return r

    def allowed(self, url) -> bool:
        x = httpx.URL(url); base = f"{x.scheme}://{x.host}"
        if base not in self.rules:
            text = lambda r: r.text if r.status_code == 200 and "html" not in r.headers.get("content-type", "") else ""
            r = self._get(base + "/robots.txt"); p = rp.RobotFileParser(); p.parse(text(r).splitlines()); agents = text(self._get(base + "/agents.md"))
            self.gap = max(self.gap, float(p.crawl_delay(UA) or 0)); self.maps = p.site_maps() or [base + "/sitemap.xml"]
            self.rules[base] = None if r.status_code in (401, 403, 429) or r.status_code >= 500 or "web bot auth" in agents.lower() else Robots(text(r), UA)
        p = self.rules[base]; return p is not None and p.allows(url)

    def get(self, url):
        """허용된 주소만 받는다. 다른 곳으로 옮겨 가면 옮겨 간 주소도 다시 확인한다."""
        if self.stopped or not self.allowed(url): return None
        r = self._get(url)
        if r.status_code in (401, 403, 429): self.stopped = r.status_code; return None
        return r if r.status_code == 200 and (str(r.url) == url or self.allowed(str(r.url))) else None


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
