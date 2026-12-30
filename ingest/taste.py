"""판매 페이지에 적힌 맛 설명을 낱말과 눈금으로 옮긴다. 실행: python ingest/taste.py <페이지 폴더>...  → data/taste.json
페이지 폴더의 파일 이름은 sha1(주소) 앞 16자리.html이다. 문장은 옮기지 않고, 판매자가 적은 맛 낱말만 적은 순서대로 남긴다(후기와 추천 상품은 보지 않는다)."""
import collections, hashlib, html, json, re, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from server.taste import RX, kinds
from unspecialty import same as same_name

LABEL = r"향\s미|(?:검증\s?)?컵\s?노트|cup\s?notes?|테이스팅\s?노트|tasting\s?notes?|flavou?r\s?notes?|taste\s?notes?|향미|향\s?/\s?미|플레이버|flavou?r|노트|notes?|커핑\s?노트|cupping\s?notes?|맛과\s?향|sensory"
STOP = r"(?i)^(?:후기|리뷰|review|q ?& ?a|recommend item|관련\s?상품|추천\s?상품|함께\s?구매|acr product|배송|교환)"
text = lambda raw: re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0\u200b]+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", "\n", re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", raw)))))
trim = lambda x: re.sub(r"^(?:cup|블랙|라떼|에스프레소|필터|note)\s?:\s*", "", x.strip(" .:-–\"'()[]#①②③\u2060"), flags=re.I)
split = lambda s: [y for x in re.split(r"[,、·/|•&+\n]|\s{2,}| - | \. |\s?#(?=[가-힣])", s) if (y := trim(x))]
phrase = lambda x: bool(re.search(r"(?:[와과며고는은를을]|니다|세요|하는|중심|[하명]한|선명한)$|^(?:와|과|그리고) |하는 |있는 |좋아", x)) or len(x) > 16   # 낱말이 아니라 문장 조각

SEEN = {"kr-1398": {"body": 4}, "kr-1401": {"notes": ["고소한 너트"], "kinds": ["nut", "roast"]}}   # 그림을 보고 옮긴 것. 나머지는 taste_seen.txt에 있다


def seen(C) -> dict:
    """눈으로 읽어 옮긴 표. 번호와 이름이 목록과 다르면 멈춘다(번호가 밀려 엉뚱한 원두에 붙는 것을 막는다)."""
    out, name = {}, {p["id"]: p["name_ko"] for p in C}
    for l in (HERE / "taste_seen.txt").read_text(encoding="utf-8").splitlines():
        if not l or l[0] == "#": continue
        i, n, ws = l.split("|"); ws = ws.split(", ")
        if name.get(i) != n: sys.exit(f"taste_seen.txt의 이름이 목록과 다릅니다: {i} {n} / {name.get(i)}")
        v = {k: int(w[-1]) for w in ws for k, ko in (("acid", "산미="), ("body", "바디=")) if w.startswith(ko)}; ws = [w for w in ws if "=" not in w]
        out[i] = {"notes": ws[:6], "kinds": list(dict.fromkeys(k for w in ws for k in kinds(w)))} | v
    return out


def listed(s: str) -> list[str]:
    """맛 낱말을 늘어놓은 글이면 그 낱말들. 절반 넘게 맛이어야 한다. '100g'이나 문장은 맛 목록이 아니다."""
    xs = [x for x in split(s) if len(x) <= 24]; hit = [x for x in xs if kinds(x) or re.search(r"바디|산미|클린|밸런스|여운|질감|body|clean|juicy|balance|acid|silky|smooth|round|syrupy", x, re.I)]
    return hit if hit and any(map(kinds, hit)) and len(hit) * 2 > len(split(s)) else []


def words(t: str) -> list[str]:
    lines = t.split("\n")
    lines = [l for l in lines if "중심" not in l]   # 추출 안내의 '향미, 클린컵 중심'은 원두의 맛이 아니다
    for l in lines:   # 0. 쌍점까지 붙은 짧은 이름표: 'Cup: 럼. 파인애플. 코코넛 워터', '관능: 볶은 아몬드 · 호두 (시티 로스팅)', '블랙 : 청사과, 감귤'
        if (m := re.match(r"(?i)^(?:cup|관능|블랙)\s?:\s*(.{4,90})$", l)) and (got := listed(re.sub(r"\s*\([^)]*\)$", "", m[1]).replace(". ", ", "))): return got
    for i, l in enumerate(lines):   # 1. 이름표가 붙은 것
        m = re.match(rf"(?i)^[^가-힣a-z]*(?:{LABEL})\s*(?:[(（][^)）]*[)）])?\s*[:：/|\-–]?\s*(.*)$", l)
        if not m: continue
        near = [m[1]] if m[1] else []
        for x in lines[i + 1:i + 9]:
            if re.match(STOP, x) or len(x) > 90: break
            near.append(x.lstrip(":： "))
        best = []
        for n in range(1, len(near) + 1):
            got = listed("\n".join(near[:n]))
            if len(got) >= len(best) + 1: best = got
        if best and (len(best) >= 2 or len(near[0]) < 24): return best
    for i, l in enumerate(lines):   # 2. 이름표 없이 쉼표로 늘어놓은 줄
        if re.match(STOP, l): break
        if 6 <= len(l) <= 120 and len(got := listed(l)) >= 3: return got
    return []


def scale(t: str, raw: str) -> dict:
    out = {}
    for k, name in (("acid", r"산미|신맛|ACIDITY"), ("body", r"바디감?|BODY(?: & TEXTURE)?"), ("bitter", r"쓴맛|BITTER(?:NESS)?")):
        if m := re.search(rf"(?:{name})\n([\d.]+)\s*\n?/\s*(10|5)\b", t): out[k] = max(1, int(float(m[1]) * 5 / int(m[2]) + 0.5))
        elif m := re.search(rf"(?:{name})[^\n●○★☆]{{0,14}}\n?\s*([●★]+)([○☆]*)", t):
            if len(m[1] + m[2]) == 5: out[k] = len(m[1])
        elif m := re.search(rf'font-medium">(?:{name})</span></div><div[^>]*>((?:<div[^>]*></div>){{5}})', raw):   # 코케: 다섯 칸 중 색이 진한 칸
            on = [i for i, c in enumerate(re.findall(r'bg-koke-green(/30)?"', m[1]), 1) if not c]
            if len(on) == 1: out[k] = on[0]
    return out


def said(ws: str) -> dict:
    """눈금이 없을 때 '산미 적음', '묵직한 바디'처럼 글로 적은 것."""
    out = {}
    if re.search(r"(?:산미|신맛)[^,\n]{0,4}(?:적|없|낮|약)|(?:약한|낮은|적은|은은한) 산미|low acidity|산미 적은", ws, re.I): out["acid"] = 2
    elif re.search(r"산미\s?(?:좋|높|강|풍부)|(?:높은|강한|화사한|밝은|풍부한) 산미|high acidity|bright acid", ws, re.I): out["acid"] = 4
    if re.search(r"묵직|무거운 바디|진한 바디|풍부한 바디|full body|heavy body", ws, re.I): out["body"] = 4
    elif re.search(r"가벼운 바디|light body", ws, re.I): out["body"] = 2
    return out


def read(raw: str, title="") -> dict | None:
    t = text(raw); ws = words(t); tag = re.search(r"커피 특징\n([^\n]{2,30})\n바디감", t); full = "\n".join([*ws, tag[1] if tag else "", title])
    order = []
    for w in [*ws, *(split(tag[1]) if tag else [])]:
        for k in kinds(w):
            if k not in order: order.append(k)
    v = said(full) | scale(t, raw); show = [re.sub(r"\s+", " ", w) for w in dict.fromkeys(ws) if not phrase(w)][:6]
    return {"notes": show, "kinds": order} | v if order or v else None


def save(dest, C, out):
    dest.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in out.items()) + "\n}\n", encoding="utf-8", newline="\n"); return C, out


def main(*folders):
    C = json.loads((HERE.parent / "data" / "catalog.json").read_text(encoding="utf-8")); dest = HERE.parent / "data" / "taste.json"
    exact = {k: v for f in ("unspecialty.json", "korea_new.json", "korea_recipes.json", "korea_chains.json") for k, v in json.loads((HERE / f).read_text(encoding="utf-8"))["taste"].items()}   # 판매 자료의 맛 칸에서 바로 옮긴 것
    if not folders:   # 받아 둔 페이지가 없으면 있던 값은 그대로 두고, 자료에 맛이 적혀 있는 새 원두만 더한다
        out = json.loads(dest.read_text(encoding="utf-8"))
        for p in C:
            if p["id"] not in out and (v := exact.get(f"{p['roaster_ko']}|{same_name(p['name_ko'] or '')}")): out[p["id"]] = v
        return save(dest, C, out)
    out = {}
    for p in C:
        title = p["name_ko"] or ""
        for u in [p["url"], *p.get("also", [])]:
            f = next((x for d in folders if (x := Path(d) / (hashlib.sha1(u.encode()).hexdigest()[:16] + ".html")).exists()), None)
            if f and (r := read(f.read_text(encoding="utf-8"), title)):
                old = out.get(p["id"]); out[p["id"]] = r if not old else {**r, **old, "kinds": old["kinds"] or r["kinds"], "notes": old["notes"] or r["notes"]}
        if p["id"] not in out and p.get("notes") and (ks := kinds(p["notes"])): out[p["id"]] = {"notes": split(p["notes"])[:6], "kinds": ks} | said(p["notes"])
    # 여러 원두에 똑같이 적힌 글은 그 원두의 맛이 아니라 가게의 안내문이다
    same = collections.Counter((p["roaster"], *out[p["id"]]["notes"]) for p in C if p["id"] in out and len(out[p["id"]]["notes"]) > 1)
    for p in C:
        if p["id"] in out and same[(p["roaster"], *out[p["id"]]["notes"])] >= 3: del out[p["id"]]
    # 자료에 적힌 맛은 페이지 글에서 찾은 것보다 정확하다
    for p in C:
        if v := exact.get(f"{p['roaster_ko']}|{same_name(p['name_ko'] or '')}"): out[p["id"]] = v
    for i, v in (seen(C) | SEEN).items(): out[i] = {"notes": [], "kinds": []} | out.get(i, {}) | v
    return save(dest, C, out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); C, out = main(*sys.argv[1:]); by = {p["id"]: p for p in C}
    print(len(out), "원두", collections.Counter(k for v in out.values() for k in v["kinds"]), {k: sum(k in v for v in out.values()) for k in ("acid", "body", "bitter")})
