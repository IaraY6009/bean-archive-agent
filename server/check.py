"""추출법 숫자 검산. AI가 아니라 코드가 결정한다."""

LIMITS = {"dose_g": (5, 60), "water_g": (60, 1000), "yield_g": (15, 90), "temp_c": (75, 100), "time_s": (10, 720)}
BATCH_TOOLS = ("커피메이커", "프렌치프레스")
BATCH = {"dose_g": (5, 100), "water_g": (60, 1600)}   # 여러 잔을 한 번에 내리는 기구
NAMES = {"dose_g": "원두량", "water_g": "물의 양", "yield_g": "추출량", "temp_c": "물 온도", "time_s": "추출 시간"}


def check(r: dict) -> dict:
    """추출법을 검사해 문제 목록과 쓸 수 있는 화면 종류를 돌려준다."""
    bad = [r["conflict"]] if r.get("conflict") else []
    for k, (lo, hi) in (LIMITS | BATCH if r.get("tool") in BATCH_TOOLS else LIMITS).items():
        v = r.get(k)
        for x in v if isinstance(v, (list, tuple)) else [v]:
            if x is not None and not lo <= float(x) <= hi:
                bad.append(f"{NAMES[k]} {x:g}이(가) 보통 범위({lo}~{hi})를 벗어납니다.")
    for k in ("yield_g", "temp_c", "time_s"):
        v = r.get(k)
        if v and v[0] > v[1]: bad.append(f"{NAMES[k]} 범위가 거꾸로 적혀 있습니다.")
    steps = r.get("steps") or []
    g = [s["to_g"] for s in steps]
    t = [s["t"] for s in steps if s.get("t") is not None]
    if any(b <= a for a, b in zip(g, g[1:])): bad.append("누적 물의 양이 줄어드는 단계가 있습니다.")
    if any(b <= a for a, b in zip(t, t[1:])): bad.append("시간이 뒤로 가는 단계가 있습니다.")
    if g and r.get("water_g") and not r.get("conflict") and abs(g[-1] - r["water_g"]) > max(5, r["water_g"] * 0.02):
        bad.append(f"단계별 물을 더하면 {g[-1]:g}g인데 총량은 {r['water_g']:g}g입니다.")
    if t and r.get("time_s") and t[-1] > r["time_s"][1]: bad.append("마지막으로 붓는 시각이 전체 추출 시간보다 늦습니다.")
    if r.get("dose_g") and r.get("water_g") and not (4 if r.get("tool") == "모카포트" else 5 if "에어로프레스" in (r.get("tool") or "") else 6 if "아이스" in (r.get("tool") or "") else 8) <= r["water_g"] / r["dose_g"] <= 22:   # 모카포트는 1:5 안팎이 보통이고, 에어로프레스는 진하게 내려 물을 더하며, 아이스는 얼음 녹은 물이 더해진다
        bad.append(f"원두와 물의 비율이 1:{r['water_g'] / r['dose_g']:.1f}로 필터 커피의 보통 범위를 벗어납니다.")
    if bad: mode = "source"
    elif r.get("method") == "espresso": mode = "shot"
    elif steps and all(s.get("t") is not None for s in steps): mode = "timed"
    else: mode = "steps" if steps else "plain"
    return {"ok": not bad, "problems": bad, "mode": mode}
