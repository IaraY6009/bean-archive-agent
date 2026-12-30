"""국내 로스터 공식몰에서 원두 이름을 모은다. 추출법은 옮기지 않고 이름, 로스터, 판매 주소만 쓴다(names.json의 재료).
실행: python ingest/korea_shops.py get <수집 폴더> [주소 ...]  → 공식몰(korea_shops.json)의 원두 페이지를 받는다. 한 곳에 1초 한 번, 그만하라는 응답이 오면 멈춘다
      python ingest/korea_shops.py <수집 폴더>              → ingest/korea_shops_names.json
이름만으로 원두인지 알 수 없는 것은 판매 페이지를 보고 KEEP에 적은 것만 넣는다."""
import collections, hashlib, html, json, re, sys, time, urllib.parse as U
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
import httpx
import korea_all as K, korea_name as N, korea_names as M
from server.polite import Polite, UA

DAY = "2026-12-30"
SHOPS = json.loads((HERE / "korea_shops.json").read_text(encoding="utf-8"))   # 주소: [로스터, 영문 이름]
bare = lambda h: h.lower().removeprefix("www.")
RO = {bare(h): v for h, v in K.S.ROASTERS.items()} | {bare(h): (ro, None) for h, ro in M.HOST.items()} | {bare(U.urlsplit(u).netloc): tuple(v) for u, v in SHOPS.items()}
GOODS = re.compile(r"(?i)드리퍼|서버|필터|그라인더|머그|텀블러|컵|잔|캡슐|드립-?백|콜드브루|시럽|저울|주전자|케틀|포트|세트|선물|정기|구독|티백|굿즈|에코백|머신|클래스|교육|탬퍼|피처|스푼|원액|스틱|파우더|쿠키|티셔츠|키링|노트|dripper|filter|mug|tumbler|capsule|drip-?bag|cold-?brew|grinder|kettle|gift|set\b")
PRODUCT = re.compile(r"(?i)/product/(?!list|search|recent|compare)|/products/[^/]+|product_no=|branduid=|goodsno=|[?&]idx=\d+|it_id=|/shop_view|/goods/(?:view|goods_view)|/surl/P/|/shop/shopdetail")
LIST = re.compile(r"(?i)/category/|/collections/|cate_no=\d+$|shopbrand|cateCd=|ca_id=|/shop/?$|/shop\?|/store/?$|/coffee/?$|/beans?/?$|/product/list|/\d{1,3}/?$")
BEANS = re.compile(r"(?i)원두|커피|coffee|bean|블렌드|blend|싱글|single|shop|store|전체|all|디카페인|decaf|스토어|상품|product")

# 상품명에서 떼는 판매 문구
CUT = [(re.compile(p), r) for p, r in [
    (r"\s*\(\d[\d,]*원\)|\s*Ⓣ|\s*-?\s*홀 ?빈 ?\((?:분쇄 ?안함|갈지 ?않음)\)|\s*-?\s*분쇄 ?안함$|\s*원두 \d+개$|^\(분쇄\)\s*|^싱글 ?오리진 (?=[가-힣])|[🟠🔵🔴⚫]\ufe0f?\s*|^특허인증 \]\s*", ""),
    (r"^B\)\s*|^B2B(?:/홀빈)?\s*|^사업자\s+|^카페쇼 스페셜 할인\s+|^달빛 (?:싱글 원두 |스페셜티 )?(?!착한)|^ST로스터스\s+|^\d{2,3}\.\s*|^\d{3}\s+(?=파나마|에티오피아)|^new crop 스페셜티(?: ?원두)?-|^햇커피\s+|^햇수확\s+|^100 아라비카 블렌딩\s+|^(?:[A-Z]{1,2}\d(?:-\d)?)\s+(?=[가-힣])|^총각의 산뜻한 원두커피 |^중년의 부드러운 구수한 원두커피 |^유동커피\s+|^스테이위드커피 (?=시즌)|^20\d\d (?=First)|^Perception \(|^디카페인 원두커피 \(.*|^신선 블렌딩 원두커피 ", ""),
    (r"\s*\((?:미디엄|라이트|다크)[^)]*로스트\)|\s*-?\s*\d+월 \d+일 로스팅$|\s*로스팅 후 .*$|\s*\(?VAT ?포함\)?|\s*\(갈지 ?않음\)|\s*갈지 않음$|\s*사업자 특별단가$|\s*사업자 전용$|\s-\s?싱글오리진$|\s*-\s*프리미엄 블렌딩원두$|\s*-\s*스페셜티 블렌딩$", ""),
    (r"\s*(?:고소한|산뜻한|산미적은|산미있는|산미강한|산미없는)(?:맛)?(?= |$)|\s*재구매 많은", ""),
    (r"\s*(?:스페셜티 |프리미엄 )?(?:커피 ?)?원두(?:커피)?(?: 원두상태)?(?: 대용량)?(?: 홀빈)?\s*$|\s*대용량$|\s*홀빈$|\s+커피$", ""),
    (r"(?<=퍼셉션) (.*)\)$", r" \1"), (r"블랜드|블랜딩|블랜딩", "블렌드")]]
# 원두가 아니거나, 글 제목이거나, 특정 손님에게만 파는 것
OUT = re.compile(r"(?i)배송 프로그램|교차선택|만들어 ?보세요|전용 상품|회원전용|위워크|엘리펀트 전용|\bmtl\b|툼바가|커스텀 블렌드|결제|납품|레시피|랜덤|옵션$|시리즈$|원두 -안함|월간연두|사무실 카페|^스타 블렌드|플레이버드?$|커피믹스|커피 믹스|개입$|\+ .*싱글오리진|분말|자사출고용|업소용|\d팩|원두커피 결제|\d+월\)")   # 상품명에 있으면 뺀다
WHOLE = {"beanbrothers.co.kr", "coffeebeankorea.com", "coffeemeup.kr"}   # 새로 받은 것이 모두 글이거나 안내인 곳, 받지 않기로 한 곳
KEEP = {k: set(v.split("/")) for k, v in {
    "304커피로스터스": "짙은/화려한", "502커피로스터스": "클래식/워커스/웰컴/필로우/BLUES 블루스/러브 액츄얼리/젠틀", "나무사이로": "집으로 회사로/PiCK! 고소/카보닉/그레이프/스트로베리",
    "가비양": "라우리나 2021 - 더 파이어 스네이크/아라모사 2022 - 빅터/라우리나 2021 - 더 레아/다토피아 2021 - 더 재규어/다토피아 2022 - 라사르/아라모사 2022 - 알프레도/아라모사 2022 - 레지나/아라모사 2021 - 더 와스프/카티구아 2021 - 더 세리에마/라우리나 2015 빈티지/레드 카투카이 2022 - 오스왈드/카투라 2021 - 더 크로스/블러섬",
    "달빛커피공장": "달빛블렌드 라화당/달빛블렌드 다크브라운/달빛블렌드 설화당/몬순말라바/퀸 시티 하라", "던시티 커피": "어느 하루 비 어느 하루 바람/휴식의 밀도/하루의 시작", "라바짜": "필트로 클레시코", "라이언스 커피 로스터스": "루앙프라방/블렌드 - 베어/루앙프라방-옐로펀트",
    "마리아쥬커피": "라 벤디시온/그라니토스 데 알투라/다테하 피베리/라 루이사 산 로케/페냐스 블랑카스/첼베사/카구뉴/하로 와추/샤키소/산타 로사/첼첼레/바샤 베켈레 바다갈로/라 출라/다테하 리저브/베타니아/엔트레 카미노스/로하스 옴블리곤",
    "모모스커피": "므쵸베리/에스쇼콜라/프루티봉봉/부산", "밀로커피": "El-Salvador (Washed)", "버니빈 커피": "봄의 낙원/해운대/해운대 커피/코피 루왁", "센터커피": "May Day/Icebreaker/Friday",
    "아얀투커피": "청포도 바샤베켈레 봄베/얼그레이 타데세 낸세보/백도 문타샤/탠저린 문타샤/자스민 문타샤/자두 바샤 무라고/자두캔디 문타샤/블랙 사파이어 바샤 무라고/체리 문타샤/망고스틴 바샤 곤조베",
    "알비에이치커피": "닥터 제로 DR. 0/노네임드 미디엄 NONAMED/노네임드 다크 NONAMED/투스타/알이공 R-20/주니어 파이브 JR. 5/주니어 제로 JR. 0/미스터 파이브 MR. 5/젠틀 블라썸", "어니언": "'노스텔지아'", "억셉트커피": "F-TYPE Fruity/C-TYPE chocolate/P-TYPE Popular/R-TYPE Rise dark/B-type Balance",
    "언더빈": "블랙캔디", "올웨이즈어거스트": "Christmas in Au8ust/8월의 크리스마스 25/26 ver", "유동커피": "시즈널 시리즈 봄 한정판 스페셜", "이코복스커피": "Mono/Jazz", "인얼스커피": "더 초코/더 하우스", "인크커피": "그라운드 인크 오리진", "일디오커피로스터스": "봄볕/결실/여운/파란",
    "커피가이": "🟠 스윗가이/🔵 조이가이/🔵 커피가이/🔴 스타가이/⚫️ 블랙가이/스윗가이/조이가이/커피가이/스타가이/블랙가이", "커피템플": "YOU/김득구", "커피플레이스": "넥타르/캔디플로스 2026", "클럽에스프레소": "스위트팜", "탈리 로스터즈": "Hard Yakka : 하드 야카/G'day : 굿데이/Bushwalker : 부시워커/Flat Out : 플랫 아웃", "한국커피": "ESP J/Espresso 1/Espresso 2",
}.items()}
KEEP["올웨이즈어거스트"].add("8월의 크리스마스 25/26 ver"); KEEP["커피템플"].add("YOU/김득구")


def number(u):
    s = U.urlsplit(u); q = dict(U.parse_qsl(s.query)); m = re.search(r"/product/(?:[^/]+/)?(\d+)", s.path) or re.search(r"/surl/P/(\d+)", s.path) or re.search(r"/products?/([^/?]+)", s.path)
    return next((q[k] for k in ("product_no", "branduid", "goodsNo", "goodsno", "idx", "it_id") if k in q), None) or U.unquote(m[1] if m else s.path)


def get(job):
    """공식몰 한 곳: 첫 화면과 사이트맵에서 분류를 찾고, 분류에서 원두 상품을 찾아 받는다."""
    url, folder, known, limit = job; host = U.urlsplit(url).netloc; base = bare(host); t0, found, lists, got = time.time(), {}, [], 0

    def see(u, words):
        if PRODUCT.search(u) and not re.search("review|board|qna|article", u): found.setdefault(number(u), (u, words))
        elif LIST.search(u) and BEANS.search(words + U.unquote(u)) and u not in lists: lists.append(u)

    def links(r):
        for a, t in re.findall(r"<a\b[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", r.text, re.S | re.I):
            try: u = U.urljoin(str(r.url), html.unescape(a.strip())).split("#")[0]
            except ValueError: continue
            if bare(U.urlsplit(u).netloc) == base: see(u, re.sub(r"<[^>]+>|\s+", " ", t) + " ".join(re.findall(r'alt="([^"]*)"', t)))
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=20) as c:
        p = Polite(c)
        try:
            if not (r := p.get(url)): return host, "받을 수 없음", p.stopped
            base = bare(r.url.host); links(r)
            for m in p.maps[:2]:
                if r := p.get(m): [see(html.unescape(u), U.unquote(u)) for u in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>", r.text, re.S)[:1500]]
            for u in lists[:14]:
                if time.time() - t0 > limit * .4: break
                if r := p.get(u): links(r)
            for u, words in [x for k, x in found.items() if (base, k) not in known and not GOODS.search(x[1] + U.unquote(U.urlsplit(x[0]).path))]:
                f = folder / "full" / host / (hashlib.sha1(u.encode()).hexdigest()[:12] + ".html")
                if time.time() - t0 > limit or p.stopped: break
                if not f.exists() and (r := p.get(u)):
                    body = r.content.decode("cp949", "replace") if re.search(rb"(?i)charset=[\"']?(?:euc-kr|ks_c)", r.content[:3000]) else r.text
                    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(f"<!--{u}-->{body}", encoding="utf-8")
                got += f.exists()
        except (httpx.HTTPError, httpx.InvalidURL) as e: return host, type(e).__name__, got
    return host, len(found), got, p.stopped or ""


def page(f):
    """받아 둔 페이지 하나 → (주소, 상품명, 로스터, 영문 로스터, 품절인가). 원두가 아니면 None."""
    raw = f.read_text(encoding="utf-8", errors="ignore"); host = bare(f.parent.name); url = re.match(r"<!--(.*?)-->", raw)[1]
    if len(raw) > 200000: raw = "".join(q for q in re.split(r"(?=<script\b)|(?<=</script>)|(?=<style\b)|(?<=</style>)|(?=<svg\b)|(?<=</svg>)", raw) if not (q.startswith(("<style", "<svg")) or q.startswith("<script") and len(q) > 20000))   # 스크립트가 1MB인 곳이 있어 잘라 내야 빠르다
    if host in WHOLE: return None
    if host == "koke.kr":
        t = html.unescape(re.search(r"<title>([^<]*)", raw)[1]).replace(" | 코케 홈카페", "")
        if " - " not in t or not N.bean(t): return None
        name, ro = t.rsplit(" - ", 1); return url, name.strip(), ro.strip(), None, "중지" in name or "일시 품절" in raw
    t = K.title(raw); ro, en = RO.get(host, (None, None))
    if host == "haneulaecoffee.com" and (m := re.search(r"\[([^\]]+?) ?Blending\]", t)): t = m[1] + " 블렌드"
    if host == "unspecialty.com": m = re.match(r"\[([^\]]+)\]", t); ro, en = (m[1], K.S.UNS_ROASTERS.get(m[1])) if m and not re.search("디스트리|올인|올커피|디스펜서|소분|스팀|핸드워시|로스터$|커핑", m[1]) else (None, None)
    return (re.sub(r"\?icid=[^&]*$", "", url), t, ro, en, K.ended(raw)) if t and ro and N.bean(t) and not N.GOODS.search(t) else None


PLAIN = {"블렌드", "블렌딩", "디카페인", "디카프", "에스프레소", "커피", "원두", "Decaffeine", "DECAF", "1Kg", "디카페인 1Kg", "디카페인 200g", "디카페인 커피"}
PROC = re.compile(r"(?i)(?:(?:peaberry|anaerobic|washed|natural|honey|lot\.\d+|decaf)\s*)+")
# 상품명이 뒤섞여 있어 판매 페이지를 보고 바로 적은 것
NAME = {"고소한 블렌딩": "고소한 블렌드", "고소한 블렌드": "고소한 블렌드", "예멘 모카 하라즈 마나카 90": "예멘 모카 하라즈 마나카 90+", "알라시타스 볼리비아 원두 -안함": "알라시타스 볼리비아", "첼베사 에티오피아 원두 -안함": "첼베사 에티오피아", "인도네시아 만델링 G1 프리미엄 구수한": "인도네시아 만델링 G1", "Wimi-Blend 서귀포 직배송": "Wimi-Blend", "시즈널블렌드설향블렌드": "설향 블렌드", "콜롬비아 콜롬비아 세로아줄 게이샤 나폴레옹": "콜롬비아 세로아줄 게이샤 나폴레옹", "게이샤 커피 원두 콜롬비아 엘 디비소 게이샤 워시드": "콜롬비아 엘 디비소 게이샤 워시드", "디카페인커피 에티오피아 짐마 마운틴워터": "디카페인 에티오피아 짐마 마운틴워터",
        "콜롬비아 E.A. 슈가케인 디카페인 원두커피 - 워크 바이 비전스트롤": "콜롬비아 E.A. 슈가케인 디카페인", "케냐Top AA 키리냐가 마이크로 랏": "케냐 Top AA 키리냐가 마이크로 랏", "콜롬비아 카페 그랑하 포토시트레스 드래곤즈 콜롬비아 내추럴": "콜롬비아 카페 그랑하 포토시트레스 드래곤즈 내추럴", "콜롬비아 엘 파라이소 리치피치 더블 무산소 블렌드 원두 복숭아": "콜롬비아 엘 파라이소 리치피치 더블 무산소",
        "시즈널 시리즈 봄 한정판 스페셜": "시즈널 시리즈 봄", "원두 블렌드": "Office 원두 블렌드", "에티오피아2026 월드 챔피언 시리즈 버그 우셀렉션 워시드 G1": "에티오피아 2026 월드 챔피언 시리즈 버그 우 셀렉션 워시드 G1"}


def latin(en):
    """괄호에서 뽑힌 영어. 짝이 안 맞는 괄호를 고치고, 이름이 아닌 말은 버린다."""
    en = re.sub(r"^\w+\)\s*", "", en or "").strip()
    if en.count("(") > en.count(")"): en += ")"
    return en if len(en) > 3 and N.LAT.search(en) and not re.fullmatch(r"(?i)new crop|whole bean|high end|no\.\d|berri like|dark|medium|light|plus|royal honey|office|season blend|beer yeast.*|lactic.*", en) else None


def same(name):
    """표기만 다른 같은 이름을 하나로: 띄어쓰기, 괄호 속 영어, 외래어 표기."""
    t = name.lower()
    for a, b in (("내츄럴", "내추럴"), ("네추럴", "내추럴"), ("인헤르또", "인헤르토"), ("게샤", "게이샤"), ("와시드", "워시드"), ("버본", "버번"), ("블렌딩", "블렌드"), ("블랜드", "블렌드"), ("엘 살바도르", "엘살바도르"), ("파푸아 뉴기니", "파푸아뉴기니"), ("farm", "팜"), ("내추럴", "natural"), ("워시드", "washed"), ("시다모", "시다마")): t = t.replace(a, b)
    if len(re.findall("[가-힣]", t)) > 2: t = re.sub(r"\([a-z' -]+\)|(?<![a-z])(?!natural|washed|honey|decaf|anaerobic|peaberry)[a-z]{4,}(?![a-z])", " ", t)
    return tuple(sorted(re.findall(r"[a-z]+|\d+", t))), re.sub(r"[^가-힣]", "", t)


def pull(folder):
    squeeze = lambda s: re.sub(r"커피로스터스|로스터스|로스터리|커피컴퍼니|커피|\s", "", s or ""); load = lambda p: json.loads(p.read_text(encoding="utf-8")); out, skip = {}, collections.Counter()
    old = [p for p in load(HERE.parent / "data" / "catalog.json") if p["country"] == "KR"] + load(HERE / "korea_brands.json") + load(HERE / "korea_names.json")
    ros = {squeeze(p["roaster_ko"]): p["roaster_ko"] for p in reversed(old)}; have = {(squeeze(p["roaster_ko"]), k) for p in old for n in (p["name_ko"], p.get("name_en"), *(p.get("aka") or [])) if n for k in (K.same(n), same(n))}
    with ProcessPoolExecutor(12) as ex: rows = [x for x in ex.map(page, sorted((folder / "full").glob("*/*.html")), chunksize=8) if x]
    for url, title, ro, en_ro, gone in rows:
        ro = M.SAME.get(ro, ro); ro = K.ALIAS.get(ro, ro); ro = ros.get(squeeze(ro), ro); ko, en = N.names(title, ro, en_ro)
        if f := K.FIX.get(f"{ro}|{ko or en}".replace(",", "").lower()): ko, en = (f.split("|") + [None])[:2]
        s = ko or en or ""
        if b := next((b for b in M.BRAND if s.startswith(b + " ")), None): ro, s = b, s[len(b):].strip()
        n = M.neat(s, ro)
        if OUT.search(title) or re.search(r"핸드드립 커피|병커피|투비 .*12개|번들|instant", title, re.I): skip["원두 아님"] += 1; continue
        whole = n
        for _ in range(2):
            for rx, to in CUT: n = rx.sub(to, n).strip(" -_,·:")
        n = re.sub(r"\s+", " ", n); n = NAME.get(whole) or NAME.get(n, n); en, base = latin(en), n
        if en and PROC.fullmatch(en): n, en = (n if same(en)[0] and set(same(en)[0]) <= set(same(n)[0]) else f"{n} {en}"), None   # 괄호에 가공방식만 있으면 영어 이름이 아니라 이름의 일부다
        sure = M.SIGN.search(n) or any(o in n for o in N.ORI) or N.origin(n)
        if len(n) < 2 or n in PLAIN or M.NOT.search(n) or not sure and base not in KEEP.get(ro, ()): skip["고르지 않음"] += 1; continue
        if any((squeeze(ro), k) in have for x in (n, en) if x for k in (K.same(x), same(x))): skip["이미 있음"] += 1; continue
        y = out.setdefault((ro, same(n)), dict(roaster_ko=ro, roaster_en=en_ro or K.RO.get(ro) or M.BRAND.get(ro), name_ko=n, name_en=en if ko else None, ended=True, url=url, checked=DAY))
        if re.search(r"블렌딩|블렌드|블랜|(?i:blend)", title): y["kind"] = "블렌드"
        if y["ended"] and not gone: y |= dict(ended=False, url=url)
    print(dict(skip)); return sorted(out.values(), key=lambda x: (x["roaster_ko"], x["name_ko"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "get":
        P = [p for f in ("names", "catalog") for p in json.loads((HERE.parent / "data" / f"{f}.json").read_text(encoding="utf-8")) if p["country"] == "KR"]
        known = {(bare(U.urlsplit(u).netloc), number(u)) for p in P for u in (p["url"], *p.get("also", [])) if u}
        with ThreadPoolExecutor(40) as ex: [print(*x, flush=True) for x in ex.map(get, [(u, Path(sys.argv[2]), known, 220) for u in sys.argv[3:] or SHOPS])]
    else:
        v = pull(Path(sys.argv[1])); (HERE / "korea_shops_names.json").write_text(json.dumps(v, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); print("새 이름", len(v), "로스터", len({x["roaster_ko"] for x in v}), "판매 중", sum(not x["ended"] for x in v))
