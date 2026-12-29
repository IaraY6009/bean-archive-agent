"""2026-12-29에 더한 국내 로스터 셋(블랙업커피, 빌리프커피로스터스, 댑스커피). 실행: python ingest/korea_new.py <수집 폴더>  → ingest/korea_new.json(맛과 원두).
블랙업커피는 추출법이 상세 그림에만 있어 그림을 눈으로 읽고 표로 옮겼고, 나머지 둘은 페이지 글에서 뽑는다. 파일 첫 줄은 <!--주소-->다."""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from korea import B, F, P, V, evidence_ok
from korea_more import clock, text, two
from korea_sites import esp
from server.sale import ended
from server.taste import kinds
from unspecialty import same

DAY, UFO, OREA = "2026-12-29", "UFO 드리퍼", "오레아 V4"
mmss = lambda s: f"{s // 60}:{s % 60:02d}"
tasted = lambda ns: {"notes": ns[:6], "kinds": list(dict.fromkeys(k for n in ns for k in kinds(n)))}


def pour(tool, dose, temp, ek, c40, every, end, ratio, to, *, note=None, said=None, head="", loose=None):
    """그림의 표 한 장. every는 물을 붓는 간격(초), None이면 물이 빠질 때마다 붓는다."""
    at = [i * every if every else (0 if i == 0 else None) for i in range(len(to))]
    grind = loose or ", ".join(([f"코만단테 {c40}클릭"] if c40 else []) + [f"EK43s {ek}"])
    ev = f"{head or tool} / 커피양 {dose}g / 물 온도 {said or f'{temp}도'} / 분쇄도 {loose or f'EK43s {ek}' + (f', 코만단테 C40 {c40} clicks' if c40 else '')} / 추출 시간 {f'{every}초마다' if every else '베드에 물이 빠질 때마다'} 물 붓기, {mmss(end)} 전후 / 추출 비율 1:{ratio} / 누적 주입 {' > '.join(f'{g}g' for g in to)}"
    if every: ev += f" ⟨{', '.join(f'{a}초' for a in at)}⟩"
    return F(tool, dose, to[-1], [temp, temp], [end, end], [(a, g, B if i == 0 else P if every else "물이 빠지면 붓기") for i, (a, g) in enumerate(zip(at, to))]) | dict(grind=grind) | (dict(note=note) if note else {}), "[상세 이미지] " + ev


def shot(temp, t, y, ek="1.7-2.0"):
    return esp(18, y, t, [temp, temp]) | (dict(grind=f"EK43s {ek}") if ek else {}), f"[상세 이미지] Espresso Recipe / 커피양 18g / 물 온도 {temp}도 / " + (f"분쇄도 EK43s {ek} / " if ek else "") + f"추출 시간 {t[0]}-{t[1]}초 / 추출량 {y[0]}-{y[1]}g"


G6765, G4676 = [60, 130, 190, 240], [40, 100, 170, 230]
v2 = lambda temp, ek, c40, every, end, to=G6765, ratio=16, dose=15, size="02", name="6765", **k: pour(V, dose, temp, ek, c40, every, end, ratio, to, head=f"HARIO V60 {size} 레시피 ({name} 레시피)", **k)
def ufo15(v60, every=30, own=None):
    """V60보다 1도 낮고 살짝 굵게라고 적은 UFO 드리퍼 15g."""
    return pour(UFO, 15, own or v60 - 1, None, None, every, 180, 15, [45, 90, 135, 180, 225], loose="V60보다 살짝 굵게", said=None if own else f"V60을 기준으로 1도 낮춰주세요 ⟨{v60}도 - 1도 = {v60 - 1}도⟩", note="4, 5번째 물은 가운데에만 붓는다")
ufo10 = lambda ek="12.5-13", c40="25-28", loose=None: pour(UFO, 10, 93, ek, c40, 35, 180, 17, [40, 90, 130, 170], loose=loose)
orea = lambda ek="11.7-12", c40="22-25": pour(OREA, 15, 93, ek, c40, None, 150, 16, G6765, said="93도(마지막 푸어만 89도)", note="마지막 물만 89도로 붓는다")
THIN = "물을 {}g{} 더해 입맛에 맞춘다"
def daily(temp, ek, c40, thin=True): return v2(temp, ek, c40, 30, 105, [40, 100, 180], 10, 18, "01", "468", note="가운데 위주로 천천히, 가늘게 붓는다" + (". 추출한 뒤 " + THIN.format(60, " 이상") if thin else ""))
JOURNEY = lambda v, o=orea, u=ufo10: [v, o(), u()]

# 상품 번호: (한글 이름, 영문 이름, 블렌드인가, 원산지, 가공, 컵 노트, 추출법)
BLACKUP = {
 "333": ("네로 블렌드", "Nero Blend", 1, "과테말라, 케냐, 콜롬비아, 브라질", None, "초콜릿, 견과류, 달콤한 여운, 좋은 밸런스", [daily(85, "13", "29-31"), shot(91, [27, 30], [36, 40])]),
 # 모노의 코만단테 칸은 '33-55 clicks'로 적혀 있어(오타로 보임) 옮기지 않는다
 "631": ("모노 블렌드", "Mono Blend", 1, "브라질, 에티오피아", None, "다크초콜릿, 헤이즐넛, 흑설탕", [v2(83, "14", None, 30, 95, [60, 180], 12, 18, "01", "612", note="가운데 위주로 천천히, 가늘게 붓는다. 추출한 뒤 " + THIN.format(60, " 이상")), shot(91, [27, 30], [34, 36])]),
 "1137": ("성수스웨이 블렌드", "Seongsu Sway Blend", 1, "과테말라, 에티오피아, 콜롬비아, 브라질", None, "밀크초콜릿, 카라멜, 베리, 좋은 밸런스, 라운드", [daily(85, "12.7-13", "27-30"), shot(92, [25, 27], [36, 40], None)]),
 "1365": ("네로 쥬시 블렌드", "Nero Juicy Blend", 1, "케냐, 에티오피아", None, "플로럴, 베리, 시트러스, 화이트 초콜릿", [v2(88, "13", "24-25", 40, 140, G4676, "12.7", 18, "01", "4676", note="가운데 위주로 천천히, 가늘게 붓는다. 추출한 뒤 " + THIN.format(30, " 정도")), shot(91, [27, 30], [36, 40])]),
 "1273": ("콜롬비아 후일라 산 아구스틴 디카페인 E.A", "Colombia Huila San Agustin Decaf E.A", 0, "콜롬비아", "워시드, 디카페인", "밀크초콜릿, 당밀, 카라멜, 토피넛", [daily(90, "13", "29-31", False), shot(91, [24, 27], [36, 40])]),
 "1168": ("에티오피아 알로 74158 DJ1 워시드", "Ethiopia Alo 74158 DJ1 Washed", 0, "에티오피아", "워시드", "화이트 플로럴, 라즈베리, 복숭아, 새콤달콤한, 우아한", [v2(92, "11-11.5", "23-25", 30, 135), ufo15(92)]),
 "1339": ("인도네시아 가요 아바타라 풀리 워시드", "Indonesia Gayo Avatara Fully Washed", 0, "인도네시아", "워시드", "대추야자, 자두, 레드 커런트, 스파이시", [v2(89, "12", "21-22", 40, 160), ufo15(89)]),
 "1343": ("에티오피아 시다마 아르베고나 부르사 피베리 내추럴", "Ethiopia Sidama Arbegona Bursa Peaberry Natural", 0, "에티오피아", "내추럴", "와이니, 말린 무화과, 자두캔디, 크림", [v2(91, "12.5", "22-24", 40, 130), ufo15(91)]),
 "1350": ("에콰도르 융기야 메호라도 워시드", "Ecuador Yunguilla Mejorado Washed", 0, "에콰도르", "워시드", "플로럴, 청포도, 사과, 레몬필, 레몬그라스", [v2(93, "12", "21-22", 40, 130, ratio=15, dose=16), ufo15(93)]),
 "1367": ("파나마 코토와 라스 브루하스 차키라 내추럴", "Panama Kotowa Las Brujas Chakira Natural", 0, "파나마", "내추럴", "플로럴, 살구, 오렌지, 사과콤포트, 백차", [v2(90, "13", "24-25", 40, 135, ratio=15, dose=16, size="01"), ufo15(90)]),
 "1369": ("코스타리카 코페리베르타드 MC17 밀레니오 내추럴", "Costa Rica Coopelibertad MC17 Milenio Natural", 0, "코스타리카", "내추럴", "천도복숭아, 브라운 슈가, 배, 라운디", [v2(90, "12.5", "22-24", 30, 135, G4676, "14.3", 16, "01", "4676", note="추출한 뒤 " + THIN.format(10, "")), ufo15(90)]),
 "1375": ("온두라스 핀카 미에리시 세로아줄 레드 카투아이 워시드", "Honduras Finca Mierisch Cerro Azul Red Catuai Washed", 0, "온두라스", "워시드", "붉은 사과, 아몬드, 카라멜, 허브", [v2(92, "12", "21-22", 40, 135, [60, 130, 190, 250], "15.6", 16, "01", "6766"), ufo15(92)]),
 "1376": ("콜롬비아 산타 마리아 데 아시스 아란시아타 써멀쇼크 워시드", "Colombia Santa Maria de Asis Aranciata Thermal Shock Washed", 0, "콜롬비아", "워시드", "오렌지 에이드, 파인애플, 레몬그라스, 시소꽃, 레몬필", [v2(88, "12", "21-22", 30, 130, [50, 100, 150, 200], 15, 16, "01", "5555", note="추출한 뒤 " + THIN.format(30, " 정도")), ufo15(88)]),
 "1266": ("페루 핀카 치리로마 게이샤 워시드 누룩 퍼먼테이션", "Peru Finca Chiriloma Geisha Washed Nuruk Fermentation", 0, "페루", "워시드", "청포도, 오렌지 블라썸, 샤인머스캣, 스톤 프룻, 카모마일", [v2(93, "12", "21-22", 30, 150), ufo15(93)]),
 "1161": ("파나마 체바스 넵튠 게이샤 이스트 프로세스 워시드", "Panama Chevas Neptune Geisha Yeast Process Washed", 0, "파나마", "이스트 발효, 워시드", "옐로우 플로럴, 레몬그라스, 오렌지 에이드, 리치, 크리미", [v2(93, "11.3-11.7", "21-23", 30, 135), ufo10(loose="V60보다 살짝 굵게"), ufo15(93, 35, 93)]),
 "1232": ("파나마 알티에리 알레 게이샤 RFF", "Panama Altieri Ale Geisha RFF", 0, "파나마", None, "딸기, 라즈베리, 라벤더, 석류, 자두, 로즈힙", [v2(93, "12-12.3", "20-22", 30, 140), ufo15(93)]),
 "1244": ("파나마 아시엔다 라 에스메랄다 EA12 투마코 카나발 게이샤 내추럴", "Panama Hacienda La Esmeralda EA12 Tumaco Carnaval Geisha Natural", 0, "파나마", "내추럴", "치자꽃, 파인애플, 애플망고, 아카시아 꿀, 복합적인, 실키", JOURNEY(v2(93, "11.7-12", "21-23", 30, 140))),
 "1245": ("파나마 핀카 소피아 게이샤 다크룸 드라잉 내추럴 Poro", "Panama Finca Sophia Geisha Dark Room Drying Natural Poro", 0, "파나마", "내추럴", "프리지아, 망고, 캔털루프 멜론, 트로피컬, 허니, 쥬시", JOURNEY(v2(93, "11.7-12", "21-23", 30, 140))),
 "1258": ("파나마 아부 게이샤 서브머지드 무산소 워시드", "Panama Abu Geisha Submerged Anaerobic Washed", 0, "파나마", "무산소, 워시드", "자스민, 유자, 레몬에이드, 딜, 쥬시, 링거링", JOURNEY(v2(93, "11.7-12", "21-23", 30, 140), lambda: orea("11-11.5", "23-25"))),
 "1275": ("파나마 체바스 프레사 게이샤 이스트 퍼먼테이션 DRD 내추럴", "Panama Chevas Presa Geisha Yeast Fermentation DRD Natural", 0, "파나마", "이스트 발효, 내추럴", "장미, 로즈마리, 레드 와인, 히비스커스, 복합적인", [v2(93, "12-12.3", "20-22", 30, 140, G4676, "15.3", name="4676", note="마지막 물을 70g으로 늘리면 더 부드럽다"), ufo15(93)]),
 "1303": ("파나마 핀카 후루퉁고 게이샤 내추럴", "Panama Finca Jurutungo Geisha Natural", 0, "파나마", "내추럴", "베르가못, 파인애플, 사과 콤포트, 애플망고", JOURNEY(v2(92, "11.5", "20-21", 30, 135))),
 "1304": ("파나마 로스트 오리진 라스 마가리타스 게이샤 116 내추럴", "Panama Lost Origin Las Margaritas Geisha 116 Natural", 0, "파나마", "내추럴", "오렌지 블라썸, 오렌지 에이드, 레몬필, 넥타린, 구아바", JOURNEY(v2(93, "11-11.5", "23-25", 30, 135))),
 "1340": ("파나마 라마스투스 엘리다 아구아카테 게이샤 DRD 내추럴", "Panama Lamastus Elida Aguacate Geisha DRD Natural", 0, "파나마", "내추럴", "자스민, 로즈티, 라즈베리, 복숭아, 아카시아 꿀, 실키", JOURNEY(v2(94, "12", "21-22", 30, 160))),
 "1345": ("콜롬비아 라 인마쿨라다 수단루메 내추럴", "Colombia La Inmaculada Sudan Rume Natural", 0, "콜롬비아", "내추럴", "옐로우 플로럴, 망고, 파파야, 레몬필, 스파이시, 복합적인", [
   (F(UFO, 15, 235, None, [150, 150], [(0, 80, "담가 두기"), (None, 170, "담가 두기"), (None, 235, "스위치를 열고 붓기")]) | dict(grind="코만단테 16-17클릭, EK43s 10", note="UFO 01에 스위치를 끼운다. 1, 2번째 물은 97도, 3번째 물은 85도"),
    "[상세 이미지] 딥다이브 TED'S 레시피 / 드리퍼 UFO 01 + 스위치 / 커피양 15g / 물 온도 97도(1,2차), 85도(3차) / 분쇄도 EK43s 10, 코만단테 C40 MK4 16-17 clicks / 2:30 전후 / 추출 비율 1:15 / 누적 주입 80g(침출) > 170g(침출) > 235g(여과)"), ufo10()]),
}
BELIEF = {  # 상품 번호: (한글 이름, 영문 이름, 블렌드인가, 원산지, 가공)
 "16": ("브라질 파젠다 크루제이루", "Brazil Fazenda do Cruzeiro", 0, "브라질", None), "17": ("에티오피아 시다모 워시드", "Ethiopia Sidamo Washed", 0, "에티오피아", "워시드"),
 "18": ("에티오피아 예가체프 워시드", "Ethiopia Yirgacheffe Washed", 0, "에티오피아", "워시드"), "19": ("온두라스 원두", "Honduras", 0, "온두라스", None), "20": ("페루 원두", "Peru", 0, "페루", None),
 "21": ("코스타리카 원두", "Costa Rica", 0, "코스타리카", None), "22": ("디카페인 커피 원두", "Decaf", 0, None, "디카페인"), "23": ("파나마 원두", "Panama", 0, "파나마", None),
 "24": ("빌리프 블렌드", "Belief Blend", 1, "과테말라, 브라질, 코스타리카, 에티오피아, 온두라스", None)}
DEPTHS = {  # 주소의 이름: (한글 이름, 영문 이름, 원산지, 가공)
 "balance": ("에브리데이 밸런스 블렌드", "Everyday Balance Blend", "브라질, 에티오피아, 과테말라", "내추럴, 워시드"), "nutty": ("딥 파운데이션 블렌드", "Deep Foundation Blend", "과테말라, 브라질, 콜롬비아", "워시드, 내추럴"),
 "business": ("비즈니스 블렌드", "Business Blend", "브라질, 인도, 베트남", "내추럴, 워시드"), "bright": ("브라이트 오차드 블렌드", "Bright Orchard Blend", "에티오피아, 브라질", "워시드, 내추럴"),
 "signature": ("댑스 시그니처 블렌드", "DEPTHS Signature Blend", "콜롬비아, 에티오피아, 브라질, 과테말라", None)}
flat = lambda s: re.sub(r"\s*\n\s*", " / ", s).replace("–", "-").strip()


def belief(t):
    if m := re.search(r"COFFEE\n(\d+)g\nYIELD\n(\d+)g\nTEMP\n([\d–]+)℃\nTIME\n(\d+)–(\d+)s", t): rs = [(esp(int(m[1]), [int(m[2])] * 2, [int(m[4]), int(m[5])], two(m[3])), flat(m[0]))]
    else:
        m = re.search(r"COFFEE\n(\d+)g\nWATER\n(\d+)g\nTEMPERATURE\n([\d–]+)℃\nTIME\n([\d:]+–[\d:]+)", t); mid = "중간(Medium) 분쇄도" in t
        rs = [(F("드리퍼", int(m[1]), int(m[2]), two(m[3]), clock(m[4]), []) | dict(grind="중간" if mid else None), flat(m[0]) + (" / 중간(Medium) 분쇄도" if mid else ""))]
    notes = re.findall(r"\n0[1-4]\n([^\n]+)", t[t.index("TASTING NOTES"):])[:4]
    return rs, notes


def depths(t):
    m = re.search(r"핸드드립 \(V60\)\n원두 ?/? ?\n?물\n(\d+)g ?/? ?\n?(\d+)ml\n온도·시간\n([\d–]+)℃ ?/? ?\n?(\d:\d\d)\n02\n에스프레소\n도징·추출\n(\d+)–(\d+)g → (\d+)–(\d+)g\n시간\n(\d+)–(\d+)초\n03\n프렌치프레스\n원두 ?/? ?\n?물\n(\d+)g ?/? ?\n?(\d+)ml\n침지\n(\d)분", re.sub(r"\n/\n?|/\n", "\n", t))
    n = [int(x) if x.isdigit() else x for x in m.groups()]; ev = "[로스터 공통 안내] " + flat(m[0]); c = {"_common": True}
    return [(F(V, n[0], n[1], two(n[2]), clock(n[3]) * 2, []) | c | dict(grind="중간"), ev), (esp(n[4], [n[6], n[7]], [n[8], n[9]], note=f"원두는 {n[4]}~{n[5]}g 범위") | c | dict(grind="곱게"), ev),
            (F("프렌치프레스", n[10], n[11], None, [n[12] * 60] * 2, []) | c | dict(grind="굵게"), ev)], re.findall(r"\n#([^\n]+)", t)[:3]


def main(folder):
    raw = {}
    for f in Path(folder).glob("*.html"):
        s = f.read_text(encoding="utf-8")
        if m := re.match(r"<!--(.*?)-->", s): raw[m[1]] = s
    out, taste = [], {}
    def add(ko_shop, en_shop, url, row, rs, notes):
        ko, en, blend, origin, process = row; got = []
        for r, ev in rs:
            if not evidence_ok(r, ev): sys.exit(f"원문에 없는 숫자가 있습니다: {ko} {r} {ev}")
            got.append(r | {"_ev": ev})
        out.append(dict(roaster=ko_shop, roaster_ko=ko_shop, roaster_en=en_shop, name=ko, name_ko=ko, name_en=en, kind="블렌드" if blend else "싱글오리진", origin=origin, process=process, ended=ended(raw[url]), url=url, also=[], channel="로스터 공식 사이트", recipes=got, checked=DAY))
        taste[f"{ko_shop}|{same(ko)}"] = tasted(notes)
    find = lambda rx: next((u for u in sorted(raw) if re.search(rx, u)), None) or sys.exit(f"페이지가 없습니다: {rx}")
    for n, (*row, notes, rs) in BLACKUP.items(): add("블랙업커피", "Blackup Coffee", find(rf"blackupcoffee\.com/product/.*/{n}/|blackupcoffee\.com.*product_no={n}\b"), row, rs, notes.split(", "))
    for n, row in BELIEF.items(): u = find(rf"beliefcoffee\.com/shop/\?idx={n}$"); add("빌리프커피로스터스", "Belief Coffee Roasters", u, row, *belief(text(raw[u])))
    for n, (ko, en, o, p) in DEPTHS.items(): u = find(rf"depthscoffee\.com/product-{n}\.html"); add("댑스커피", "Depths Coffee", u, (ko, en, 1, o, p), *depths(text(raw[u])))
    (HERE / "korea_new.json").write_text(json.dumps({"taste": taste, "new": out}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); return out, taste


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); P_, T_ = main(sys.argv[1])
    for p in P_: print(p["roaster"], p["name"], p["ended"], T_[f"{p['roaster']}|{same(p['name'])}"], [(r["tool"], r["dose_g"], r["water_g"], r["yield_g"], r["temp_c"], r["time_s"], r["grind"]) for r in p["recipes"]])
