"""다음에 무엇을 신경 쓸지(web/src/coach.ts). 물 빠짐, 맛, 지난 기록으로 규칙이 정하고, 사진은 조언만 더한다."""
import json, shutil, subprocess
from conftest import screen
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent; WEB = ROOT / "web"
RUN = """
import { createServer } from "vite"; import fs from "node:fs";
const box = {}; globalThis.localStorage = { getItem: (k) => box[k] ?? null, setItem: (k, v) => { box[k] = v; }, removeItem: (k) => { delete box[k]; } }; globalThis.window ??= globalThis; globalThis.location ??= { search: "", hash: "", pathname: "/", href: "http://x/" }; globalThis.document ??= { addEventListener() {}, documentElement: { style: {} }, querySelector: () => null };
const v = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } }), C = await v.ssrLoadModule("/src/coach.ts");
const R = { method: "filter", tool: "하리오 V60", dose_g: 15, water_g: 250, temp_c: [92, 92], time_s: [150, 180], grind: "코만단테 24클릭", steps: [], style: null, yield_g: null, mode: "timed" }, out = {};
const b = (word, flow, look) => ({ at: 1, tool: R.tool, word, log: flow || look ? { at: 1, tool: R.tool, flow, look } : undefined });
out.pace = [119, 120, 150, 210, 211].map((s) => C.paced(R, s) ?? null).concat(C.paced({ ...R, time_s: null }, 100) ?? null, C.paced(R, null) ?? null);
out.drains = ["하리오 V60", "클레버", "프렌치프레스", "모카포트", "에어로프레스"].map((tool) => C.drains({ ...R, tool }));
out.plan = {}; for (const w of ["good", "sour", "bitter", undefined]) for (const f of ["fast", "ok", "slow", undefined]) out.plan[`${w ?? "-"} ${f ?? "-"}`] = [C.plan(b(w, f)), C.next(b(w, f), R)];
out.mud = C.plan(b("sour", undefined, { surface: "mud" }));
out.signs = { mud: C.signs(b(undefined, undefined, { surface: "mud" })), crater: C.signs(b("sour", undefined, { shape: "crater" })), good: C.signs(b("good", undefined, { shape: "crater", surface: "mud" })), none: C.signs(b("sour", undefined, { shape: "flat", surface: "grain", wall: "little" })) };
out.sees = [{ surface: "mud", shape: "crater" }, { shape: "flat" }, { dust: "few" }, {}].map(C.sees);
const item = (id, xs) => ({ item: id, card: { bean: {}, recipes: [R] }, tastes: xs.filter((x) => x.w).map((x) => ({ at: x.at, word: x.w, tool: x.tool ?? R.tool })), logs: xs.map((x) => ({ at: x.at, tool: x.tool ?? R.tool, clicks: x.c && [x.c, x.c], grinder: x.g, flow: x.f })) }), me = { grinder: "c40", tools: [] };
const g = (xs, others = [], gear = me) => { const i = item(1, xs.map((x, n) => ({ at: n + 1, g: "c40", ...x }))); return C.best([i, ...others], i, R, gear); };
out.best = { none: g([]), one: g([{ c: 22, w: "bitter" }]), between: g([{ c: 22, w: "bitter" }, { c: 30, w: "sour" }]), crossed: g([{ c: 30, w: "bitter" }, { c: 22, w: "sour" }]), good: g([{ c: 22, w: "bitter" }, { c: 26, w: "good" }, { c: 28, w: "good" }]), flow: g([{ c: 20, f: "slow" }, { c: 28, f: "fast" }]),
  odd: g([{ c: 22, w: "sour", f: "slow" }, { c: 30, w: "sour" }]), grinder: g([{ c: 26, w: "good" }], [], { grinder: "jx", tools: [] }), tool: g([{ c: 26, w: "good", tool: "케멕스" }]), ice: g([{ c: 26, w: "good", tool: "하리오 V60 (아이스)" }]),
  others: g([], [2, 3, 4].map((n) => item(n, [{ at: 9, c: 20 + n, w: "good", g: "c40" }]))), few: g([], [2, 3].map((n) => item(n, [{ at: 9, c: 20 + n, w: "good", g: "c40" }]))) };
out.ground = [C.ground(R) ?? null, C.ground({ ...R, grind: "코만단테 20~28클릭" }) ?? null, C.ground({ ...R, grind: "중간 굵기" }) ?? null];
fs.writeFileSync(process.argv[2], JSON.stringify(out)); await v.close(); process.exit(0);
"""
@pytest.fixture(scope="module")
def o(tmp_path_factory):
    if not shutil.which("node") or not (WEB / "node_modules" / "vite").exists(): pytest.skip("web에서 npm install을 먼저 해야 한다")
    d = tmp_path_factory.mktemp("coach"); js = WEB / "node_modules" / ".coach-test.mjs"; js.write_text(screen() + RUN, encoding="utf-8")
    try: r = subprocess.run(["node", str(js), str(d / "o.json")], cwd=WEB, capture_output=True, text=True, encoding="utf-8", timeout=60); assert r.returncode == 0, r.stderr[-1500:]
    finally: js.unlink(missing_ok=True)
    return json.loads((d / "o.json").read_text(encoding="utf-8"))

def test_pace_needs_a_published_time(o): assert o["pace"] == ["fast", "ok", "ok", "ok", "slow", None, None]
def test_only_tools_that_drain_are_asked(o): assert o["drains"] == [True, True, False, False, False]
def test_one_thing_at_a_time_and_never_against_the_flow(o):
    p = o["plan"]; assert all(p[f"good {f}"][0] is None for f in ("fast", "ok", "slow", "-")) and p["- ok"][0] is None and p["- -"] == [None, ""]
    assert p["sour slow"][0]["only"] == p["bitter fast"][0]["only"] == o["mud"]["only"] == "rest" and "분쇄도는 그대로" in p["sour slow"][1] and "분쇄도는 그대로" in p["bitter fast"][1]   # 느린데 신맛이면 더 곱게 갈수록 막힌다
    assert "곱게" in p["sour fast"][1] and "굵게" in p["bitter slow"][1] and "굵게" in p["- slow"][1] and "곱게" in p["- fast"][1]
def test_a_photo_only_adds_advice_with_its_source(o):
    s = o["signs"]; assert len(s["mud"]) == len(s["crater"]) == 1 and "안내)" in s["crater"][0] and s["good"] == s["none"] == []
    assert "진흙" in o["sees"][0] and "파였" in o["sees"][0] and "평평" in o["sees"][1] and "고운 가루" in o["sees"][2] and "알 수 있는 것이 없습니다" in o["sees"][3]
def test_my_grind_comes_only_from_my_own_brews(o):
    b = o["best"]; assert b["none"] is b["one"] is b["crossed"] is b["odd"] is b["grinder"] is b["tool"] is b["ice"] is b["few"] is None
    assert (b["between"]["clicks"], b["between"]["how"]) == (26, "between") and (b["good"]["clicks"], b["good"]["how"]) == (27, "good") and b["flow"]["clicks"] == 24 and (b["others"]["clicks"], b["others"]["how"]) == (23, "others")
def test_a_vague_grind_is_not_logged(o): assert o["ground"] == [[24, 24], None, None]
def test_every_sign_has_a_source():
    T = json.loads((ROOT / "data" / "tuning.json").read_text(encoding="utf-8")); assert set(T["signs"]) == {"crater", "slope", "wall", "mud", "dust"} and all(s["see"] and s["do"] and s["source"]["url"].startswith("https://") and s["source"]["quote"] for s in T["signs"].values())
