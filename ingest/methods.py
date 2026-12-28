"""조사한 공개 레시피(제조사, 바리스타, 로스터)를 검사해 data/methods.json으로 모은다. 추천(server/advise.py)의 재료다.
사용: uv run ingest/methods.py 조사한것.json ...
조사 파일의 레시피에는 숫자와 함께 원문(evidence)과 주소가 있다. 숫자가 원문에 없으면 버린다. 붓는 양을 더한 것, 화씨를 섭씨로, 분을 초로 바꾼 것만 셈해서 견준다.
원두나 물의 양이 없는 것, 검산(server/check.py)에 걸리는 것, 장비 목록(data/gear.json)에 없는 도구의 것도 넣지 않는다.
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from server.check import check
KIND = {"manufacturer": "maker", "maker": "maker", "author": "barista", "official": "maker", "distributor": "shop", "co-developer": "maker", "magazine": "press", "roaster": "roaster"}
GRIND = [(r"から", "에서 "), (r"推奨", ""), (r"中粗挽き～粗挽き", "중간 굵게에서 굵게"), (r"中細挽き", "중간 가늘게"), (r"中粗挽き", "중간 굵게"), (r"中挽き", "중간"), (r"粗挽き", "굵게"), (r"細挽き", "가늘게"), (r"(?i)medium[- /]+(?:to[- ])?coarse", "중간 굵게"), (r"(?i)medium[- /]+(?:to[- ])?fine", "중간 가늘게"), (r"(?i)\bcoarse\b", "굵게"), (r"(?i)\bmedium\b", "중간"), (r"(?i)\bfine\b", "가늘게"), (r"(?i)(\d+) ?[-–~] ?(\d+) ?clix", r"\1~\2 CLIX"), (r"(?i)comandante", "코만단테"), (r"(?i)(\d+)(?: ?[-–~] ?(\d+))? ?clicks", lambda m: m[1] + (f"~{m[2]}" if m[2] else "") + "클릭")]
# 원문이 '30초마다 50g씩'처럼 적어 셈해야 하는 것. 원문과 셈을 2026-12-28에 사람이 읽고 확인했다
HAND = {"2026 KBrC 3위 백형규 대표 레시피", "커피내리는 버스정류장 백형규 대표 HOT", "April Selection & Limited 기본 레시피", "가스야 더블 스테인리스 드리퍼 (융드립 풍)", "가스야 스위치 하이브리드 (악마의 레시피)", "스퀘어 마일 V60 1잔 (다섯 번 붓기)", "스콧 라오 V60 한 번 붓기", "맷 퍼거 V60 (2012 월드 브루어스컵)", "조너선 가녜 펠로우 스태그 X",
        "후카호리 에미 GINA (2018 월드 브루어스컵)", "셰리 쉬 오레아 V3 (2022 월드 브루어스컵)", "카를로스 메디나 오리가미 (2023 월드 브루어스컵)", "하리오 스위치 기본 (침출)", "융드립 기본", "무겐 한 번 붓기", "W60 추출법: Ngoc Hoang", "Fellow 푸어오버 기본 안내", "아이스 푸어오버: Path Melbourne"}
PAGE = {"멜리타 한 구멍 드리퍼": "https://www.melitta.co.jp/enjoyment/how_to/brewing_with_hasamicoffeefilter/"}   # 같은 글이 제조사 사이트에 있는 것
SAME = {"멜리타 기본 추출법(1잔)"}   # 다른 조사 파일에 더 자세히 있는 것
TEMP = {"가스야 스위치 하이브리드 (악마의 레시피)": [90, 95], "셰리 쉬 오레아 V3 (2022 월드 브루어스컵)": [95, 95]}   # 한 단계만 70도 물을 쓰는 것. 그 단계의 온도는 붓는 방법에 적혀 있다
WHO = {"OREA": "오레아", "NextLevel Brewer Co": "넥스트레벨", "Weber Workshops": "웨버 워크숍", "April": "에이프릴", "AeroPress, Inc.": "에어로프레스", "Hario": "하리오", "HARIO": "하리오", "Kalita": "칼리타", "HARIO UK": "하리오 영국", "Kalita USA": "칼리타 미국", "Melitta Japan": "멜리타 일본", "珈琲サイフオン株式会社 (KONO)": "고노", "ORIGAMI": "오리가미", "CHEMEX": "케멕스", "Fellow": "펠로우", "Able Brewing": "에이블", "KINTO USA": "킨토 미국", "Blue Bottle Coffee (US)": "블루보틀", "Eight Ounce Coffee (캐나다 유통사)": "에잇 온스 커피"}
# 조사 파일이 도구를 번호로 적은 것
BREW = {"hario-v60": "v60", "hario-switch": "switch", "hario-mugen-switch": "switch", "hario-w60": "w60", "hario-kasuya-double": "v60", "hario-mugen": "mugen", "hario-woodneck": "nel", "hario-pegasus": "pegasus", "kalita-wave": "wave", "melitta-hasami": "melitta", "melitta-ryusoku": "ryusoku", "kono-meimon": "kono", "nel-generic": "nel", "origami-dripper": "origami", "chemex-classic": "chemex", "fellow-stagg-x": "stagg", "fellow-stagg-xf": "stagg", "able-kone": "kone", "kinto-scs": "kinto", "cafec-flower": "cafec", "bluebottle-dripper": "blue", "clever": "clever"}
both = lambda v: None if not v or v == [None, None] else [v[0] or v[1], v[1] or v[0]]
clock = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"


def grind(s):
    """원문의 분쇄도를 한국어로. 옮기지 못한 외국어가 남으면 비운다."""
    for a, b in GRIND: s = re.sub(a, b, s or "")
    s = " ".join(s.replace("(", " (").split()).strip(" ,."); return s[:60] if s and not re.search(r"[A-Za-z]{3,}|[぀-ヿ一-鿿]", s.replace("CLIX", "")) and re.search(r"[가-힣]", s) else None


def proven(r) -> list[str]:
    """원문에서 찾지 못한 숫자의 이름."""
    e = r["evidence"].replace(",", "").translate(str.maketrans("０１２３４５６７８９：", "0123456789:")); n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", e)]; have = set(n) | {round((x - 32) / 1.8) for x in n if 150 <= x <= 212} | {round((x - 32) / 1.8, 1) for x in n if 150 <= x <= 212}
    T = {int(a) * 60 + int(b) for a, b in re.findall(r"(\d+) ?[:：'’′분] ?(\d{2})", e)} | set(n) | {60 * x for x in n}; bad = []
    T |= {int(a) * 60 + int(b) for a, b in re.findall(r"(\d+) ?(?:minutes?|mins?|m|分|분) ?(?:and )?(\d{1,2})", e, re.I)}
    near = lambda v, pool, k=0.6: any(abs(v - x) <= k for x in pool)
    for k in ("dose_g", "water_g"):
        if r[k] is not None and not near(r[k], have): bad.append(k)
    bad += ["temp_c"] if r["temp_c"] and not all(near(v, have) for v in r["temp_c"]) else []
    bad += ["time_s"] if r["time_s"] and not all(near(v, T, 1) for v in r["time_s"]) else []
    last = 0
    for s in r["steps"]:
        if s["to_g"] is not None and not (near(s["to_g"], have) or near(s["to_g"] - last, have)): bad.append(f"to_g {s['to_g']}")
        if s["t"] and not near(s["t"], T, 1): bad.append(f"t {s['t']}")
        last = s["to_g"] or last
    return bad


def shape(r, gear):
    """화면과 검산이 쓰는 모양으로. 물의 양이 적히지 않은 단계(스위치 열기, 저어 주기)는 메모로 옮긴다."""
    hit = [g for g in gear if (BREW[r["brewer"]] == g["id"] if r["brewer"] in BREW else re.search(g["en"], r["brewer"] or ""))]
    if len(hit) != 1 or not r["dose_g"] or not r["water_g"]: return None
    g = hit[0]; steps, do, last = [], [], 0; clean = lambda s: " ".join((s or "").split())[:80]
    for i, s in enumerate(r["steps"]):
        if s["to_g"] is not None and s["to_g"] > last: steps.append({"t": s["t"], "to_g": s["to_g"], "label": re.sub(r"^[\d.~]+ ?(?:g|ml)(?:까지)? ?(?:더 )?붓기$", "붓기", clean(s["label"])) or "붓기"}); last = s["to_g"]
        elif s["to_g"] is None and i < len(r["steps"]) - 1 and any(x["to_g"] for x in r["steps"][i + 1:]) and re.search(r"붓|부어|부은|뜸|적시", s["label"] or ""): steps = []; do = [f"{clock(x['t']) + ' ' if x['t'] is not None else ''}{clean(x['label'])}" for x in r["steps"]]; break   # 몇 g인지 모르는 붓기가 사이에 있으면 저울 눈금을 안내할 수 없다
        else: do.append(f"{clock(s['t']) + ' ' if s['t'] is not None else ''}{clean(s['label'])}")
    if steps and abs(steps[-1]["to_g"] - r["water_g"]) > 5: steps, do = [], [f"{clock(x['t']) + ' ' if x['t'] is not None else ''}{clean(x['label'])}" for x in r["steps"]]
    if steps and steps[0]["to_g"] <= r["water_g"] * 0.3 and steps[0]["label"] == "붓기": steps[0]["label"] = "뜸 들이기"
    tool = {"v60": "하리오 V60", "wave": "칼리타 웨이브", "kalita": "칼리타"}.get(g["id"], g["name"]) + (" (아이스)" if r["iced"] else "")
    if g["id"] == "orea": tool = "오레아 V3" if "V3" in r["brewer"] else "오레아 V4"
    return {"gear": [g["id"]], "by": label(r), "kind": KIND[r["kind"]], "title": r["title"], "url": PAGE.get(r["title"], r["url"]), "method": "filter", "tool": tool, "style": None, "dose_g": r["dose_g"], "water_g": r["water_g"], "yield_g": None, "temp_c": TEMP.get(r["title"], r["temp_c"]), "time_s": r["time_s"], "grind": grind(r["grind"]), "ratio": None, "note": ". ".join(filter(None, do))[:400] or None, "steps": steps}


def label(r):
    """누구의 레시피인가. 본인이 쓴 글이 아니면 어디에서 정리한 것인지도 적는다."""
    by, host = WHO.get(r["by"], r["by"]), r["url"].split("/")[2].removeprefix("www."); own = re.search(r"[가-힣]", r["title"]) and r["named"]
    return (r["title"] if own or r["title"].startswith(by.split()[0]) else f"{by} {r['title'].removeprefix('Fellow ')}") + (f" ({host})" if r["kind"] in ("magazine", "roaster") else "")


def rows(f):
    for r in json.loads(Path(f).read_text(encoding="utf-8"))["recipes"]:
        yield {"brewer": r.get("brewer"), "title": r.get("title") or r.get("name_ko"), "named": bool(r.get("name_ko")), "by": r.get("publisher") or r.get("author"), "kind": r.get("publisher_type") or r.get("source_kind"), "url": r.get("source_url") or r.get("url"), **{k: r.get(k) for k in ("dose_g", "water_g", "temp_c", "time_s", "grind", "steps", "iced")}, "evidence": f"{r.get('evidence') or ''}"} | {"temp_c": both(r.get("temp_c")), "time_s": r.get("time_s") if None not in (r.get("time_s") or [None]) else None}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); gear = json.loads((ROOT / "data" / "gear.json").read_text(encoding="utf-8")); out, seen, why = [], set(), {}
    for f in sys.argv[1:]:
        for r in rows(f):
            if r["title"] in SAME: continue
            m, bad = shape(r, gear), proven(r); c = m and check(m); no = "도구나 양이 없음" if not m else f"원문에 없는 숫자 {bad}" if bad and r["title"] not in HAND else c["problems"][0] if not c["ok"] else "되풀이" if (k := (m["gear"][0], m["tool"], m["dose_g"], m["water_g"], str([(s["t"], s["to_g"]) for s in m["steps"]]), str(m["temp_c"]))) in seen else None
            if no: why.setdefault(no.split("[")[0][:24], []).append(f"{r['brewer']} / {r['title']}: {no}"); continue
            seen.add(k); n = sum(x["gear"] == m["gear"] for x in out) + 1; out.append({"id": f"{m['gear'][0]}-{n}"} | m)
    (ROOT / "data" / "methods.json").write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n]\n", encoding="utf-8", newline="\n")
    # 화면이 '맞추기' 단추를 낼지 알 수 있게, 레시피가 있거나 모양이 같은 도구에서 빌릴 수 있는 도구에 표시한다
    own = {x["gear"][0] for x in out if "아이스" not in x["tool"]}; shapes = {g["shape"] for g in gear if g["shape"] != "own" and g["id"] in own}
    (ROOT / "data" / "gear.json").write_text("[\n" + ",\n".join(json.dumps(g | {"has": g["id"] in own or g["shape"] in shapes}, ensure_ascii=False) for g in gear) + "\n]\n", encoding="utf-8", newline="\n")
    print("레시피", len(out), "도구", len({x["gear"][0] for x in out})); [print(k, len(v), *v, sep="\n  ") for k, v in why.items()]
