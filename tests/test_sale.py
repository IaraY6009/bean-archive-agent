"""판매 여부 자동 확인: 오래된 것은 말하지 않는다, 거절하면 멈춘다, 비밀값 없이는 돌지 않는다."""
import datetime, time
import httpx, pytest
from fastapi.testclient import TestClient
from server import sale, tools
from server.app import app
from server.store import Store

NOW = datetime.datetime(2026, 12, 28, 12, tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp(); DAY = 86400
def bean(url="https://a.kr/1", also=(), ended=False, checked="2026-12-27", name="하나", country="KR"): return {"id": "x", "name_ko": name, "url": url, "also": list(also), "ended": ended, "checked": checked, "country": country}
def row(ended, days=0, opts=None): return {"ended": ended, "at": NOW - days * DAY, "tried": NOW, "opts": opts}
def after(p, **rows): sale.refresh([p], {f"https://a.kr/{k[1:]}": v for k, v in rows.items()}, NOW); return p["ended"], p["seen"]


def test_new_check_replaces_the_old_one():
    assert after(bean(ended=True), u1=row(0)) == (False, "2026-12-28") and after(bean(), u1=row(1, 2)) == (True, "2026-12-26")
def test_old_checks_say_nothing():
    """확인이 멈추면 품절이라는 말도 사라진다."""
    assert after(bean(ended=True, checked="2026-11-01")) == (False, None) and after(bean(ended=True, checked="2026-11-01"), u1=row(1, 11)) == (False, None) and after(bean(ended=True)) == (True, "2026-12-27")
def test_sold_out_only_when_every_shop_is():
    assert after(bean(also=["https://a.kr/2"], checked="2026-11-01"), u1=row(1), u2=row(0, 3)) == (False, "2026-12-25")
    assert after(bean(also=["https://a.kr/2"], checked="2026-11-01"), u1=row(1)) == (False, None) and after(bean(also=["https://a.kr/2"]), u1=row(1), u2=row(1, 4)) == (True, "2026-12-24")
@pytest.mark.parametrize("opts,want", [('{"하나 200g": false, "둘 200g": true}', True), ('{"하나 200g": true, "둘": false}', False), ('{"하나 200g": true, "하나 1kg": false}', None), ('{"둘": false}', None)])
def test_one_page_with_many_beans(opts, want): e, s = after(bean(checked="2026-11-01"), u1=row(0, 0, opts)); assert (e if s else None) == want
def test_reading_twice_gives_the_same():
    p = bean(ended=True); after(p, u1=row(0)); assert after(p) == (True, "2026-12-27")   # 확인한 값이 처음 값을 지우지 않는다
def test_overseas_is_not_judged(): assert after(bean(country="US", ended=True)) == (False, None)


def shop(pages, seen):
    def answer(q):
        seen.append(q.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /no") if q.url.path == "/robots.txt" else pages.get(q.url.path, httpx.Response(404))
    return httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=True)
def go(pages, *paths):
    seen, got = [], {}; sale.visit("a.kr", [f"https://a.kr{p}" for p in paths], lambda u, e, o: got.update({u[12:]: e}), time.time() + 20, shop(pages, seen), 0); return got, seen
ok, out = httpx.Response(200, text='"availability":"https://schema.org/InStock"'), httpx.Response(200, text='"availability":"https://schema.org/OutOfStock"')
def test_pages_are_read(): assert go({"/1": ok, "/2": out, "/4": httpx.Response(200, text="안녕하세요")}, "/1", "/2", "/3", "/4")[0] == {"/1": False, "/2": True, "/3": True, "/4": False}
def test_refusal_stops_the_visit(): got, seen = go({"/1": httpx.Response(403), "/2": ok}, "/1", "/2"); assert got == {"/1": None} and "/2" not in seen
def test_robots_is_kept(): got, seen = go({"/no/1": ok}, "/no/1"); assert got == {"/no/1": None} and "/no/1" not in seen
def test_three_failures_stop_the_visit(): assert len(go({f"/{i}": httpx.Response(500) for i in range(6)}, *(f"/{i}" for i in range(6)))[0]) == 3


def test_nightly_looks_at_the_oldest_first(tmp_path):
    s = Store(str(tmp_path / "s.db")); s.sold("https://a.kr/1", False, None); items = [bean(), bean("https://a.kr/2"), bean("https://b.com/1", country="US")]; seen = []
    r = sale.nightly(s, items, 20, shop({"/1": ok, "/2": out}, seen), 0); assert r["due"] == r["checked"] == 1 and "/1" not in seen and s.sales()["https://a.kr/2"]["ended"] == 1
def test_failed_check_keeps_the_last_answer(tmp_path): s = Store(str(tmp_path / "s.db")); s.sold("u", True, None); s.sold("u", None, None); r = s.sales()["u"]; assert r["ended"] == 1 and r["at"] > 0


def test_only_the_scheduler_can_start_it(monkeypatch):
    ran = []; monkeypatch.setattr("server.app.nightly", lambda *a: ran.append(1) or {"checked": 0})
    with TestClient(app, base_url="http://127.0.0.1:8100") as c:
        monkeypatch.delenv("CRON_SECRET", raising=False); assert c.get("/api/sale").status_code == 401 and c.get("/api/sale", headers={"Authorization": "Bearer "}).status_code == 401
        monkeypatch.setenv("CRON_SECRET", "k" * 20); assert c.get("/api/sale", headers={"Authorization": "Bearer 틀림".encode()}).status_code == 401 and not ran
        assert c.get("/api/sale", headers={"Authorization": "Bearer " + "k" * 20}).status_code == 200 and ran == [1]

def test_a_set_product_without_an_option_name_is_skipped():
    raw = "option_stock_data = '" + __import__("json").dumps({"a": {"option_value_orginal": False, "is_selling": "T"}, "b": {"option_value_orginal": ["하나"], "is_selling": "T", "is_auto_soldout": "F"}}, ensure_ascii=False) + "'"
    assert sale.buyable(raw) == {"하나": True}
