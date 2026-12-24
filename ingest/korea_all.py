"""국내에서 살 수 있는 원두를 한 표로 묶는다: 로스터 자사몰(글자) → 자사몰(상세 이미지) → 코케 홈카페(로스터 추천 레시피).
실행: python ingest/korea_all.py <수집 폴더>  → ingest/korea_all.json. 이 표에는 공개된 숫자와 짧은 근거만 남기고 원본 페이지와 그림은 저장소에 넣지 않는다."""
import collections, functools, html, json, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
import korea, korea_name as N, korea_sites as S, korea_images as I
from parse import same, text

GENERIC = re.compile(r"(?i)^(?:FELT|TERAROSA|듁스커피|보사노바|커피루소|스탠딩커피.*|홈카페의 시작.*|엘카페 커피로스터스 - .*|프릳츠커피컴퍼니.*|\(주\)커피볶는집.*)$")
flat = lambda s: re.sub(r"\s", "", s)


def title(raw):
    og = re.search(r"<meta[^>]*og:title[^>]*>", raw); og = og and re.search(r'content="([^"]*)', og[0])
    if m := re.search(r'id="ItemName"[^>]*value="([^"]+)"', raw):   # 테라로사: 한글 이름과 영문 이름이 따로 있다
        e = re.search(r'id="ItemNameEng"[^>]*value="([^"]*)"', raw); return html.unescape(m[1] + (f" | {e[1]}" if e and e[1] else "")).strip()
    c = [re.search(r"(?:var product_name|product_name)\s*=\s*'((?:[^'\\]|\\.)*)'", raw)]
    c += [re.search(r'"@type"\s*:\s*"Product".{0,400}?"name"\s*:\s*"((?:[^"\\]|\\.)*)"', raw, re.S), og, re.search(r"<title[^>]*>([^<]*)", raw)]
    for m in c:
        t = html.unescape(m[1]).strip() if m else ""
        if "\\u" in t: t = json.loads('"' + t.replace('"', '\\"') + '"')
        if t and not GENERIC.match(t): return re.sub(r"\\(.)", r"\1", t)
    return ""


def ended(raw):
    if re.search(r"is_soldout_icon\s*=\s*'T'|class=\"btn_add_soldout[^>]*disabled", raw): return True   # 카페24 새 화면: '구매 불가' 버튼만 남는다
    a = re.search(r'availability"?\s*[:=]\s*"?(?:https?:\\?/\\?/schema\.org\\?/)?(\w+)', raw)
    if a: return a[1] != "InStock"
    if m := re.search(r'data-productSoldOut="(\w+)"', raw): return m[1] == "soldOut"
    return bool(re.search(r'ENABLE:\s*"N"|"soldout"\s*:\s*(?:true|"Y")|class="[^"]*btn_?soldout[^"]*"(?![^>]*display:\s*none)', raw))


def shows(keys, name, text, ti):
    """그림(파일 이름, OCR 글자)과 상품 이름이 표시를 모두 갖췄는지."""
    return all(name.startswith(k[1:]) if k[0] == "#" else bool(re.search(k[1:], ti)) if k[0] == "@" else flat(k).lower() in text.lower() for k in keys)


@functools.lru_cache(maxsize=None)
def ocr(q):
    """그림 하나의 판독 글자를 붙여 쓴 것. 여러 상품이 같은 그림을 쓰므로 한 번만 읽는다."""
    j = json.loads(q.read_text(encoding="utf-8")) if q.exists() else []
    return flat(" ".join(a[0] for a in j[1])) if j else None


@functools.lru_cache(maxsize=None)
def urls(f): return [(u, re.sub(r"^https?://[^/]+", "", u), n) for u, n in json.loads(f.read_text(encoding="utf-8")).items()] if f.exists() else []


def pictures(folder, host, raw, ti):
    """이 상품의 상세 이미지에 있는 추출법. 표에 적어 둔 표시가 OCR 글자에 모두 있어야 붙인다."""
    f = folder / "img" / f"{host}.json"
    if not any(h == host for h, _, _ in I.IMAGES): return []
    out, seen = [], []
    page = html.unescape(raw).replace("\\/", "/")
    for u, tail, n in urls(f):
        if tail not in page and u not in page: continue
        if t := ocr(folder / "img" / f"{n}.json"): seen.append((u, n, t))
    for h, keys, rs in I.IMAGES:
        if h != host: continue
        hit = next((u for u, n, t in seen if shows(keys, n, t, ti)), None)
        if bad := [ev for r, ev in rs if hit and not korea.evidence_ok(r, ev)]: raise ValueError(f"표의 숫자가 근거에 없습니다: {bad[0][:80]}")
        if hit: out += [(r, "[상세 이미지] " + ev, hit) for r, ev in rs if r not in [x[0] for x in out]]   # PC용과 휴대폰용 그림이 같은 표일 때 한 번만
    return out


def own(job):
    """자사몰 상품 페이지 하나."""
    f, folder, guide = job; raw = f.read_text(encoding="utf-8"); url = re.sub(r"\?icid=[^&]*$", "", re.match(r"<!--(.*?)-->", raw)[1]); host = f.parent.name; t = text(f); ti = title(raw)
    if not N.bean(ti): return None
    good, bad = S.read(host, t); rs = [(r, ev, None) for r, ev in good]
    if host == "beanbrothers.co.kr": rs += [(r, re.sub(r"\s*\n\s*", " / ", ev).strip(), None) for r, ev in S.bb_linked(raw, ti, guide)]
    if not rs or host == "caffemuseo.co.kr": rs += pictures(folder, host, raw, ti)   # 카페뮤제오는 글과 그림에 서로 다른 도구를 적기도 한다
    ko, en = S.ROASTERS.get(host, (host, host)); common = False; blend = "블렌드)" in ti
    if host == "mcnulty.co.kr": ti = re.sub(r"\[B2B/홀빈\]|\((?:홀빈|분쇄)\)|맥널티|홀빈|\d+개입", " ", ti).strip()   # '(홀빈) 맥널티 투비 …'와 '[B2B/홀빈] 투비 …'는 같은 원두
    if host == "unspecialty.com":   # 여러 로스터가 입점한 곳: '[로스터] 원두 이름'
        no = re.search(r'data-product-no="(\d+)"', raw); ro = re.match(r"\[([^\]]+)\]", ti); ko = ro[1] if ro else ko; en = S.UNS_ROASTERS.get(ko, ko)
        rs = [(r, re.sub(r"\s*\n\s*", " / ", ev), None) for r, ev in S.unspecialty(no[1] if no else "") if S.evidence_ok(r, ev)] or pictures(folder, host, raw, ti)
        if "월픽" in ti: return picks(raw, url, ti, rs)
        ti = re.sub(r"\s*\([^)]*블렌드\)", "", ti)
    if not rs and host in I.COMMON and re.search(I.COMMON[host][0], ti): common = True; rs = [(r | dict(_common=True), "[로스터 공통 안내] " + ev, None) for r, ev in I.COMMON[host][2] if korea.evidence_ok(r, ev)]
    return dict(common=common, blend=blend, host=host, url=url, title=ti, roaster=ko, roaster_en=en, ended=ended(raw), recipes=rs, bad=len(bad), about=t[:3000])


def buyable(raw):
    """선택지마다 지금 살 수 있는지. 상품은 판매 중이어도 원두 하나하나는 품절일 수 있다(카페24의 option_stock_data)."""
    m = re.search(r"option_stock_data\s*=\s*'((?:[^'\\]|\\.)*)'", raw); out = {}
    for v in (json.loads(re.sub(r"\\(.)", r"\1", m[1])) if m else {}).values():
        n = html.unescape(v["option_value_orginal"][0]).strip(); out[n] = out.get(n, False) or v.get("is_selling") == "T" and v.get("is_auto_soldout") != "T"
    return out


def picks(raw, url, ti, rs):
    """언스페셜티 월픽: 상품 하나에 한 로스터의 원두가 선택지로 들어 있다. 추출 안내가 있을 때만 원두별로 나눈다."""
    ro = ti.rsplit("]", 1)[-1].strip(); out = []; sell = buyable(raw)
    for o in dict.fromkeys(html.unescape(x).strip() for x in re.findall(r"<option[^>]*>([^<]+)</option>", raw)) if rs and ro in S.UNS_ROASTERS else []:
        if re.search(r"필수|---|종이|인쇄물|기획상품|세트|드립백|해당\s?없음|^[\d.]+\s?k?g$", o): continue
        name = re.sub(r"^(?:\[[^\]]*오픈\]\s*)?(?:#\d+\s+)?|\s*\([^)]*블렌드\)|\s*\[품절\]", "", o)
        out.append(dict(common=False, host="unspecialty.com", url=url, title=name, roaster=ro, roaster_en=S.UNS_ROASTERS[ro], ended=ended(raw) or "품절" in o or not sell.get(o, True), recipes=[(r if r.get("_own") else r | dict(_common=True), ev, u) for r, ev, u in rs if re.search(r.get("_for", ""), name)], bad=0, about="", blend="블렌드)" in o, wide=True))   # wide: 원두 전용이 아니라 로스터 공통 안내
    return out


def flight(raw):
    """코케 페이지의 추출법 전부. 화면 HTML에는 첫 도구만 있고 나머지는 페이지 데이터(__next_f)에만 있다."""
    t = "".join(json.loads(f'"{m}"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', raw)); i = t.find('"recipes":[')
    return [f"{r['key']}\n{r['value']}" for r in json.JSONDecoder().raw_decode(t[i + 10:])[0]] if i >= 0 else []


def koke(f):
    """코케 홈카페 상품 하나. '이 원두를 직접 볶은 로스터리에서 추천하는 레시피'라고 적힌 것만 쓴다."""
    raw = f.read_text(encoding="utf-8"); t = text(f); i = t.find("이 원두를 가장 맛있게"); ti = html.unescape(re.search(r"<title>([^<]*)", raw)[1]).replace(" | 코케 홈카페", "")
    if i < 0 or " - " not in ti or not N.bean(ti): return None
    name, ro = ti.rsplit(" - ", 1); k = t.find("원두 정보"); got = [korea.read(x) for x in flight(raw) or [t[i + 20:t.find("이 원두를 직접 볶은", i)].strip()]]
    return dict(host="koke", url=f"https://www.koke.kr/products/{f.stem.split('_')[-1]}", title=name.strip(), roaster=ro.strip(), roaster_en=None, ended="중지" in name or "일시 품절" in t[:900], recipes=[(r, ev, None) for rs, ev, _ in got for r in rs], bad=sum(len(left) for _, _, left in got), about=t[k:i])


def rows(folder):
    folder = Path(folder); g = {n: text(folder / f"bb_{n}.html") for n in (542, 543)}
    jobs = [(f, folder, g if f.parent.name == "beanbrothers.co.kr" else None) for f in sorted((folder / "full").glob("*/*.html"))]
    with ProcessPoolExecutor(6) as ex: A = list(ex.map(own, jobs, chunksize=20)); B = list(ex.map(koke, sorted((folder / "koke").glob("products_*.html")), chunksize=20))
    return [y for x in A if x for y in (x if isinstance(x, list) else [x])], [x for x in B if x]


def table(name): return [l.split("=", 1) for l in (HERE / name).read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#")]
WORDS = {k: v.replace("_", " ") for l in (HERE / "korea_words.txt").read_text(encoding="utf-8").split() for k, v in [l.split("=", 1)]}
RO = dict(table("korea_roasters.txt")); ALIAS = dict(l.split(">", 1) for l in (HERE / "korea_roasters.txt").read_text(encoding="utf-8").splitlines() if ">" in l); FIX = {k.replace(",", "").lower(): v for k, v in table("korea_fix.txt")}
RO |= {ko: en for ko, en in S.ROASTERS.values()} | S.UNS_ROASTERS

# 이름에는 없고 상품 페이지나 봉투 사진에만 적힌 것: (종류, 가공)
FACTS = {"맥널티커피|행복을주는커피 시그니처 디카페인": ("블렌드", None), "카페뮤제오|과테말라 마이크로 랏": (None, "워시드"), "듁스커피|에티오피아 이스마엘 아레도": (None, "워시드")}


def english(ko):
    """한글 이름의 낱말을 모두 알 때만 영문 이름을 만든다. 일부만 옮기면 'Ethiopia Washed' 같은 흔한 이름이 되어 엉뚱한 원두로 확정될 수 있다."""
    out = []
    for w in re.findall(r"[가-힣]+|[A-Za-z0-9.\-#]+", ko):
        if not re.search("[가-힣]", w): out.append(w)
        elif w in WORDS: out.append(WORDS[w])
        else: return None
    return " ".join(out)




def merge(A, B):
    """같은 로스터의 같은 원두를 하나로 합친다. 원두 전용 추출법 → 파는 중인 것 → 자사몰 → 추출법이 많은 것 순으로 고른다."""
    G, lost = collections.OrderedDict(), set()
    for x in A + B:
        if not x["recipes"] or N.GOODS.search(x["title"]): continue
        ro = ALIAS.get(x["roaster"], x["roaster"]); ko, en = N.names(x["title"], x["roaster"], x["roaster_en"])
        aka = None
        if f := FIX.get(f"{ro}|{ko or en}".replace(",", "").lower()): ko, en, aka = (f.split("|") + [None, None])[:3]   # 셋째 칸: 다른 판매 페이지에서 쓰는 이름
        if not ko: lost.add(f"{ro}|{en}"); continue
        ko = re.sub(r"블랜드|블랜딩", "블렌드", ko); G.setdefault((ro, same(ko)), []).append(dict(x, ro=ro, ko=ko, en=en or None, aka=aka))
    if lost: raise SystemExit("한글 이름이 없습니다:\n" + "\n".join(sorted(lost)))
    out = []
    for (ro, _), v in G.items():
        v.sort(key=lambda x: (bool(x.get("wide") or x.get("common")), x["ended"], x["host"] == "koke", -len(x["recipes"]))); x = v[0]; koke = x["host"] == "koke"; pic = any(r[2] for r in x["recipes"]); ko = x["ko"]
        en = next((y["en"] for y in v if y["en"]), None) or english(ko); full = f"{ko} {en or ''}"; o = N.origin(ko, en or ""); f = lambda k: (re.search(rf"\n{k}\n([^\n]+)", x["about"]) or [0, ""])[1]
        blend = bool(re.search(r"(?i)블렌드|blend", full)) or x.get("blend") or koke and "\n블렌딩\n" in x["about"]
        if re.search(r"(?:코나|블루마운틴).*블렌드", ko): o = None   # 이름만 하와이·자메이카인 섞은 원두다(코나 블렌드의 하와이 커피는 0.5%)
        kind, proc = FACTS.get(f"{ro}|{ko}", (None, None)); blend = blend or kind == "블렌드"
        rs = list(x["recipes"])
        # 같은 원두가 다른 판매 페이지에도 있으면, 아직 없는 기구의 추출법만 덧붙인다
        for y in v[1:]:
            have = {r[0]["tool"].split(" (")[0] for r in rs}
            for r, ev, u in y["recipes"]:
                if r["tool"].split(" (")[0] not in have or r.get("_own") and all(q[0] != r for q in rs): rs.append((r, {"koke": "[코케 홈카페에 실린 로스터 추천] ", "unspecialty.com": "[언스페셜티에 실린 로스터 공통 안내] "}.get(y["host"], "") + ev, u))
        out.append(dict(roaster=ro, roaster_ko=ro, roaster_en=RO.get(ro), name=ko, name_ko=ko, name_en=en, kind="블렌드" if blend else "싱글오리진" if o else None, origin=None if blend and not o else o, process=proc or N.process(full) or (N.process(f("프로세싱")) if koke and not blend else None),
            ended=all(y["ended"] for y in v), url=x["url"], also=[y["url"] for y in v if y["url"] != x["url"]], channel="코케 홈카페(로스터 추천 레시피)" if koke else "언스페셜티(로스터 추출 가이드)" if x["host"] == "unspecialty.com" else "로스터 공식 사이트(상세 이미지)" if pic else "로스터 공식 사이트(공통 추출 안내)" if x.get("common") else "로스터 공식 사이트", recipes=[dict(r, _ev=ev) for r, ev, _ in rs]))
        if names := sorted({y["aka"] for y in v if y["aka"]}): out[-1]["aka"] = names
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); A, B = rows(sys.argv[1]); M = merge(A, B); c = collections.Counter(x["channel"] for x in M)
    (HERE / "korea_all.json").write_text(json.dumps(M, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    print(len(M), "원두", sum(len(x["recipes"]) for x in M), "추출법", len({x["roaster"] for x in M}), "로스터", dict(c), "품절", sum(x["ended"] for x in M)); print("영문 이름 없음", sum(not x["name_en"] for x in M), "영문 로스터 없음", {x["roaster"] for x in M if not x["roaster_en"]})
