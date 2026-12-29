"""판매 페이지에 적힌 맛 설명을 낱말과 눈금으로 옮긴다. 실행: python ingest/taste.py <페이지 폴더>...  → data/taste.json
페이지 폴더의 파일 이름은 sha1(주소) 앞 16자리.html이다. 문장은 옮기지 않고, 판매자가 적은 맛 낱말만 적은 순서대로 남긴다(후기와 추천 상품은 보지 않는다)."""
import collections, hashlib, html, json, re, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE.parent)]
from server.taste import RX, kinds

LABEL = r"향\s미|(?:검증\s?)?컵\s?노트|cup\s?notes?|테이스팅\s?노트|tasting\s?notes?|flavou?r\s?notes?|taste\s?notes?|향미|향\s?/\s?미|플레이버|flavou?r|노트|notes?|커핑\s?노트|cupping\s?notes?|맛과\s?향|sensory"
STOP = r"(?i)^(?:후기|리뷰|review|q ?& ?a|recommend item|관련\s?상품|추천\s?상품|함께\s?구매|acr product|배송|교환)"
text = lambda raw: re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0\u200b]+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", "\n", re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", raw)))))
trim = lambda x: re.sub(r"^(?:cup|블랙|라떼|에스프레소|필터|note)\s?:\s*", "", x.strip(" .:-–\"'()[]#①②③\u2060"), flags=re.I)
split = lambda s: [y for x in re.split(r"[,、·/|•&+\n]|\s{2,}| - ", s) if (y := trim(x))]
phrase = lambda x: bool(re.search(r"(?:[와과며고는은를을]|니다|세요|하는|중심|[하명]한|선명한)$|^(?:와|과|그리고) |하는 |있는 |좋아", x)) or len(x) > 16   # 낱말이 아니라 문장 조각

# 상품 설명이 그림뿐이어서 그림을 보고 옮긴 것(2026-12-29 확인)
SEEN = {"kr-1398": {"body": 4}, "kr-1401": {"notes": ["고소한 너트"], "kinds": ["nut", "roast"]}}


def listed(s: str) -> list[str]:
    """맛 낱말을 늘어놓은 글이면 그 낱말들. 절반 넘게 맛이어야 한다. '100g'이나 문장은 맛 목록이 아니다."""
    xs = [x for x in split(s) if len(x) <= 24]; hit = [x for x in xs if kinds(x) or re.search(r"바디|산미|클린|밸런스|여운|질감|body|clean|juicy|balance|acid|silky|smooth|round|syrupy", x, re.I)]
    return hit if hit and any(map(kinds, hit)) and len(hit) * 2 > len(split(s)) else []


def words(t: str) -> list[str]:
    lines = t.split("\n")
    lines = [l for l in lines if "중심" not in l]   # 추출 안내의 '향미, 클린컵 중심'은 원두의 맛이 아니다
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


def main(*folders):
    C = json.loads((HERE.parent / "data" / "catalog.json").read_text(encoding="utf-8")); out = {}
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
    for i, v in SEEN.items(): out[i] = {"notes": [], "kinds": []} | out.get(i, {}) | v
    (HERE.parent / "data" / "taste.json").write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in out.items()) + "\n}\n", encoding="utf-8", newline="\n"); return C, out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); C, out = main(*sys.argv[1:]); by = {p["id"]: p for p in C}
    print(len(out), "원두", collections.Counter(k for v in out.values() for k in v["kinds"]), {k: sum(k in v for v in out.values()) for k in ("acid", "body", "bitter")})
