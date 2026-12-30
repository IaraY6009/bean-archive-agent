"""내 장비와 공식 영상에 쓰는 자료(data/grinders.json, data/videos.json)가 앞뒤가 맞는지 본다."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
load = lambda n: json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
G, V, C = load("grinders.json"), load("videos.json"), load("catalog.json")


def test_grinder_tables_never_go_backwards():
    """클릭이 커지면(굵어지면) 환산한 눈금도 커져야 한다. 표는 여러 환산표를 견준 그라인더에만 있다."""
    assert len({g["id"] for g in G}) == len(G) and sum("c40" in g for g in G) == 8
    for g in G:
        for v in g["ranges"].values(): a = [float(re.match(r"[\d.]+", x)[0]) for x in v.split("~")]; assert a == sorted(a)
        if g["ranges"]: assert g["source"].startswith("https://")
        if "c40" not in g: continue
        k = [int(x) for x in g["c40"]]; assert k == list(range(k[0], k[-1] + 1)) and len(g["from"]) >= 2
        lo, hi = ([float(x[i]) for x in g["c40"].values()] for i in (0, 1)); assert lo == sorted(lo) and hi == sorted(hi) and all(a < b or g["id"] == "c40red" for a, b in zip(lo, hi))   # 레드 클릭스는 표준 클릭의 꼭 두 배라 폭이 없다


def test_videos_point_to_known_beans_and_makers():
    roasters, beans = {p["roaster"] for p in C}, {p["id"]: p["roaster"] for p in C}
    assert len({v["id"] for v in V}) == len(V)
    for v in V:
        assert re.fullmatch(r"[\w-]{11}", v["id"]) and v["title"] and v["channel"] and v["proof"] and v["method"] in ("filter", "espresso") and v["ice"] in (0, 1, 2)
        assert ("maker" in v) != ("roaster" in v) and (v.get("roaster") is None or v["roaster"] in roasters)
        if v.get("bean", "other") != "other": assert beans[v["bean"]] == v["roaster"]


def test_every_click_note_is_read_as_the_roaster_wrote_it():
    """화면(web/src/grind.ts)이 쓰는 식으로 코만단테 클릭을 빠짐없이 읽는다."""
    rx = re.compile(re.search(r"const C40 = /(.+)/i;", (ROOT / "web" / "src" / "grind.ts").read_text(encoding="utf-8"))[1])
    said = [r["grind"] for p in C for r in p["recipes"] if "코만단테" in (r.get("grind") or "")]
    assert said and all(rx.search(s) and int(rx.search(s)[1]) <= int(rx.search(s)[2] or 99) for s in said)
