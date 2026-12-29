"""나중에 더한 국내 로스터(브라운체리, 알레그리아, 톨드어스토리, 블랙로드커피). 모두 자동 읽기를 허용하고 추출법을 글로 적은 곳이다.
실행: python ingest/korea_more.py <수집 폴더>  → ingest/korea_more.json. 수집 폴더의 map.json은 {로스터: {주소: 파일}}.
이름과 산지는 페이지를 읽고 표로 적었고, 추출법의 숫자는 모두 페이지에서 뽑아 원문에 있는지 다시 확인한다."""
import html, json, re, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from korea import B, F, V, evidence_ok
from korea_sites import esp
from server.sale import ended

E = "에티오피아"
SHOPS = {"browncherry": ("브라운체리", "Brown Cherry"), "alegria": ("알레그리아", "Alegria Coffee Roasters"), "toldastory": ("톨드어스토리", "Told a Story"), "blackroad": ("블랙로드커피", "Blackroad Coffee")}
BEANS = {  # (로스터, 상품 번호): (한글 이름, 영문 이름, 종류, 원산지, 가공)
 ("browncherry", "149"): ("에티오피아 페이셜 압도쉬 무산소 내추럴", "Ethiopia Faysel Abdosh Anaerobic Natural", 0, E, "무산소, 내추럴"),
 ("browncherry", "147"): ("에티오피아 알로 타미루 미니 무산소 허니", "Ethiopia Alo Tamiru Mini Anaerobic Honey", 0, E, "무산소, 허니"),
 ("browncherry", "136"): ("에티오피아 타미루 칠라카 내추럴", "Ethiopia Tamiru Chilaka Natural", 0, E, "내추럴"),
 ("browncherry", "133"): ("에티오피아 칠라카 타미루 클래식 허니", "Ethiopia Chilaka Tamiru Classic Honey", 0, E, "허니"),
 ("browncherry", "145"): ("에티오피아 단체 워시드", "Ethiopia Danche Washed", 0, E, "워시드"),
 ("browncherry", "28"): ("에티오피아 예가체프 코케 허니", "Ethiopia Yirgacheffe Koke Honey", 0, E, "허니"),
 ("browncherry", "99"): ("에티오피아 게이샤 빌리지 수르마 내추럴", "Ethiopia Gesha Village Surma Natural", 0, E, "내추럴"),
 ("alegria", "559"): ("벨라 알레한드리아 게이샤 무산소 워시드", "Colombia Bella Alejandria Geisha Anaerobic Washed", 0, "콜롬비아", "무산소, 워시드"),
 ("alegria", "560"): ("엘 인헤르또 게이샤 워시드", "Guatemala El Injerto Geisha Washed", 0, "과테말라", "워시드"),
 ("alegria", "445"): ("파젠다 몬테 알토 내추럴", "Brazil Fazenda Monte Alto Natural", 0, "브라질", "내추럴"),
 ("alegria", "506"): ("디카페인 E.A 슈가케인 마니살레스", "Colombia Manizales E.A Sugarcane Decaf", 0, "콜롬비아", "디카페인"),
 ("alegria", "138"): ("정글에스프레소", "Jungle Espresso", 1, "브라질, 에티오피아, 과테말라", "펄프드 내추럴, 내추럴, 워시드"),
 ("alegria", "140"): ("메리제인", "Mary Jane", 1, "에티오피아, 코스타리카, 콜롬비아", None),
 ("alegria", "556"): ("오아시스", "Oasis", 1, "케냐, 에티오피아, 콜롬비아", None),
 ("alegria", "580"): ("2026 크리스마스 블렌드", "2026 Christmas Blend", 1, "케냐, 에티오피아, 콜롬비아", None),
 ("toldastory", "73"): ("더킹 블렌드", "The King Blend", 1, None, None), ("toldastory", "2"): ("조커 마일드 블렌드", "Joker Mild Blend", 1, None, None),
 ("toldastory", "44"): ("고릴라 다크 블렌드", "Gorilla Dark Blend", 1, None, None), ("toldastory", "74"): ("보란듯이 블렌드", None, 1, None, None),
 ("toldastory", "56"): ("후크 다크 블렌드", "Hook Dark Blend", 1, None, None),
 ("toldastory", "150"): ("베트남 푼 엑셀사 무산소 내추럴", "Vietnam Pun Excelsa Anaerobic Natural", 0, "베트남", "무산소, 내추럴"),
 ("toldastory", "147"): ("에티오피아 시다모 벤사 보데 바샤 베켈레 내추럴", "Ethiopia Sidamo Bensa Bode Basha Bekele Natural", 0, E, "내추럴"),
 ("toldastory", "146"): ("에티오피아 예가체프 게뎁 초르소", "Ethiopia Yirgacheffe Gedeb Chorso", 0, E, "워시드"),
 ("toldastory", "96"): ("콜롬비아 후일라 디카페인", "Colombia Huila Decaf", 0, "콜롬비아", "디카페인"),
 ("blackroad", "620"): ("내추럴 커피", "Ethiopia Shantawene G1 Natural", 0, E, "내추럴"), ("blackroad", "630"): ("깨끗한 커피", "Ethiopia Guji Haro Wachu G1 Washed", 0, E, "워시드"),
 ("blackroad", "77"): ("건강한 커피", "Ethiopia Guji Haro Wachu G1 Washed Medium Roast", 0, E, "워시드"), ("blackroad", "108"): ("게이샤 커피", "Geisha Blending", 1, "에티오피아, 파나마", None),
 ("blackroad", "1211"): ("달콤한 커피", "Colombia Guatemala Washed Blend", 1, "콜롬비아, 과테말라", "워시드"), ("blackroad", "476"): ("고소한 커피", "Brazil BLASER Natural", 0, "브라질", "내추럴"),
 ("blackroad", "557"): ("디카프 커피", "Colombia La Cristalina Sugar Cane EA Decaf", 0, "콜롬비아", "디카페인"),
}
text = lambda raw: re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", "\n", re.sub(r"(?s)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", raw)))))
number = lambda u: re.search(r"/(\d+)/category|idx=(\d+)", u)
two = lambda s: [float(x) for x in re.findall(r"[\d.]+", s)][:2]
clock = lambda s: [int(a) * 60 + int(b) for a, b in re.findall(r"(\d):(\d\d)", s)]


def browncherry(t):
    m = re.search(r"핸드드립 (?:(\d+)~)?(\d+)g · 물 (\d+)°C · 1:(\d+)(?:\(총 약 (\d+)g\))? · (\d)분 (\d+)초~(\d)분 (\d+)초 추출", t)
    if not m: return []
    lo, d, c, x, w, a, b, e, f = [v and int(v) for v in m.groups()]; made = w or d * x
    return [(F("드리퍼", d, made, [c, c], [a * 60 + b, e * 60 + f], []) | dict(ratio=f"1:{x}") | (dict(note=f"원두는 {lo}~{d}g 범위") if lo else {}), m[0] + ("" if w else f" ⟨{d}g × {x} = {made}g⟩"))]


def alegria(t):
    if m := re.search(r"DOSING\nAbout (\d+)g\nEXTRACT TIME\n(\d+) - (\d+)s\nTEMPERATURE\n([\d. -]+)°C\nEXTRACT\n(\d+) - (\d+)g", t): return [(esp(int(m[1]), [int(m[5]), int(m[6])], [int(m[2]), int(m[3])], two(m[4])), m[0])]
    m = re.search(r"HOT / ICED?\nTOOL\nHario Neo\nBEAN\n(\d+)g? / (\d+)g\nEXTRACT TIME\n([\d: -]+?)(?: / ([\d: -]+))?\nTEMPERATURE\n(\d+) - (\d+)°C\nEXTRACT\n(\d+) - (\d+)g / \+(\d+)g ICE in server", t)
    if not m: return []
    c = [int(m[5]), int(m[6])]; out = f"추출량은 {m[7]}~{m[8]}g(원문 표기 EXTRACT)"   # 붓는 물이 아니라 추출량으로 읽히므로 물의 양으로 적지 않는다
    return [(F("하리오 네오", int(m[1]), None, c, clock(m[3]), []) | dict(note=out), m[0]), (F("하리오 네오 (아이스)", int(m[2]), None, c, clock(m[4]) if m[4] else None, []) | dict(note=f"서버에 얼음 {m[9]}g을 담아 놓고 추출한다"), m[0])]


def blackroad(t):
    m = re.search(r"Dosing\n(\d+)g\nExtraction\n(\d+)g(?: · (\d+)–(\d+)초)?\nHot\nWater (\d+)(?:ml|g)\nIce\nWater (\d+)(?:ml|g)", t)
    return [(esp(int(m[1]), [int(m[2])] * 2, [int(m[3]), int(m[4])] if m[3] else None, note=f"아메리카노는 뜨거운 물 {m[5]}g, 아이스는 물 {m[6]}g에 더한다"), m[0])] if m else []


def toldastory(pages):
    """원두마다가 아니라 로스터가 도구마다 하나씩 적은 안내다."""
    e, v, k = (next(t for u, t in pages.items() if f"/{n}/" in u) for n in (1064, 1065, 1066)); cut = lambda t, a, b: t[t.index(a):t.index(b)]
    e, v, k = cut(e, "도징량", "추출 비율"), cut(v, "원두량", "비밀번호"), cut(k, "원두량", "비밀번호")
    need = lambda t, *w: [x for x in w if x not in t] and sys.exit(f"톨드어스토리 안내가 달라졌습니다: {w}")
    need(e, "18–20g", "30–50g", "27–30초", "91–93℃"); need(v, "HOT 15g", "90–93℃", "불림\n30g", "약 40초", "1차\n50g", "30초 정도", "2차\n100g", "20초 기다", "3차\n100g", "추출량이 200g"); need(k, "25–30g", "120–150g", "87–90℃", "40–50g", "1차\n100g", "2차\n70g", "약 20초 후", "3차\n30g")
    S = lambda *rows: [dict(t=0 if i == 0 else None, to_g=g, label=l) for i, (g, l) in enumerate(rows)]
    return [(F(V, 15, 280, [90, 93], None, [], True) | dict(steps=S((30, B), (80, "40초 뒤에 붓기"), (180, "30초 뒤에 굵게 붓기"), (280, "20초 뒤에 굵게 붓기")), note="약하게 볶은 원두에 권한다. 추출량이 200g쯤 되면 드리퍼를 내린다. 아이스는 원두 18~20g"), v),
            (F("칼리타", 25, 250, [87, 90], None, [], True) | dict(steps=S((50, B), (150, "가장 높이 부풀었을 때 붓기"), (220, "20초 뒤에 붓기"), (250, "20초 뒤에 굵고 천천히 붓기")), note="중간보다 강하게 볶은 원두에 권한다. 도자기 드리퍼. 원두는 25~30g, 뜸 물은 40~50g 범위. 추출량이 120~150g이 되면 드리퍼를 내린다"), k),
            (esp(18, [30, 50], [27, 30], [91, 93], note="원두는 18~20g 범위. 기본은 1:2 비율"), e)]


def main(folder):
    folder = Path(folder); M = json.loads((folder / "map.json").read_text(encoding="utf-8")); out, seen = [], set()
    for shop, urls in M.items():
        raw = {u: (folder / f).read_text(encoding="utf-8") for u, f in urls.items()}; T = {u: text(r) for u, r in raw.items()}; common = toldastory(T) if shop == "toldastory" else None
        for u in urls:
            n = number(u); n = n and (n[1] or n[2]); key = (shop, n)
            if key not in BEANS or key in seen or not n: continue
            got = common or {"browncherry": browncherry, "alegria": alegria, "blackroad": blackroad}[shop](T[u]); ko, en, blend, origin, process = BEANS[key]
            if not got: sys.exit(f"추출법을 읽지 못했습니다: {ko}")
            rs = []
            for r, ev in got:
                ev = re.sub(r"(\d)–(\d)", r"\1~\2", ev); ev = re.sub(r"\b(\d):(\d\d)\b", r"\1분 \2초", ev).replace(" - ", "~") if shop == "alegria" else ev
                if not evidence_ok(r, ev): sys.exit(f"원문에 없는 숫자가 있습니다: {ko} {r}")
                rs.append(r | {"_ev": ("[로스터 공통 안내] " if common else "") + re.sub(r"\s*\n\s*", " / ", ev).strip()} | ({"_common": True} if common else {}))
            seen.add(key); name, name_en = SHOPS[shop]
            out.append(dict(roaster=name, roaster_ko=name, roaster_en=name_en, name=ko, name_ko=ko, name_en=en, kind="블렌드" if blend else "싱글오리진", origin=origin, process=process, ended=ended(raw[u]), url=u, also=[], channel="로스터 공식 사이트(공통 추출 안내)" if common else "로스터 공식 사이트", recipes=rs, checked="2026-12-29"))
    if miss := set(BEANS) - seen: sys.exit(f"페이지가 없습니다: {miss}")
    (HERE / "korea_more.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for p in main(sys.argv[1]): print(p["roaster"], p["name"], p["ended"], [(r["tool"], r["dose_g"], r["water_g"], r["yield_g"], r["temp_c"], r["time_s"]) for r in p["recipes"]])
