"""추출법을 공개하지 않은 국내 원두의 이름표를 만든다. 이름으로 찾거나 봉투를 찍었을 때 어떤 원두인지 알려 주고, 추천 레시피로 잇는 데 쓴다.
실행: python ingest/korea_names.py <수집 폴더>  → ingest/korea_names.json(받아 둔 판매 페이지에서 뽑은 이름)
      python ingest/korea_names.py             → data/names.json(위의 것 + korea_brands.json, 목록에 이미 있는 원두는 뺀다)
이름과 판매 주소만 옮기고, 추출법이 있는 것처럼 보이게 하지 않는다. 산지와 가공은 이름에 적힌 것만 쓴다."""
import hashlib, html, json, re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
import korea_all as K, korea_name as N

HOST = {"haneulaecoffee.com": "하늘에커피", "hytte.co.kr": "히떼 로스터리", "anthracitecoffee.com": "앤트러사이트", "penielcompany.com": "브니엘 커피로스터스", "cremacosta.com": "크레마코스타", "www.protokoll.kr": "프로토콜 로스터스", "tailorcoffee.com": "테일러커피", "standingcoffee.co.kr": "스탠딩커피",
        "www.countryside.co.kr": "컨트리사이드", "inthemass.com": "인더매스", "localcoffee.co.kr": "로컬커피 로스터스", "coffeetemple.co.kr": "커피템플", "180coffee.com": "180커피로스터스", "roastery.co.kr": "커피볶는집", "dohwa-apartment.com": "도화아파트먼트", "www.achromatic.kr": "애크로매틱 커피 컴퍼니", "coffeehanyakbang.com": "커피한약방", "www.gangyeulcoffee.com": "간결 커피 로스터스"}
EN = {"하늘에커피": "Haneulae Coffee", "히떼 로스터리": "Hytte Roastery", "앤트러사이트": "Anthracite Coffee", "크레마코스타": "Crema Costa", "테일러커피": "Tailor Coffee", "커피템플": "Coffee Temple", "커피한약방": "Coffee Hanyakbang"}
SAME = {"컨트리사이드 커피": "컨트리사이드", "한국맥널티": "맥널티커피", "TANAT": "타낫"}
CALL = {"1kg커피": "1킬로커피"}   # 공식 사이트가 쓰는 이름. 원두 번호는 저장한 원두와 이어지도록 앞의 이름으로 만든다
# 원두가 아닌 것: 믹스, 분말, 캔, 잔, 도구, 묶음
NOT = re.compile(r"(?i)\d+\s*(?:개입|ea\b|ml|매\b|개\b|카톤)|분말|분쇄|믹스(?!드)|병커피|핸드드립 커피|하드\s?(?:POD|파드)|안캅|통후추|칠링락|퍽 스크린|테이스팅 프로그램|컬렉션|콜렉션|번들|instant|원두 시리즈|브라질 시리즈|에스프레소의 과학|아이브루|스테비아|헤이즐넛향|\bPOD\b|위클리|월픽")
BLEND = re.compile(r"(?i)블렌드|블렌딩|블랜드|blend")
SIGN = re.compile(r"(?i)블렌드|블렌딩|블랜드|blend|디카페인|디카프|decaf|게이샤|게샤|geisha|에스프레소|예가체프|워시드|내추럴|네추럴|허니")
# 이름만 보아서는 원두인지 알 수 없어 판매 페이지를 보고 고른 것
PICK = {k: set(v.split("/")) for k, v in {
    "프릳츠": "올드독/잘 되어 가시나/서울 시네마/Herbazu San Roque Natural/Herbazu Villa Sarchi Semi Washed/Avatara Pantan Musara Natural/Sidama Bensa Murago Honey", "앤트러사이트": "버터 팻 트리오/공기와 꿈/히스토리 미스터리/파블로 네루다/나쓰메 소세키 夏目漱石/윌리엄 블레이크",
    "히떼 로스터리": "굿데이/굿데이 다크/리볼브/포스트업", "빈프로젝트": "타이거펀치 하우스/다크나이트 하우스/블랙슈가 하우스", "벙커컴퍼니": "벙커 #3 와이니 베리/벙커 #8 비터 스위트/벙커 #8.5 버터리", "브니엘 커피로스터스": "젠틀레인/마이 로맨스/블랙 오르페우스/시네마 파라디소/라운드 미드나잇/올 블루스/데사피나도",
    "UFO 커피로스터스": "첫사랑/문방구/해먹/캠프파이어/스노클/트램폴린", "원더월 커피 로스터스": "TYPE C/TYPE B/TYPE M/TYPE D/트랙 1번/트랙 2번/트랙 4번/트랙 5번", "나무사이로": "라스아카시아스 파라이네마/숨,결/라까예릴레스 산이시드로", "스텝로스터리": "굿모닝/올드타운/허클베리/하드워커",
    "오이르 로스터스": "분홍달/고독/밀밭/아리차 G1 네추럴", "말릭커피": "그린 애플 쥬스/로지 체리/민트 초코/자스민 워터", "커피루소": "밸런스/NEW 시그니처 브루잉/시그니처 브루잉", "커피템플": "보장된 미래 / 커피템플/노스탤지어", "크레마코스타": "오피스하우스블랜딩/하우스블랜딩/에디오피아 에가체프 G1", "로컬커피 로스터스": "시그니처 D/시그니처 S/시그니처 A",
    "해월커피": "아키니 이모네 상큼한 체리/타미루 삼촌네 달콤한 포도/피터슨 아저씨네 향긋한 꽃다발", "하우트 커피컴퍼니": "그라운드 블랜딩/뉴월드/프리미엄", "그럼블 커피로스터스": "모노톤/오드아이/매뉴얼", "안녕 가비 커피로스터스": "안녕잠비/라이카의 여름/릴리슈슈", "그린마일커피": "송버드/모노그램/올드스쿨", "딥블루레이크": "다크딥 블랜딩", "가치커피": "튜브앤랙/허브 가든",
    "막스로스터스": "멜팅 버건디/피치베리 넘버5", "무우수 커피 로스터스": "라즈베리숲/살구오름", "언더빈": "가을한줌/피크닉", "커네스 브루잉 스팟": "레몬 트리/오렌지 블라썸", "킨 커피": "No.1 Classic/No.2 Mellow", "피어 커피로스터스": "피어투피어/엘 카미노", "도화아파트먼트": "시그니처 도화", "노스모크위드아웃파이어": "리치넥터", "스탠딩커피": "진양조",
    "루베르 로스터리": "Facet: 프루티 vs 플로럴", "존스몰 로스터리": "스트로베리 스플래쉬", "커넥츠커피": "블루밍 피치", "코스피어": "드링커블", "언더독 커피": "신촌 블루스", "뉴웨이브 커피로스터스": "하이랜드 밸리", "알렉스더커피": "알렉세이션", "수수커피": "파젠다 파세이오", "웹커피": "핑크폼", "1kg커피": "엘 살바도르 SHG", "웨이브온 커피": "풀문커피",
    "카페뮤제오": "라바짜 골드 셀렉션 (원두)/일리 다크빈 (원두)/일리 미디엄빈 (원두)/무세띠 로사"}.items()}
SEEN = {"베르크 로스터스|Baby Blend", "베르크 로스터스|Haus Blend", "프로토콜 로스터스|BLEND 푸릇", "프로토콜 로스터스|Blend Super Normal", "한국커피|Strong Blend", "한국커피|콜롬비아 디카페인", "180커피로스터스|디카페인 블렌드 커피 다크 율", "180커피로스터스|디카페인 블렌드 커피 율", "노스모크위드아웃파이어|에티오피아 게뎁 우리", "센터커피|콜롬비아 그란자 라 에스페란자 세로 아줄 게이샤 허니", "센터커피|Friday", "센터커피|Icebreaker", "센터커피|May Day", "이코복스커피|Jazz"}   # 이름을 조금 다르게 적었을 뿐 목록에 이미 있는 원두
CHAIN = set("이디야/할리스/투썸플레이스/엔제리너스/파스쿠찌/던킨/탐앤탐스/카페베네/커피빈/폴 바셋/팀홀튼/블루보틀/피츠커피/갓볶은메가커피".split("/"))   # 핸드드립으로 내리는 방법을 공식으로 알리지 않았거나 원문을 확인하지 못한 프랜차이즈는 넣지 않는다. 알린 곳(스타벅스, 커피명가, 전광수커피, 유동커피)은 korea_chains.py에 추출법과 함께 있다
BRAND = {"일리": "illy", "라바짜": "Lavazza", "무세띠": "Musetti", "다비도프": "Davidoff"}   # 여러 회사 원두를 파는 곳의 상품은 만든 회사 이름으로 적는다


def page(f):
    """받아 둔 판매 페이지 하나에서 원두 이름만. 원두가 아니면 None."""
    raw = f.read_text(encoding="utf-8", errors="ignore")
    if f.parent.name == "koke":
        t = html.unescape(re.search(r"<title>([^<]*)", raw)[1]).replace(" | 코케 홈카페", "")
        if " - " not in t or not N.bean(t): return None
        name, ro = t.rsplit(" - ", 1); return dict(host="koke", url=f"https://www.koke.kr/products/{f.stem.split('_')[-1]}", title=name.strip(), ro=ro.strip(), en=None, ended="중지" in name or "일시 품절" in raw)
    host = f.parent.name; m = re.match(r"<!--(.*?)-->", raw); t = K.title(raw)
    if not m or not t or host == "thebarn.kr" or not N.bean(t) or N.GOODS.search(t): return None
    ko, en = K.S.ROASTERS.get(host, (host, None))
    if host == "unspecialty.com": r = re.match(r"\[([^\]]+)\]", t); ko, en = (r[1], K.S.UNS_ROASTERS.get(r[1])) if r else (host, None); t = re.sub(r"\s*\([^)]*블렌드\)", "", t)
    return dict(host=host, url=re.sub(r"\?icid=[^&]*$", "", m[1]), title=t, ro=ko, en=en, ended=K.ended(raw))


def neat(name, ro):
    name = re.sub(r"\(홀빈\)|\(원두\)|\s홀빈$|맥널티(?=\s)|행복을주는커피|\(20\d\d.*$|\(2025 옥션랏.*$", " ", name)
    name = re.sub(r"\s*\((?:[^()]|\([^()]*\))*,(?:[^()]|\([^()]*\))*\)?$", "", name)   # 뒤에 붙은 맛 낱말
    name = re.sub(rf"^(?:180커피로스터스|펠트커피|{re.escape(ro)})\s+|\s*/ 커피템플$|^New (?=케냐)|_.*$" if "Espresso Blend_" not in name else r"^Espresso Blend_", "", name.strip())
    return re.sub(r"\s+", " ", re.sub(r"블랜드|블랜딩", "블렌드", name)).strip(" -_,·")


def pull(folder):
    fs = [*sorted((folder / "full").glob("*/*.html")), *sorted((folder / "koke").glob("products_*.html"))]; out = {}
    with ProcessPoolExecutor(12) as ex: rows = [x for x in ex.map(page, fs, chunksize=25) if x]
    for x in rows:
        ro = HOST.get(x["host"], x["ro"]); ro = SAME.get(ro, ro); ro = K.ALIAS.get(ro, ro); ko, en = N.names(x["title"], x["ro"], x["en"])
        if f := K.FIX.get(f"{ro}|{ko or en}".replace(",", "").lower()): ko, en = (f.split("|") + [None])[:2]
        n = ko or en or ""; picked = n in PICK.get(ro, ())
        if ro == "unspecialty.com" or not picked and (NOT.search(n) or not (SIGN.search(n) or any(o in n for o in N.ORI) or N.origin(n))): continue
        if b := next((b for b in BRAND if n.startswith(b + " ")), None): ro, n = b, n[len(b):].strip()
        name = neat(n, ro); key = (ro, K.same(name))
        if len(name) < 2 or name in ("블렌드", "디카페인", "디카프"): continue
        y = out.setdefault(key, dict(roaster_ko=ro, roaster_en=x["en"] or K.RO.get(ro) or EN.get(ro) or BRAND.get(ro), name_ko=name, name_en=en if ko else None, ended=True, url=x["url"], checked="2026-12-23"))
        if y["ended"] and not x["ended"]: y |= dict(ended=False, url=x["url"])
    return sorted(out.values(), key=lambda x: (x["roaster_ko"], x["name_ko"]))


def build():
    load = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else []; C = load(HERE.parent / "data" / "catalog.json"); squeeze = lambda s: re.sub(r"커피로스터스|로스터스|로스터리|커피컴퍼니|커피|\s", "", s or "")
    known = {squeeze(p["roaster_ko"]): (p["roaster_ko"], p["roaster_en"] if p.get("roaster_en") else None) for p in C if p["country"] == "KR"}; have = {(squeeze(p["roaster_ko"]), K.same(n)) for p in C for n in (p["name_ko"], p["name"], *(p.get("aka") or [])) if n}; urls = {u for p in C for u in (p["url"], *p.get("also", []))}; out = {}
    for x in load(HERE / "korea_brands.json") + load(HERE / "korea_names.json") + load(HERE / "korea_shops_names.json"):
        ro, en = known.get(squeeze(x["roaster_ko"]), (x["roaster_ko"], None)); n = x["name_ko"]; k = (squeeze(ro), K.same(n)); ro = CALL.get(ro, ro)
        if ro in CHAIN or (squeeze(ro), k[1]) in have or k in out or x["url"] and x["url"] in urls or f"{ro}|{n}" in SEEN: continue
        t = f"{n} {x.get('name_en') or ''}"; blend = x.get("kind") == "블렌드" or bool(BLEND.search(t)); o = x.get("origin") or (None if blend else N.origin(n, x.get("name_en") or ""))
        out[k] = dict(id="nm-" + hashlib.sha1("|".join(k).encode()).hexdigest()[:8], roaster=ro, roaster_ko=ro, roaster_en=x.get("roaster_en") or en, country="KR", name=x.get("name_en") or n, name_ko=n, name_en=x.get("name_en"), kind=x.get("kind") or ("블렌드" if blend else "싱글오리진" if o else None), origin=o, process=x.get("process") or N.process(t), notes=None, ended=x["ended"], url=x["url"], checked=x["checked"], channel="판매 페이지", recipes=[], **({"aka": x["aka"]} if x.get("aka") else {}))
    v = list(out.values()); assert len({x["id"] for x in v}) == len(v); return v


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); put = lambda p, v: p.write_text(json.dumps(v, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    if len(sys.argv) > 1: put(HERE / "korea_names.json", v := pull(Path(sys.argv[1]))); print("판매 페이지에서", len(v))
    put(HERE.parent / "data" / "names.json", v := build()); print("이름표", len(v), "로스터", len({x["roaster_ko"] for x in v}), "판매 중", sum(not x["ended"] for x in v))
