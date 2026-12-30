"""장비와 맛에 맞춘 조절. 무엇을 바꿀지만 AI가 고르고, 숫자는 화면(web/src/tune.ts, adapt.ts)이 자료대로 셈한다. 셈한 것은 모두 서버의 검산에 넣는다."""
import asyncio, json, re, shutil, subprocess
from conftest import screen
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from server import advise
from server.app import app
from server.check import check
from server.tools import card, index

ROOT = Path(__file__).resolve().parent.parent; WEB = ROOT / "web"; T = json.loads((ROOT / "data" / "tuning.json").read_text(encoding="utf-8")); M, G = advise.moves(), advise.gear()
BEAN = card(next(p for p in index().items if p["name_ko"] == "다크우드")); V60 = {"method": "filter", "tool": "하리오 V60", "dose_g": 18, "water_g": 280, "temp_c": [93, 93], "time_s": [150, 150], "grind": "코만단테 24클릭", "steps": [{"t": 0, "to_g": 40, "label": "뜸 들이기"}, {"t": 30, "to_g": 280, "label": "붓기"}]}
SOUR = ["sour-grind", "sour-temp"]

class AI:
    brain = "gemini"
    def __init__(self, **a): self.a, self.saw = a, None
    async def ask(self, msgs, form, **k):
        self.saw = msgs[1]["content"]
        if "error" in self.a: raise RuntimeError("끊김")
        return NS(parsed=form(**self.a)), (10, 5)
def go(ai=None, can=SOUR, tool=None, r=V60, tastes=(), **k): return asyncio.run(advise.tune(ai, BEAN, r, list(can), tool, list(tastes), **k))


def test_every_amount_has_a_source():
    for m in M.values(): assert m["source"] and all(s["url"].startswith("https://") and s["quote"] and s["label"] for s in m["source"]) and m["group"] in ("taste", "bean") and m["kind"] in ("grind", "temp", "yield", "bloom")
    assert all(t in G and a <= b for t, (a, b) in T["tools"].items()) and T["tools"]["v60"] == [0, 0] and all(p["source"]["quote"] for p in T["papers"])

def test_ai_only_chooses_from_what_is_allowed():
    r = go(AI(way=None, moves=["sour-temp"])); assert r["ai"] and r["moves"] == ["sour-temp"] and r["way"] is None
    r = go(AI(way="v60-1", moves=["bitter-temp", "지어낸 것"])); assert r["moves"] == ["sour-grind"] and r["way"] is None and not r["ai"]   # 쓸 수 없는 것을 고르면 규칙으로
    r = go(AI(way=None, moves=SOUR)); assert len(r["moves"]) == 1 and not r["ai"]   # 맛에서는 하나만 바꾼다
    assert go(AI(error=1))["moves"] == go()["moves"] == ["sour-grind"] and go(can=[])["moves"] == []

def test_the_same_change_is_not_repeated_first(): assert go(did=["sour-grind"])["moves"] == ["sour-temp"] and go(did=["sour-temp"])["moves"] == ["sour-grind"]
def test_taste_and_bean_do_not_both_move_the_grind(): assert go(can=["decaf-grind", *SOUR])["moves"] == ["sour-grind"] and go(can=["fresh-bloom", *SOUR])["moves"] == ["sour-grind", "fresh-bloom"]

def test_another_kind_of_tool_follows_a_published_recipe():
    for t in ("aero", "press", "siphon", "switch", "clever", "pulsar", "moka", "cezve"):
        r = go(can=[], tool=t); assert t in next(m for m in advise.methods() if m["id"] == r["way"]["id"])["gear"] and r["way"]["source"]["url"].startswith("https://"), t
    ids = [m["id"] for m in advise.options(["aero"])]; r = go(AI(way=ids[-1], moves=[]), can=[], tool="aero"); assert r["ai"] and r["way"]["id"] == ids[-1]
    assert not go(AI(way="지어낸-1", moves=[]), can=[], tool="aero")["ai"] and go(can=[], tool="esp")["way"] is None and go(can=[], tool="없는 도구")["way"] is None

def test_the_reason_is_always_true():
    """까닭은 AI의 말이 아니라 실제로 견준 것이다. 온도가 먼 레시피를 골라 놓고 가깝다고 하지 않는다."""
    hot = go(r=V60 | {"temp_c": [97, 97]})["why"]; assert "이미 높은" in hot and "이미" not in go()["why"] and "지난번에 분쇄도를" in go(did=["sour-grind"])["why"] and "이미 낮은" in go(can=["bitter-grind", "bitter-temp"], r=V60 | {"temp_c": [86, 88]})["why"] and go(can=["fresh-bloom"])["why"] is None
    assert go()["why"] == go(can=["fresh-bloom", *SOUR])["why"] == "맛에 맞춰서는 분쇄도 하나만 바꿨습니다."   # 뜸도 함께 바꿨는데 하나만 바꿨다고 하지 않는다
    for m in advise.options(["aero"]) + advise.options(["press"]):
        for t in (85, 90, 96):
            w = go(AI(way=m["id"], moves=[]), can=[], tool=m["gear"][0], r=V60 | {"temp_c": [t, t]}, dose=15); m, w = next(x for x in advise.methods() if x["id"] == w["way"]["id"]), w["why"]; far = not m["temp_c"] or abs(sum(m["temp_c"]) / 2 - t) > 2
            assert ("물 온도와 가깝고" in w) == (not far), m["id"]; assert ("한 번에 쓰는 원두 양에" in w) == (abs(m["dose_g"] - 15) <= 2)

def test_tools_say_whether_a_recipe_can_be_found():
    for i, g in G.items(): assert g["has"] == bool([m for m in advise.options([i])]), i   # 화면은 이것을 보고 단추를 낸다

def test_tune_api():
    with TestClient(app, base_url="http://127.0.0.1:8100") as c:
        s = c.post("/api/shelf").json()["code"]; last = json.loads(c.post("/api/find", data={"shelf": s, "text": "다크우드"}).text.strip().split("\n\n")[-1][6:]); b = last["card"]["id"]; me = V60 | {"base": "하리오 V60|", "at": 5, "own": True}
        ask = lambda **d: c.post("/api/tune", data={"shelf": s, "bean": b, "recipe": json.dumps(me), "can": json.dumps(SOUR)} | d)
        r = ask(); assert r.status_code == 200 and "tokens" not in r.json() and len(r.json()["moves"]) == 1
        assert ask(bean="kr-없음").status_code == 404 and ask(recipe="{}").status_code == 422 and ask(can="망가짐").status_code == 422 and ask(tool="없는것").status_code == 422
        put = c.post(f"/api/shelf/{s}/mine", data={"bean": b, "recipes": json.dumps([me | {"clicks": [22, 22], "did": ["sour-grind"]}, me | {"base": "다른 것"}])}).json()["recipes"]; assert put[0]["clicks"] == [22, 22] and put[0]["did"] == ["sour-grind"] and "clicks" not in put[1] and "did" not in put[1]


RUN = """
import { createServer } from "vite"; import fs from "node:fs";
const box = {}; globalThis.localStorage = { getItem: (k) => box[k] ?? null, setItem: (k, v) => { box[k] = v; }, removeItem: (k) => { delete box[k]; } }; globalThis.window ??= globalThis; globalThis.location ??= { search: "", hash: "", pathname: "/", href: "http://x/" }; globalThis.document ??= { addEventListener() {}, documentElement: { style: {} }, querySelector: () => null };
const v = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } }), { follow, regrind } = await v.ssrLoadModule("/src/adapt.ts"), { tune, moves, plain, pending } = await v.ssrLoadModule("/src/tune.ts"), { start } = await v.ssrLoadModule("/src/mine.ts"), { TOOLS } = await v.ssrLoadModule("/src/gear.ts"), { toolName } = await v.ssrLoadModule("/src/format.ts"), { inMine } = await v.ssrLoadModule("/src/grind.ts");
const { cards, ways, ids, one } = JSON.parse(fs.readFileSync(process.argv[2])), out = { moves: [], ways: [], loop: [], grind: {} }, me = { grinder: "jx", tools: [], dose: 15 };
for (const c of cards) for (const r of c.recipes) { if (r.mode === "source") continue; for (const id of ids) { const x = start(r, c.recipes), y = tune(x, [id], me); if (y) out.moves.push({ id, was: x, r: y.r, said: y.said }); } }
const bases = cards.flatMap((c) => c.recipes.filter((r) => r.method === "filter" && r.mode !== "source" && r.dose_g).map((r) => [c, r])).filter((_, i) => i % 40 === 0);
for (const [c, r] of bases) for (const [id, m] of ways) for (const g of [me, { grinder: null, tools: [] }]) { const f = follow(r, c.recipes, g, id, m); if (f) out.ways.push({ id, way: m.id, was: r, gear: g.grinder, r: f.r, said: f.said }); }
// 시었다고 남길 때마다 이어서 조절하고, 그때마다 새로 내려야 다시 조절한다
let item = { card: { bean: {}, recipes: [one] }, tastes: [] }, r = one, at = 1000;
for (let i = 0; i < 6; i++) { const before = pending(item, r); item = { ...item, tastes: [{ at: ++at, word: "sour", tool: toolName(r, item.card.recipes) }, ...item.tastes] }; const x = start(r, item.card.recipes), can = moves(item, r, x), y = tune(x, plain(can, r.did), { grinder: null, tools: [] }); out.loop.push({ before, can, r: y?.r }); if (!y) break; r = { ...y.r, at: ++at }; item.card.recipes = [r, one]; }
const at15 = (g, x = one) => regrind(one, { ...x }, { grinder: null, tools: [], ...g }, g.to ?? null, one.dose_g)[0].grind;
out.grind = { same: at15({}), wave: at15({ to: "wave" }), more: at15({}, { ...one, dose_g: 28 }), little: at15({}, { ...one, dose_g: 19 }), fast: at15({ paper: "fast", tools: ["v60"] }), mine: at15({ grinder: "c40red", paper: "quick", tools: ["v60"] }), hidden: at15({ paper: "fast" }) };
const low = { ...one, dose_g: 30, grind: "코만단테 19~20클릭" }, last = { ...low, grind: "코만단테 14클릭" }, to18 = { grinder: null, tools: ["v60"], paper: "fast" }, far = (r) => { const [y, why] = regrind(r, { ...r, dose_g: 18 }, to18, null, 30); return [y.grind, why]; };
out.low = [far(low), far(last)];
const mine = { ...start(one, [one]), at: 50, clicks: [22, 22], grind: "원지프레소 J, JX 1.9~2.4바퀴" }, sour = (recipes) => ({ card: { bean: {}, recipes }, tastes: [{ at: 20, word: "sour", tool: toolName(one, [one]) }] });
out.again = { before: pending(sour([one]), one)?.word ?? null, after: pending(sour([mine, one]), one), own: moves(sour([mine, one]), one, start(one, [mine, one])) };
const see = (id, grind = mine.grind, clicks = mine.clicks) => inMine({ ...mine, grind, clicks }, id), brief = (m) => m && [m.kind, m.set];
out.seen = { jx: see("jx"), c40: brief(see("c40")), red: brief(see("c40red")), ku: brief(see("ku")), old: see("jx", "원지프레소 JX 2.1~2.6바퀴", undefined), je: brief(see("je", "원지프레소 JE 플러스 5.4~6.6바퀴", undefined)), red2: brief(see("c40", "코만단테 C40 레드 클릭스 44클릭")) };
fs.writeFileSync(process.argv[3], JSON.stringify(out)); await v.close(); process.exit(0);
"""
@pytest.fixture(scope="module")
def made(tmp_path_factory):
    if not shutil.which("node") or not (WEB / "node_modules" / "vite").exists(): pytest.skip("web에서 npm install을 먼저 해야 한다")
    d = tmp_path_factory.mktemp("tune"); js = WEB / "node_modules" / ".tune-test.mjs"; js.write_text(screen() + RUN, encoding="utf-8")
    ways = [[t, advise.give(m)] for t, g in G.items() if g["shape"] in ("own", "bypass") or t in ("switch", "clever") for m in advise.options([t])]
    (d / "in.json").write_text(json.dumps({"cards": [card(p) for p in index().items], "ways": ways, "ids": list(M), "one": V60 | {"style": None, "yield_g": None, "ratio": None, "scope": "bean", "shared_by": 1, "mode": "timed", "evidence": ""}}, ensure_ascii=False), encoding="utf-8")
    try: r = subprocess.run(["node", str(js), str(d / "in.json"), str(d / "out.json")], cwd=WEB, capture_output=True, text=True, encoding="utf-8", timeout=100); assert r.returncode == 0, r.stderr[-1500:]
    finally: js.unlink(missing_ok=True)
    return json.loads((d / "out.json").read_text(encoding="utf-8"))

def test_every_move_on_every_recipe_passes_the_check(made):
    assert len(made["moves"]) > 8000 and {x["id"] for x in made["moves"]} == set(M)
    assert not [(x["id"], x["was"], x["r"]) for x in made["moves"] if not check(x["r"])["ok"]][:2]

def test_a_move_changes_only_what_it_says(made):
    part = {"grind": {"grind", "clicks"}, "temp": {"temp_c"}, "yield": {"yield_g"}, "bloom": {"steps", "time_s", "note"}}
    for x in made["moves"]: assert {k for k in x["r"] if x["r"][k] != x["was"].get(k)} - {"did"} <= part[M[x["id"]]["kind"]] and x["r"]["did"][-1] == x["id"] and len(x["said"]) == 1
    for x in made["moves"]:
        if M[x["id"]]["kind"] == "temp": d = [b - a for a, b in zip(x["was"]["temp_c"], x["r"]["temp_c"])]; assert all(0 <= v * (1 if M[x["id"]]["v"] > 0 else -1) <= 2 for v in d) and any(d)
        if M[x["id"]]["kind"] == "bloom": assert x["r"]["steps"][1]["t"] == 45 and all(b["to_g"] == a["to_g"] for a, b in zip(x["was"]["steps"], x["r"]["steps"]))

def test_followed_recipes_pass_the_check_and_name_their_source(made):
    assert len(made["ways"]) > 3000 and len({x["id"] for x in made["ways"]}) >= 15 and not [(x["way"], x["was"], x["r"]) for x in made["ways"] if not check(x["r"])["ok"]][:2]
    for x in made["ways"]: assert x["r"]["source"]["url"].startswith("https://") and x["said"] and "id" not in x["r"] and re.search(G[x["id"]]["re"], x["r"]["tool"]) and ("원두를" in " ".join(x["said"]) if x["r"]["dose_g"] != next(m for m in advise.methods() if m["id"] == x["way"])["dose_g"] else True)
    keep = [x for x in made["ways"] if "원두와 물의 비율" in " ".join(x["said"])]; assert keep
    for x in keep: assert abs(x["r"]["water_g"] / x["r"]["dose_g"] - ((x["was"]["steps"] or [{}])[-1].get("to_g") or x["was"]["water_g"]) / x["was"]["dose_g"]) < 0.1

def test_tool_names_take_the_right_particle(made):
    for x in made["ways"]: n = G[x["id"]]["name"]; c = ord(n[-1]) - 0xAC00; assert x["said"][0].startswith(n + ("은 " if 0 <= c < 11172 and c % 28 else "는 ")), x["said"][0]

def test_tuning_continues_and_takes_turns(made):
    L = [x for x in made["loop"] if x.get("r")]; assert [x["r"]["did"][-1] for x in L[:4]] == ["sour-grind", "sour-temp"] * 2 and not any(x["before"] for x in made["loop"])   # 이미 반영한 맛은 다시 더하지 않는다
    assert L[0]["r"]["grind"] == "코만단테 22클릭" and L[2]["r"]["grind"] == "코만단테 20클릭" and L[1]["r"]["temp_c"] == [95, 95] and L[3]["r"]["temp_c"] == [97, 97]
def test_grind_follows_tool_dose_and_paper(made): assert made["grind"] == {"same": "코만단테 24클릭", "wave": "코만단테 26~29클릭", "more": "코만단테 29클릭", "little": "코만단테 24클릭", "fast": "코만단테 19클릭", "mine": "코만단테 C40 레드 클릭스 44클릭", "hidden": "코만단테 24클릭"}   # 종이를 고를 도구가 없으면 숨은 종이 설정은 쓰지 않는다


def test_grind_stops_before_espresso(made):
    """원두 양과 종이를 함께 맞춰도 드리퍼의 분쇄도가 에스프레소(7~13클릭)까지 곱아지지 않고, 멈췄으면 그렇다고 말한다."""
    (a, why), (b, stay) = made["low"]; assert a == "코만단테 14~15클릭" and "멈췄습니다" in why and b == "코만단테 14클릭" and "그대로" in stay
    assert min(int(m[1]) for p in index().items for r in card(p)["recipes"] if r["method"] == "filter" and (m := re.search(r"코만단테(?: C40| MK\d)? (?:약 )?(\d+)(?:~\d+)?클릭", r["grind"] or ""))) >= 14

def test_a_tuned_recipe_is_not_replaced_from_the_roasters(made): assert made["again"] == {"before": "sour", "after": None, "own": []}
def test_a_tuned_grind_follows_to_another_grinder(made):
    x = made["seen"]; assert x["jx"] is None and x["old"] is None and x["c40"] == x["red2"] == ["same", "22클릭"] and x["red"] == ["near", "44클릭"] and x["ku"][0] == "near" and x["je"][0] == "maker"
def test_a_longer_bloom_moves_the_times_in_the_note(made):
    x = [m for m in made["moves"] if m["id"] == "fresh-bloom" and "2분 30초 안에" in (m["was"].get("note") or "")]; assert x and all(f"2분 {30 + 45 - m['was']['steps'][1]['t']}초 안에" in m["r"]["note"] for m in x)


def test_every_data_file_the_server_reads_is_deployed():
    """서버가 읽는 자료가 배포 목록에서 빠지면 PC에서만 되고 배포한 곳에서는 멈춘다."""
    used = {n for p in (ROOT / "server").glob("*.py") for n in re.findall(r"[\w-]+\.json", p.read_text(encoding="utf-8")) if (ROOT / "data" / n).exists()}; sent = (ROOT / ".vercelignore").read_text(encoding="utf-8").splitlines()
    assert "tuning.json" in used and not [n for n in sorted(used) if f"!/data/{n}" not in sent]
