"""영어로 볼 때 화면과 자료, 서버의 말이 빠짐없이 옮겨지는가."""
import json, re, subprocess
from pathlib import Path
import pytest
from conftest import screen
from server import advise, english as en
from server.tools import index, names

ROOT = Path(__file__).resolve().parent.parent
D = lambda n: json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
UI, WORDS = (D("en.json")[k] for k in ("ui", "data"))
KEEP = ("백형규", "커피내리는 버스정류장")   # 영어 이름을 밝히지 않은 사람과 가게는 한국어 그대로 둔다
left = lambda xs: sorted({s for s in xs if s and en.HANGUL.search(re.sub("|".join(KEEP), "", en.english(s)))})


def phrases(src: str) -> list[str]:
    """tr`…` 안의 글을 사전의 열쇠로. ${…}는 차례로 {0}, {1}이 되고, 그 안에 또 있는 tr`…`도 함께 센다."""
    out = []
    def read(i):   # i는 여는 ` 다음
        s, n = "", 0
        while src[i] != "`":
            if src.startswith("${", i):
                s, n, i, deep = f"{s}{{{n}}}", n + 1, i + 2, 1
                while deep:
                    if src[i] == "`": mine = src[max(0, i - 2):i] == "tr"; t, i = read(i + 1); out.extend([t] if mine else []); continue
                    if src[i] in "\"'" and (e := re.compile(rf"(?:\\.|[^\\\n{src[i]}])*{src[i]}").match(src, i + 1)): i = e.end(); continue
                    deep += {"{": 1, "}": -1}.get(src[i], 0); i += 1
            else: s, i = s + src[i], i + 1
        return s, i + 1
    at = 0
    while m := re.compile(r"\btr`").search(src, at): t, at = read(m.end()); out.append(t)
    return out


def test_every_screen_phrase_has_english():
    got = {p for f in (ROOT / "web" / "src").glob("*.ts*") if f.name != "i18n.ts" for p in phrases(f.read_text(encoding="utf-8"))}
    assert len(got) > 400 and not {p for p in got if en.HANGUL.search(p)} - set(UI) and not set(UI) - got   # 쓰지 않는 말도 남기지 않는다


def test_blanks_match():
    blanks = lambda s: set(re.findall(r"\{(\d+)", s))
    for k, v in (UI | WORDS).items(): assert v and blanks(v) <= blanks(k), k
    assert not [k for k, v in WORDS.items() if blanks(k) != blanks(v)]
    assert not [v for v in [*UI.values(), *WORDS.values()] if en.HANGUL.search(re.sub("|".join(KEEP), "", v))]


@pytest.mark.parametrize("name", ["catalog.json", "names.json"])
def test_bean_facts_and_recipes_are_english(name):
    ps = D(name); rs = [r for p in ps for r in p.get("recipes", [])]
    assert not left(p.get(k) for p in ps for k in ("kind", "origin", "process", "notes", "channel"))
    assert not left(r.get(k) for r in rs for k in ("tool", "grind", "note", "style", "conflict")) and not left(s["label"] for r in rs for s in r["steps"]) and not left(r["source"]["label"] for r in rs if r.get("source"))


def test_public_recipes_and_gear_are_english():
    ms = D("methods.json"); gs = D("grinders.json"); t = D("tuning.json")
    assert not left(m.get(k) for m in ms for k in ("by", "tool", "grind", "note", "style")) and not left(s["label"] for m in ms for s in m["steps"])
    assert not left(x["name"] for x in D("gear.json") + gs + t["papers"]) and not left(f"{g['name']} {g['pre']}{v}{g['unit']}" for g in gs for v in ("22", "2.1", "5~6")) and not left([g["maker"] for g in gs] + list(("드립", "에스프레소", "에어로프레스", "프렌치프레스", "모카포트", "케멕스")))
    assert not left(s[k] for s in t["signs"].values() for k in ("see", "do")) and not left(s["label"] for m in t["moves"] for s in m["source"]) and not left(v.get("maker") for v in D("videos.json"))


def test_tastes_are_english(): assert not left(n for t in D("taste.json").values() for n in t["notes"])


def test_server_sentences_are_english():
    src = {f.name: f.read_text(encoding="utf-8") for f in (ROOT / "server").glob("*.py")}
    said = [m for s in src.values() for m in re.findall(r"""(?:HTTPException\(\d+, |ValueError\(|KeyError\(f?|RuntimeError\(|"type": "\w+", "text": |"saved": False, "error": |"error"\) or |"label": |\) or |bad\.append\()"([^"{]*[가-힣][^"{]*)\"""", s)]
    said = [s for s in said if not s.endswith("줘.")]   # AI에 보내는 말은 뺀다
    assert len(said) > 50 and not left(said)
    from server.check import NAMES, check
    r = {"tool": "하리오 V60", "method": "filter", "dose_g": 3, "water_g": 2000, "yield_g": [100, 95], "temp_c": [101, 60], "time_s": [900, 800], "steps": [{"t": 60, "to_g": 90, "label": "붓기"}, {"t": 30, "to_g": 50, "label": "붓기"}]}
    assert len(check(r)["problems"]) >= 8 and not left(check(r)["problems"] + check(r | {"water_g": 200, "dose_g": 12, "time_s": [20, 30]})["problems"]) and NAMES
    assert not left(f"{n} {v}" for n in ("산미", "바디", "쓴맛") for v in ("적음", "보통", "많음"))


def test_reasons_are_english():
    w, out = {"temp": 92, "ratio": 15}, []
    for t in (88, 92, 97):
        for g in (180, 300, 400):
            for last in ([], [{"word": "sour"}], [{"word": "bitter"}]): out.append(advise.why({"temp_c": [t, t], "water_g": g, "dose_g": 20}, w, last))
            for dose in (None, 20, 40):
                for size in (20, 40): out.append(advise.because({}, [], {"temp_c": [t, t], "water_g": g * size / 20, "dose_g": size}, w, dose))
    M = advise.moves()
    for i in M:
        for did in ([], *[[j] for j in M]):
            for t in (None, [80, 80], [92, 92], [97, 97]): out.append(advise.because({"temp_c": t}, [i], None, w, None, did))
    assert len(set(out)) > 15 and not left(out)


def test_names_come_with_english():
    from server.tools import brief, card, now_on_sale
    p = next(p for p in index().items if p.get("name_en") and p.get("roaster_en")); q = next(p for p in names().items if not p.get("name_en"))
    assert brief(p)["name_en"] == card(p)["bean"]["name_en"] == p["name_en"] and "name_en" not in brief(q)
    old = card(p); del old["bean"]["name_en"]; assert now_on_sale(old)["bean"]["name_en"] == p["name_en"]   # 전에 저장한 카드도 영어 이름으로 보인다


@pytest.mark.parametrize("a, b", [("nutty low acidity", "고소한 산미 적은"), ("Nutty, low acidity", "고소한 산미 적은"), ("chocolate", "초콜릿"), ("bright acidity coffee", "산미 있는"), ("full body", "묵직한"), ("fruity Ethiopia", "과일향 에티오피아"), ("floral washed", "꽃향 워시드"), ("Costa Rica fruity beans", "과일향 코스타리카")])
def test_taste_search_in_english(a, b):
    from server.tools import search_taste
    x, y = search_taste(a), search_taste(b); assert x["verdict"] == "choose" and {c["id"] for c in x["candidates"]} == {c["id"] for c in y["candidates"]}


@pytest.mark.parametrize("a, b", [("Ethiopia", "에티오피아"), ("Blend", "블렌드"), ("Decaf", "디카페인"), ("Iced", "아이스"), ("Ethiopia natural", "에티오피아 내추럴"), ("Kalita Wave", "칼리타 웨이브"), ("moka pot", "모카포트")])
def test_broad_search_in_english(a, b):
    from server.tools import broad
    x, y = broad(a), broad(b); assert x and {c["id"] for c in x} & {c["id"] for c in y} and abs(len(x) - len(y)) <= max(3, len(y) // 5)


@pytest.mark.parametrize("q", ["Sweet Dreams", "Berry Bomb Blend", "Bright Side", "Black Suit"])
def test_english_names_are_not_read_as_taste(q):
    from server import taste
    assert taste.korean(q) == q


def test_advice_in_english():
    import asyncio
    from server.tools import card
    c = card(next(p for p in index().items if p["country"] == "KR" and any(r["method"] == "filter" and r.get("temp_c") for r in p["recipes"])))
    r = asyncio.run(advise.advise(None, c, ["v60"], [], en=True)); assert r["why"][0].isupper() and not en.HANGUL.search(r["why"])
    lone = next(t for t, g in advise.gear().items() if g["shape"] != "own" and any(m.get("like") for m in advise.options([t])))
    r = asyncio.run(advise.advise(None, c, [lone], [], en=True)); assert "No recipe published for the" in r["why"] and not en.HANGUL.search(r["why"])
    w, m = {"temp": 92, "ratio": 15}, {"temp_c": [80, 80], "water_g": 300, "dose_g": 20}
    assert not advise.honest("The water temperature is close to the roaster's.", m, w) and advise.honest("The ratio is close to the roaster's.", m, w)


RUN = """
import { createServer } from "vite";
const v = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } }), { d } = await v.ssrLoadModule("/src/i18n.ts"), chunks = []; for await (const c of process.stdin) chunks.push(c);
process.stdout.write(JSON.stringify(JSON.parse(Buffer.concat(chunks)).map((s) => d(s)))); await v.close(); process.exit(0);
"""


def test_server_and_screen_read_the_same():
    """화면(i18n.ts)과 서버(english.py)가 같은 글을 같은 영어로 옮긴다. 화면은 문장 첫 글자만 크게 쓴다."""
    ms = D("methods.json"); xs = sorted({x for m in ms for x in (m["by"], m["tool"], m["grind"], m["note"], *(s["label"] for s in m["steps"])) if x})
    r = subprocess.run(["node", "--input-type=module", "-e", screen("en") + RUN], cwd=ROOT / "web", input=json.dumps(xs).encode(), capture_output=True, timeout=60); assert r.returncode == 0, r.stderr.decode()[-500:]
    got = json.loads(r.stdout); assert [g.casefold() for g in got] == [en.english(x).casefold() for x in xs]
