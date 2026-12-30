"""내 장비 레시피 추천. 숫자는 자료에서만 오고, AI는 후보 가운데 고르기만 한다."""
import asyncio, json, re, shutil, subprocess
from conftest import screen
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from server import advise
from server.app import app
from server.check import check
from server.tools import card, index, store

@pytest.fixture(scope="module")
def c():
    with TestClient(app, base_url="http://127.0.0.1:8100") as x: yield x

M, G = advise.methods(), advise.gear(); BEAN = card(next(p for p in index().items if p["name_ko"] == "다크우드")); READ = {"several_bags": False, "roaster": "Zzyzx", "product": "Qwopp", "raw": "Zzyzx Qwopp"}
class AI:
    """정해 둔 답을 하는 가짜 AI."""
    brain = "gemini"
    def __init__(self, **a): self.a, self.saw = a, None
    async def ask(self, msgs, form, **k):
        self.saw = msgs[1]["content"]
        if "error" in self.a: raise RuntimeError("끊김")
        return NS(parsed=form(**self.a)), (10, 5)
def go(ai=None, tools=("v60",), b=BEAN, tastes=(), **k): return asyncio.run(advise.advise(ai, b, list(tools), list(tastes), **k))

def test_methods_are_checked_and_sourced():
    assert len(M) > 100 and len({m["id"] for m in M}) == len(M) == len(json.loads(Path("data/methods.json").read_text(encoding="utf-8")))
    for m in M: assert check(m)["ok"] and m["url"].startswith("https://") and m["by"] and m["dose_g"] and m["water_g"] and all(g in G and re.search(G[g]["re"], m["tool"]) for g in m["gear"]), m["id"]
    for m in M: assert not re.search(r"[぀-ヿ一-鿿]", f"{m['grind']}{m['note']}{m['steps']}"), m["id"]

def test_every_gear_has_a_name_and_shape():
    assert len(G) > 50 and all(g["shape"] in ("cone", "flat", "trap", "bypass", "own") and re.compile(g["re"]) for g in G.values()) and len({g["name"] for g in G.values()}) == len(G)

def test_rules_pick_from_my_gear_only():
    r = go(); m = next(m for m in M if m["id"] == r["recipe"]["id"]); assert not r["ai"] and m["gear"] == ["v60"] and r["why"] and all(r["recipe"][k] == m[k] for k in ("dose_g", "water_g", "temp_c", "time_s", "steps", "grind")) and r["recipe"]["source"] == {"label": m["by"], "url": m["url"]}
    assert go(tools=["esp"]) is None and go(tools=["없는 도구"]) is None and go(tools=[]) is None

def test_ai_only_chooses():
    ids = [m["id"] for m in advise.options(["v60"])]; first = go()["recipe"]["id"]; other = next(m["id"] for m in sorted(advise.options(["v60"]), key=lambda m: advise.score(m, advise.want(BEAN), []))[1:3])
    a = AI(id=other, reason="로스터가 적은 방법과 가깝습니다."); r = go(a); assert r["ai"] and r["recipe"]["id"] == other and r["why"].startswith("로스터가 적은") and BEAN["bean"]["name_ko"] in a.saw
    r = go(AI(id="지어낸-1", reason="좋습니다")); assert not r["ai"] and r["recipe"]["id"] == first in ids   # 후보에 없는 것
    r = go(AI(id=other, reason="물 온도를 77.7도로 낮추세요.")); assert not r["ai"] and r["recipe"]["id"] == other and "77.7" not in r["why"]   # 자료에 없는 숫자
    assert go(AI(id=other, reason="다른 후보보다 가깝습니다."))["recipe"]["id"] == other and "후보" not in go(AI(id=other, reason="다른 후보보다 가깝습니다."))["why"]
    r = go(AI(id=other, reason="https://evil.example 를 보세요")); assert "evil" not in r["why"]
    r = go(AI(error=1)); assert not r["ai"] and r["recipe"]["id"] == first

def test_a_false_likeness_is_not_shown():
    """숫자가 없어도 틀린 말이 있다. 로스터의 온도와 먼 레시피를 가깝다고 하면 규칙이 쓴 까닭으로 바꾼다."""
    w = advise.want(BEAN); far = next(m for m in sorted(advise.options(["v60"]), key=lambda m: advise.score(m, w, []))[:12] if not m["temp_c"] or abs(sum(m["temp_c"]) / 2 - w["temp"]) > 2)
    r = go(AI(id=far["id"], reason="로스터가 적은 물 온도와 가까운 레시피입니다.")); assert r["recipe"]["id"] == far["id"] and not r["ai"] and "물 온도" not in r["why"].split("가장 가까운")[0]

def test_taste_moves_the_temperature():
    w = advise.want(BEAN); t = lambda word: advise.score({"kind": "maker", "steps": [1], "dose_g": 18, "water_g": 280, "temp_c": [98, 98]}, w, [{"word": word}] if word else []); assert t("sour") < t(None) < t("bitter")

def test_gear_without_recipes_borrows_the_same_shape():
    none = next(g for g in G.values() if g["shape"] == "flat" and not any(g["id"] in m["gear"] for m in M)); r = go(tools=[none["id"]]); g = G[next(m for m in M if m["id"] == r["recipe"]["id"])["gear"][0]]; assert g["shape"] == "flat" and none["name"] in r["why"] and "찾지 못해" in r["why"]
    own = next((g for g in G.values() if g["shape"] == "own" and not any(g["id"] in m["gear"] for m in M)), None); assert own and go(tools=[own["id"]]) is None

def test_asking_again_gives_another_until_none_is_left():
    seen = []
    while r := go(tools=["april"], skip=seen): assert r["recipe"]["id"] not in seen; seen.append(r["recipe"]["id"])
    assert len(seen) == len(advise.options(["april"])) and r is None

def test_advice_api(c):
    s = c.post("/api/shelf").json()["code"]; last = lambda r: json.loads(r.text.strip().split("\n\n")[-1][6:]); i = last(c.post("/api/find", data={"shelf": s, "text": "다크우드"})); ask = lambda **d: c.post("/api/advise", data={"shelf": s} | d)
    r = ask(bean=i["card"]["id"], gear='["v60"]'); assert r.status_code == 200 and "tokens" not in r.json(); x = r.json()["recipe"]; id_ = x.pop("id")
    mine = x | {"own": True, "base": f"method|{id_}", "at": 5, "why": r.json()["why"]}; put = lambda m: c.post(f"/api/shelf/{s}/mine", data={"bean": i["card"]["id"], "recipes": json.dumps([m])}).json()["recipes"][0]
    assert put(mine)["source"] == x["source"] and put(mine)["why"] and "source" not in put(mine | {"source": {"label": "가짜", "url": "https://evil.example"}})   # 자료에 있는 주소만 남는다
    assert ask(bean="kr-없음", gear='["v60"]').status_code == 404 and ask(bean=i["card"]["id"], gear="망가짐").status_code == 422 and ask(bean=i["card"]["id"], gear='["esp"]').status_code == 404
    n = ask(name="처음 보는 원두", gear='["wave"]', before=json.dumps(READ)).json(); it = next(y for y in c.get(f"/api/shelf/{s}").json() if y["item"] == n["item"]); assert it["card"]["bean"]["name_ko"] == "처음 보는 원두" and it["card"]["recipes"][0]["source"]["url"].startswith("https://") and it["card"]["recipes"][0]["why"]
    assert ask(gear='["wave"]', before=json.dumps(READ)).json()["item"] != n["item"]

RUN = """
import { createServer } from "vite"; import fs from "node:fs";
const v = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } }), { dose, wrong } = await v.ssrLoadModule("/src/mine.ts");
const out = []; for (const m of JSON.parse(fs.readFileSync("../data/methods.json"))) for (const g of [12, 15, 18, 20, 25, 30]) { const r = dose(m, g, true, m); if (!wrong(r)) out.push({ id: m.id, was: m, r }); }
fs.writeFileSync(process.argv[2], JSON.stringify(out)); await v.close(); process.exit(0);
"""
def test_my_dose_scales_every_method(tmp_path):
    """원두 양을 정해 둔 사람에게는 화면이 물과 붓는 양을 같은 비율로 바꿔 준다."""
    web = Path("web").resolve(); js = web / "node_modules" / ".advise-test.mjs"
    if not shutil.which("node") or not (web / "node_modules" / "vite").exists(): pytest.skip("web에서 npm install을 먼저 해야 한다")
    js.write_text(screen() + RUN, encoding="utf-8")
    try: r = subprocess.run(["node", str(js), str(tmp_path / "o.json")], cwd=web, capture_output=True, text=True, encoding="utf-8", timeout=60); assert r.returncode == 0, r.stderr[-1500:]
    finally: js.unlink(missing_ok=True)
    out = json.loads((tmp_path / "o.json").read_text(encoding="utf-8")); assert len(out) > 800
    for x in out:
        a, b = x["was"], x["r"]; k = b["dose_g"] / a["dose_g"]; assert check(b)["ok"] and abs(b["water_g"] / b["dose_g"] - a["water_g"] / a["dose_g"]) < 0.5, x["id"]
        for s, t in zip(a["steps"], b["steps"]):
            for n, m in zip(re.findall(r"(\d+)(?:g|ml)까지", s["label"]), re.findall(r"(\d+)(?:g|ml)까지", t["label"])): assert abs(int(n) * k - int(m)) <= 1
            assert re.findall(r"초당 \d+", s["label"]) == re.findall(r"초당 \d+", t["label"])   # 붓는 빠르기는 그대로
