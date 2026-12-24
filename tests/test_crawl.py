"""수집 규칙 시험. 가짜 사이트로만 시험하고 실제 사이트에는 접속하지 않는다."""
import sys
from pathlib import Path
import httpx, pytest
sys.path.insert(0, str(Path(__file__).parent.parent / "ingest"))
import crawl


def site(tmp_path, robots="User-agent: *\nDisallow: /product/secret", agents=None, code=200):
    asked = []
    def answer(q):
        asked.append((q.url.path, q.headers["user-agent"])); p = q.url.path
        if p == "/robots.txt": return httpx.Response(200, text=robots, headers={"content-type": "text/plain"})
        if p == "/agents.md": return httpx.Response(200 if agents else 404, text=agents or "", headers={"content-type": "text/plain"})
        if p == "/sitemap.xml": return httpx.Response(200, text="".join(f"<loc>https://naivo.in/{x}</loc>" for x in ("product/a", "product/secret", "about")))
        return httpx.Response(code, text="<h1>ok</h1>")
    c = httpx.Client(transport=httpx.MockTransport(answer), headers={"User-Agent": crawl.UA}, follow_redirects=True)
    crawl.crawl("naivo.in", tmp_path, 9, c, gap=0); return [p for p, _ in asked], {u for _, u in asked}, [f.read_text(encoding="utf-8") for f in tmp_path.rglob("*.html")]

def test_only_allowed_products(tmp_path):
    asked, ua, files = site(tmp_path)
    assert "/product/a" in asked and "/product/secret" not in asked and "/about" not in asked
    assert ua == {crawl.UA} and files == ["<!--https://naivo.in/product/a-->\n<h1>ok</h1>"]

def test_signed_bots_only_site_is_skipped(tmp_path):
    asked, _, files = site(tmp_path, agents="Use Web Bot Auth to sign requests"); assert set(asked) == {"/robots.txt", "/agents.md"} and not files

def test_blocked_site_is_skipped(tmp_path):
    asked, _, files = site(tmp_path, robots="User-agent: *\nDisallow: /"); assert set(asked) == {"/robots.txt", "/agents.md"} and not files

def test_stops_when_refused(tmp_path):
    asked, _, files = site(tmp_path, robots="User-agent: *\nAllow: /", code=429); assert asked.count("/product/a") == 1 and "/product/secret" not in asked and not files

@pytest.mark.parametrize("path,ok", [("/product/a", True), ("/exec/front/Product/x", False), ("/member/agreement.html", False), ("/board/free/write.html", False), ("/board/free/list.html", True),
    ("/skin-mobile1/x", False), ("/shop?page_4=2", False), ("/a.pdf", False), ("/a.pdf?x=1", True), ("/member/open/x", True), ("/%ED%99%80/x", False)])
def test_robots_wildcards(path, ok):
    """예전에는 '*'가 든 규칙을 글자 그대로 읽어 막힌 주소를 허용으로 봤다."""
    r = crawl.Robots("User-agent: bingbot\nDisallow: /\n\nUser-agent: *\nDisallow: /exec/front/\nDisallow: /member/\nAllow: /member/open/\nDisallow: /board/*/write.html\nDisallow: /skin-*/\nDisallow: /*page_4=\nDisallow: /*.pdf$\nDisallow: /홀/\n", crawl.UA)
    assert r.allows("https://x.kr" + path) is ok


def test_robots_own_group_and_empty():
    assert not crawl.Robots("User-agent: *\nAllow: /\nUser-agent: coffee-recipe-indexer\nUser-agent: foo\nDisallow: /", crawl.UA).allows("https://x.kr/a")
    assert crawl.Robots("", crawl.UA).allows("https://x.kr/a") and crawl.Robots("User-agent: *\nDisallow:", crawl.UA).allows("https://x.kr/a")


def test_server_error_on_robots_means_no():
    c = httpx.Client(transport=httpx.MockTransport(lambda q: httpx.Response(503))); assert not crawl.Polite(c, 0).allowed("https://x.kr/a")
