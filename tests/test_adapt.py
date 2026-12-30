"""장비 맞춤(web/src/adapt.ts)을 실제 목록 전체로 돌려 서버의 검산(server/check.py)에 넣는다. web/node_modules가 있어야 한다."""
import json, shutil, subprocess
from conftest import screen
from pathlib import Path
import pytest
from server.check import check
from server.tools import card, index

ROOT = Path(__file__).resolve().parent.parent; WEB = ROOT / "web"; T = json.loads((ROOT / "data" / "tools.json").read_text(encoding="utf-8"))
RUN = """
import { createServer } from "vite"; import fs from "node:fs";
const box = {}; globalThis.localStorage = { getItem: (k) => box[k] ?? null, setItem: (k, v) => { box[k] = v; }, removeItem: (k) => { delete box[k]; } }; globalThis.window ??= globalThis; globalThis.location ??= { search: "", hash: "", pathname: "/", href: "http://x/" }; globalThis.document ??= { addEventListener() {}, documentElement: { style: {} } }; globalThis.addEventListener ??= () => {}; globalThis.matchMedia ??= () => ({ matches: false, addEventListener() {} });
const v = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } }), { fits } = await v.ssrLoadModule("/src/adapt.ts"), { TOOLS } = await v.ssrLoadModule("/src/gear.ts");
const cards = JSON.parse(fs.readFileSync(process.argv[2])), out = [], none = new Set(), all = TOOLS.map((t) => t.id);
for (const c of cards) for (const r of c.recipes) for (const g of [{ grinder: "c40", tools: all, dose: 15, basket: 18 }, { grinder: null, tools: ["wave", "press", "chemex"], dose: null, basket: null }]) for (const f of fits(r, c.recipes, g)) if (!f.r) none.add(f.to); else out.push({ id: c.id, was: r, gear: g.grinder, ...f });
fs.writeFileSync(process.argv[3], JSON.stringify(out)); await v.close(); process.exit(0);
"""

@pytest.fixture(scope="module")
def made(tmp_path_factory):
    if not shutil.which("node") or not (WEB / "node_modules" / "vite").exists(): pytest.skip("web에서 npm install을 먼저 해야 한다")
    d = tmp_path_factory.mktemp("adapt"); js = WEB / "node_modules" / ".adapt-test.mjs"; js.write_text(screen() + RUN, encoding="utf-8"); (d / "in.json").write_text(json.dumps([card(p) for p in index().items], ensure_ascii=False), encoding="utf-8")
    try: r = subprocess.run(["node", str(js), str(d / "in.json"), str(d / "out.json")], cwd=WEB, capture_output=True, text=True, encoding="utf-8", timeout=100); assert r.returncode == 0, r.stderr[-1500:]
    finally: js.unlink(missing_ok=True)
    return json.loads((d / "out.json").read_text(encoding="utf-8"))


def test_every_fitted_recipe_passes_the_same_check(made): assert len(made) > 10000 and not [(x["id"], x["label"], x["r"]) for x in made if not check(x["r"])["ok"]][:3]
def test_fitted_recipes_say_what_changed(made):
    for x in made:
        a, b, said = x["was"], x["r"], " ".join(x["said"])
        if a["dose_g"] != b["dose_g"]: assert "원두를" in said or "원두, 물, 시간을" in said
        if a["time_s"] != b["time_s"]: assert "시간" in said
        if a["temp_c"] != b["temp_c"]: assert b["temp_c"] is None and x["to"] == "moka"   # 온도를 지어내지 않는다
def test_pouring_tools_keep_the_roaster_ratio(made):
    for x in made:
        a, b = x["was"], x["r"]; end = (a["steps"][-1:] or [{}])[0].get("to_g") or a["water_g"]   # 로스터가 적은 물의 양과 마지막 붓기가 다르면 붓기를 따른다
        if x["to"] in ("v60", "wave", "kalita", "chemex", "origami") and a["dose_g"] and a["water_g"] and b["dose_g"]: assert abs(end / a["dose_g"] - b["water_g"] / b["dose_g"]) < 0.25
def test_no_grinder_means_no_grind_number(made):
    """그라인더를 모르면 로스터가 적은 단위(코만단테 클릭)나 글로만 적고, 바꿨으면 바꿨다고 말한다."""
    for x in made:
        if x["gear"] is None and x["r"]["grind"] and x["r"]["grind"] != x["was"]["grind"]: assert ("코만단테" in x["r"]["grind"] or x["was"]["grind"] in x["r"]["grind"]) and "분쇄도를" in " ".join(x["said"])


def test_middle_values_come_from_enough_roasters():
    for t, m in T.items():
        for k, v in m.items(): assert v["roasters"] >= 3 and v["lo"] <= v["mid"] <= v["hi"] and v["n"] >= v["roasters"], (t, k)
def test_middle_values_match_the_catalog(): import sys; sys.path.insert(0, str(ROOT / "ingest")); import tools as made_by; assert made_by.build(json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))) == T
