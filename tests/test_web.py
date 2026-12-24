import asyncio, json
import pytest
from server.tools import store
from fastapi.testclient import TestClient
from server.app import app

@pytest.fixture(scope="module")
def c():
    with TestClient(app, base_url="http://127.0.0.1:8100") as x: yield x

def last(r): return json.loads(r.text.strip().split("\n\n")[-1][6:])

def test_flow(c):
    code = c.post("/api/shelf").json()["code"]; r = last(c.post("/api/find", data={"shelf": code, "text": "다크우드"})); assert r["type"] == "saved"
    c.post(f"/api/shelf/{code}/{r['item']}/brewed"); assert c.get(f"/api/shelf/{code}").json()[0]["brews"] == 1
    assert c.delete(f"/api/shelf/{code}/{r['item']}").json()["removed"] and c.get(f"/api/shelf/{code}").json() == []

def test_demo_beans_open_at_once(c):
    """시연에 쓰는 원두: 고르기 없이 바로 저장되고 물 붓기까지 간다."""
    names, code = {"kr-571": "커피리브레 배드블러드", "kr-198": "나무사이로 다크우드", "kr-1286": "카페뮤제오 겨울 블렌드", "kr-527": "보난자커피 엘 디비소 옴블리곤 콜롬비아"}, c.post("/api/shelf").json()["code"]
    for i, n in names.items():
        r = last(c.post("/api/find", data={"shelf": code, "text": n})); assert (r["type"], r["card"]["id"], r["card"]["recipes"][0]["mode"]) == ("saved", i, "timed") and not r["card"]["bean"]["ended"]

def test_many_devices_ask_for_a_number_together(c):
    """여러 기기가 한꺼번에 연결 번호를 달라고 해도 모두 서로 다른 번호를 받는다."""
    from concurrent.futures import ThreadPoolExecutor
    codes = [c.post("/api/shelf").json()["code"] for _ in range(40)]
    with ThreadPoolExecutor(20) as x: got = list(x.map(lambda k: c.post("/api/link", data={"shelf": k}), codes))
    assert all(r.status_code == 200 for r in got) and len({r.json()["pin"] for r in got}) == 40; store().db.execute("delete from pin")

def test_every_recipe_is_counted_when_checked(c):
    """추출법이 여럿이면 첫 번째만 보고 이상 없다고 하지 않는다. 기록에는 원두 이름이 남는다."""
    code = shelf(c, "커피리브레 배드블러드", "나무사이로 다크우드"); say = [" ".join(s["text"] for s in r["steps"]) for r in c.get(f"/api/runs/{code}").json()]
    assert "추출법 5개를 검산했습니다. 이상 없습니다" in say[0] and "1개는 숫자가 맞지 않아 원문만 보여 줍니다" in say[1] and "‘배드블러드’ 원두의 추출법 5개" in say[1]

def test_candidates_carry_a_recipe(c):
    r = last(c.post("/api/find", data={"shelf": shelf(c), "text": "파나마 게이샤"})); assert r["type"] == "choose" and all(x["recipe"]["mode"] for x in r["candidates"])

def test_errors(c):
    code = c.post("/api/shelf").json()["code"]
    assert c.get("/api/shelf/AAAA-AAAA-AAAA").status_code == 404 and c.post("/api/find", data={"shelf": code}).status_code == 400
    assert c.post("/api/find", data={"shelf": code}, files={"image": ("a.jpg", b"xx", "image/jpeg")}).status_code == 400
    assert "import" not in c.get("/..%2f..%2fserver%2fapp.py").text[:200]

def shelf(c, *names):
    code = c.post("/api/shelf").json()["code"]
    for n in names: assert last(c.post("/api/find", data={"shelf": code, "text": n}))["type"] == "saved"
    return code

def beans(c, code): return {i["card"]["bean"]["name_ko"]: i for i in c.get(f"/api/shelf/{code}").json()}

def test_link_merges_both_shelves_and_stays_shared(c):
    web, app_ = shelf(c, "다크우드", "커피리브레 배드블러드"), shelf(c, "다크우드", "라즈베리 캔디 필터")
    for code, n in ((web, 2), (app_, 1)):
        for _ in range(n): c.post(f"/api/shelf/{code}/{beans(c, code)['다크우드']['item']}/brewed")
    pin = c.post("/api/link", data={"shelf": web}).json()["pin"]; assert len(pin) == 6 and not c.get(f"/api/link/{pin}").json()["used"]
    r = c.post("/api/join", data={"key": f"{pin[:3]} {pin[3:]}", "shelf": app_}).json(); assert r["code"] == web and len(r["items"]) == 3
    assert c.get(f"/api/link/{pin}").json()["used"] and beans(c, web)["다크우드"]["brews"] == 3
    assert all(c.get(f"/api/shelf/{x}/linked").json()["linked"] for x in (web, app_)) and not c.get(f"/api/shelf/{shelf(c)}/linked").json()["linked"]   # 두 기기 모두 '연결됨'으로 보인다
    assert beans(c, app_) == beans(c, web)                                                                      # 옛 코드로도 같은 원두함이 열린다
    c.post("/api/find", data={"shelf": app_, "text": "보사노바 안목블렌드"}); assert "안목블렌드" in beans(c, web)          # 한쪽에서 저장하면 다른 쪽에도 있다
    c.delete(f"/api/shelf/{web}/{beans(c, web)['다크우드']['item']}"); assert "다크우드" not in beans(c, app_)
    assert len(c.get(f"/api/runs/{web}").json()) == 5                                                            # 실행 기록도 함께 합쳐진다
    assert c.post("/api/join", data={"key": pin, "shelf": shelf(c)}).status_code == 404                          # 번호는 한 번만 쓴다
    assert c.post("/api/join", data={"key": web.lower(), "shelf": shelf(c, "다크우드")}).json()["code"] == web        # 보관 코드로도 합친다
    assert c.post("/api/join", data={"key": web, "shelf": app_}).status_code == 400                              # 이미 같은 원두함

def test_link_pin_survives_when_both_sides_open_it(c):
    a, b = shelf(c), shelf(c); pin = c.post("/api/link", data={"shelf": a}).json()["pin"]; mine = c.post("/api/link", data={"shelf": b}).json()["pin"]
    c.post("/api/join", data={"key": pin, "shelf": b}); assert c.post("/api/join", data={"key": mine, "shelf": shelf(c)}).status_code == 404   # 합쳐진 쪽 번호는 끝난다
    again = c.post("/api/link", data={"shelf": a}).json()["pin"]; assert c.post("/api/link", data={"shelf": b}).json()["pin"] == again
    assert "이미 같은" in c.post("/api/join", data={"key": again, "shelf": b}).json()["detail"]

def test_save_while_linking_and_late_delete(c):
    from server.tools import store
    a, b = shelf(c, "다크우드"), shelf(c); card = c.get(f"/api/shelf/{a}").json()[0]["card"]; store().join(a, b)
    assert store().save(b, card)["existing"] and store().log(shelf=b, brain="rules", kind="이름", result="saved", ms=1, tools=1, steps=[]) is None and len(c.get(f"/api/runs/{a}").json()) == 2
    i = c.get(f"/api/shelf/{a}").json()[0]["item"]
    assert not c.delete(f"/api/shelf/{a}/{i}", params={"bean": "다른-원두"}).json()["removed"] and c.delete(f"/api/shelf/{a}/{i}", params={"bean": card["id"]}).json()["removed"]

def test_many_requests_at_once(c):
    from concurrent.futures import ThreadPoolExecutor
    import server.app as web
    from server.tools import store
    card = c.get(f"/api/shelf/{shelf(c, '다크우드')}").json()[0]["card"]
    def one(n): s = store().new_shelf(); store().save(s, card | {"id": f"x{n}"}); return [i["card"]["id"] for i in store().list(s)] == [f"x{n}"]
    with ThreadPoolExecutor(8) as p: assert all(p.map(one, range(300)))

def test_link_guess_limit_and_private_log(c):
    clear = lambda: store().db.execute("delete from miss")
    clear(); mine = shelf(c, "다크우드"); pin = c.post("/api/link", data={"shelf": mine}).json()["pin"]; bad = f"{(int(pin) + 1) % 10**6:06}"; other = shelf(c)
    assert c.get(f"/api/runs/{other}").json() == []                                                              # 남의 실행 기록은 보이지 않는다
    assert [c.post("/api/join", data={"key": bad, "shelf": other}).status_code for _ in range(11)] == [404] * 10 + [429]
    assert c.post("/api/join", data={"key": pin, "shelf": other}).status_code == 429; clear()
    store().db.execute("update pin set ends=1 where pin=?", (pin,)); assert c.post("/api/join", data={"key": pin, "shelf": other}).status_code == 404; clear()   # 10분이 지난 번호

def test_suggest_prefix(c): assert len(c.get("/api/suggest", params={"q": "에티오"}).json()) == 5

def test_daily_ai_limit(c, monkeypatch):
    """공개한 서버에서 하루 횟수를 넘으면 AI를 부르지 않는다."""
    from server import app as web
    monkeypatch.setattr(web, "connect", lambda: "AI"); monkeypatch.delenv("AI_DAILY", raising=False); assert web.ai() == "AI"
    code = store().new_shelf(); before = store().asked()
    store().log(shelf=code, brain="gemini", kind="사진", result="saved", ms=1, tools=1, tokens_in=5, steps=[]); assert store().asked() == before + 1
    monkeypatch.setenv("AI_DAILY", str(before + 1)); assert web.ai() is None
    monkeypatch.setenv("AI_DAILY", str(before + 2)); assert web.ai() == "AI"

def test_photo_without_ai_or_ocr(c, monkeypatch):
    """배포한 서버처럼 글자 인식이 없고 AI도 안 되면, 오류 대신 이름을 입력하라고 한다."""
    import io
    from PIL import Image
    from server import app as web, vision
    monkeypatch.setattr(web, "connect", lambda: None); monkeypatch.setattr(vision, "has_ocr", lambda: False); b = io.BytesIO(); Image.new("RGB", (40, 40)).save(b, "JPEG")
    r = last(c.post("/api/find", data={"shelf": store().new_shelf()}, files={"image": ("a.jpg", b.getvalue(), "image/jpeg")})); assert r["type"] == "none" and "이름을 입력" in r["text"]


def test_embedded_page_can_call_api(c):
    """발표자료의 격리된 틀(출처가 null)에서도 화면 파일과 API를 받을 수 있다. 쿠키는 허용하지 않는다."""
    for r in (c.get("/api/status", headers={"Origin": "null"}), c.post("/api/shelf", headers={"Origin": "null"})):
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "*" and "access-control-allow-credentials" not in r.headers


def test_newest_tells_what_to_fetch(c, tmp_path, monkeypatch):
    """앱은 여기서 받은 값과 다르면 화면을 바꾸지 않는다. APK를 넣지 않은 서버도 화면 업데이트는 된다."""
    import hashlib, server.app as a
    (tmp_path / "assets").mkdir(); (tmp_path / "index.html").write_text('<script src="/assets/index-Ab_1-x.js"></script>'); (tmp_path / "assets" / "index-Ab_1-x.js").write_text("1"); (tmp_path / "assets" / "f.woff").write_text("2")
    monkeypatch.setattr(a, "WEB", tmp_path); n = c.get("/api/app").json()
    assert n["web"] == "index-Ab_1-x.js" and n["apk"] is None and set(n["files"]) == {"index.html", "assets/index-Ab_1-x.js"}
    assert n["files"]["assets/index-Ab_1-x.js"] == hashlib.sha256(b"1").hexdigest()
    (tmp_path / "app").mkdir(); (tmp_path / "app" / "latest.json").write_text('{"code": 3, "name": "x"}'); assert c.get("/api/app").json()["apk"]["code"] == 3
