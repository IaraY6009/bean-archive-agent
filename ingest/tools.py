"""추출 도구마다 공식 추출법의 가운뎃값을 구한다. 내 도구의 추출법이 없을 때 화면이 이 값으로 맞춘다.
사용: uv run ingest/tools.py  → data/tools.json. 목록(data/catalog.json)을 다시 만들었으면 함께 다시 만든다.
- 값은 로스터가 적은 것만 센다. 로스터 한 곳이 같은 값을 수십 번 적으므로, 로스터마다 가운뎃값을 먼저 구하고 그것들의 가운뎃값을 쓴다.
- 로스터 MIN곳이 안 되는 값은 넣지 않는다. 한두 곳의 취향을 그 도구의 방법이라고 말하지 않기 위해서다.
"""
import collections, json, re, statistics as st, sys
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "data"
MIN = 3
# data/gear.json의 도구 번호와 같다. 공식 추출법이 많은 도구만 센다
TOOLS = {"v60": r"^하리오 V60(?!·)", "drip": r"^드리퍼|^원뿔형", "wave": r"^칼리타 웨이브|^바닥이 평평한", "origami": r"^오리가미", "chemex": "케멕스", "clever": "클레버|스위치", "aero": "^에어로프레스", "press": "^프렌치프레스", "moka": "^모카포트", "maker": "^커피메이커"}
CLICK = re.compile(r"코만단테(?: C40| MK\d)? (?:약 )?(\d+)(?:~(\d+))?클릭")
mid = lambda v: v and (v[0] + v[1]) / 2


def facts(r):
    m = CLICK.search(r.get("grind") or "")
    return {"dose": r["dose_g"], "ratio": r["water_g"] / r["dose_g"] if r["water_g"] and r["dose_g"] else None, "temp": mid(r["temp_c"]), "time": mid(r["time_s"]), "click": m and (int(m[1]) + int(m[2] or m[1])) / 2}


def build(items):
    got = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
    for p in items:
        for r in p["recipes"]:
            for k, rx in TOOLS.items():
                if re.search(rx, r["tool"]) and r["method"] == "filter":
                    for f, v in facts(r).items():
                        if v is not None: got[k + ("-ice" if "아이스" in r["tool"] else "")][f][p["roaster"]].append(v)
    out = {}
    for k, fs in got.items():
        o = {}
        for f, by in fs.items():
            if len(by) < MIN: continue
            each = sorted(st.median(v) for v in by.values()); q = st.quantiles(each, n=4, method="inclusive")
            o[f] = {"mid": round(q[1], 1), "lo": round(q[0], 1), "hi": round(q[2], 1), "roasters": len(by), "n": sum(map(len, by.values()))}
        if o: out[k] = o
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); out = build(json.loads((DATA / "catalog.json").read_text(encoding="utf-8")))
    (DATA / "tools.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    for k, v in out.items(): print(k, {f: f"{x['mid']} ({x['lo']}~{x['hi']}) 로스터 {x['roasters']}곳 {x['n']}개" for f, x in v.items()})
