"""맛 낱말. 판매자가 적은 맛 설명과 사용자가 적은 '고소하고 산미 없는 원두'를 같은 낱말표로 읽는다.
어떤 맛인지 AI가 짐작하지 않는다. 판매 페이지에 적힌 낱말과 눈금만 쓴다(data/taste.json, ingest/taste.py)."""
import functools, json, re
from pathlib import Path
from .search import COMMON, LANDS, SAME

# 갈래: (화면 이름, 판매 페이지의 맛 낱말)
KINDS = {
 "nut": ("견과류", r"견과|아몬드|헤이즐넛|헤이즐럿|땅콩|호두|피칸|피스타치오|마카다미아|캐슈넛|너트|너티|넛티|잣\b|nut|almond|hazelnut|pecan|pistachio|macadamia|cashew|walnut|praline|프랄린"),
 "roast": ("구수한", r"고소|구수|곡물|보리|현미|누룽지|토스트|참깨|볶은 콩|cereal|grain|malt|몰트|맥아|toast|sesame|biscuit|비스킷|쿠키|cookie"),
 "choco": ("초콜릿", r"초콜[릿렛]|초코|카카오|코코아|chocolate|cacao|cocoa|브라우니|brownie"),
 "sweet": ("단맛", r"달콤|단맛|카라멜|캐러멜|캬라멜|꿀|설탕|슈가|슈거|사탕|캔디|시러피|풍선껌|버블껌|시럽|바닐라|토피|메이플|조청|엿|누가|당밀|연유|크림|caramel|honey|sugar|syrup|vanilla|toffee|maple|molasses|nougat|sweet|cream|butterscotch|버터스카치"),
 "berry": ("베리", r"베리|딸기|오디|berry|berries|cassis|카시스|currant|커런트"),
 "citrus": ("시트러스", r"시트러스|오렌지|레몬(?!\s?그라스)|자몽|라임|감귤|귤|유자|한라봉|만다린|탠저린|탄저린|금귤|깔라만시|citrus|orange|lemon(?!\s?grass)|grapefruit|\blime\b|mandarin|tangerine|yuzu|bergamot|베르가못|베르가모트|레모네이드"),
 "fruit": ("과일", r"과일|과즙|복숭아|자두|체리(?!\s?커피)|살구|사과|포도|망고|파인애플|열대|패션\s?[후프]루[츠트]|패션\s?후르츠|프루티|황도|백도|넥타린|머스캣|용과|메론|키위|피치|애플|애프리[콧코]|피그\b|트로피컬|모과|리치|무화과|석류|멜론|수박|바나나|구아바|파파야|매실|대추|건포도|천도|핵과|배\b|fruit|peach|plum|cherry|apricot|apple|grape(?!fruit)|mango|lychee|\bfig\b|pomegranate|melon|banana|guava|papaya|raisin|nectarine|\bpear\b|tropical|muscat|prune|jujube|\bdate\b"),
 "floral": ("꽃향", r"꽃|플로럴|플로랄|플라워|국화|블[로라]썸|블라섬|자스민|재스민|쟈스민|장미|라벤더|히비스커스|카모마일|캐모마일|백합|로즈(?!마)|아카시아|라일락|오스만투스|엘더플라워|floral|flower|jasmine|\brose\b|lavender|hibiscus|chamomile|blossom|violet"),
 "tea": ("차", r"홍차|녹차|그린\s?티|우롱|얼그레이|블랙\s?티|다즐링|레몬\s?그라스|허브|허비|바질|세이지|민트|박하|로즈마리|백차|아이스티|실론|black\s?tea|earl\s?grey|green\s?tea|oolong|darjeeling|herb|mint|lemon\s?grass|tea[- ]?like|\btea\b|티라이크"),
 "wine": ("와인", r"와인|와이니|럼\b|위스키|발효|브랜디|상그리아|샴페인|\bwin(?:e|y)|winey|\brum\b|whisk|brandy|sangria|champagne|ferment|boozy"),
 "spice": ("향신료", r"시나몬|계피|스파이[시스]|향신료|정향|생강|후추|cinnamon|spic[ey]|clove|ginger|pepper"),
 "smoke": ("스모키", r"스모키|훈연|smok[ey]"),
 "clean": ("깔끔함", r"깔끔|깨끗|클린|산뜻|\bclean"),
}
RX = {k: re.compile(v[1], re.I) for k, v in KINDS.items()}
# 사용자가 맛으로 찾을 때 쓰는 말. 갈래 여럿을 가리킬 수 있다
SAY = [(r"고소|구수", ("nut", "roast")), (r"견과|너트|넛티|아몬드|땅콩|헤이즐넛", ("nut",)), (r"(?:다크|밀크)?\s?초콜[릿렛]|초코|카카오", ("choco",)), (r"달콤|달달|달큰|달지|단\s?맛|단\s?커피|카라멜|캐러멜|스위트", ("sweet",)),
 (r"과일|과즙|프루티|후르티|복숭아|자두|체리|사과|포도|열대", ("fruit", "berry", "citrus")), (r"베리|딸기", ("berry",)), (r"시트러스|오렌지|레몬|귤|자몽", ("citrus",)), (r"꽃|플로럴|플로랄|자스민|재스민|화사", ("floral",)),
 (r"홍차|차\s?같은|티\s?라이크|허브", ("tea",)), (r"와인|위스키|발효", ("wine",)), (r"향신료|시나몬|스파이시", ("spice",)), (r"스모키", ("smoke",)), (r"깔끔|깨끗|산뜻|클린", ("clean",))]   # 깔끔한 것과 가벼운 것은 다르다. 묵직하면서 깔끔한 원두도 있다
NO = r"(?:\s*(?:이|가|은|는|도|이나))?\s*(?:맛\s*)?(?:거의\s*|별로\s*|너무\s*)?(?:없|적(?!당)|약|낮|안\s*나|안\s*느껴|덜|싫|빼|말고|아닌|않|(?:강하|세|높|많|심하|진하|나)지\s*않)"
ACID, BODY, BITTER = r"산미|신\s?맛|새콤|상큼|시큼|시지|신\s?(?=커피|원두|거|것)", r"바디감?|묵직|진한|진하", r"쓴\s?맛|쓰지|쌉쌀|쌉싸름|쓴\s?(?=커피|원두|거|것)"
LOW_BODY = r"가벼운|가볍"
REST = re.compile(r"(?:커피|원두|추천|찾아|찾기|골라|알려|있나|있|없|적|많|강|약|높|낮|나는|나고|느껴지|느낌|위주|계열|종류|좋|좋아|싶어|마시|먹|주세요|해줘|줘|부드러|그리고|않|아닌|말고|싫어?|별로|거의|너무|맛|향기?|향미|풍미|[가-힣]?면서|하|한|고|인|의|은|는|이|가|을|를|도|로|과|와|랑|거|것|좀|뭐|요|어|아|지|안|더|덜|에|나|운|면|니다|습|같|류|둘|다|모두|풍부|느껴|어울리|라떼|우유|아이스|핸드드립|드립|에스프레소|으로|싶|기)+")


@functools.lru_cache(maxsize=1)
def notes(path=Path(__file__).parent.parent / "data" / "taste.json") -> dict: return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def kinds(text: str) -> list[str]: return [k for k, r in RX.items() if r.search(text)]


# 영어로 찾는 맛. 뜻이 같은 한국어로 바꿔 같은 길로 찾는다
LESS = r"(?:low|less|no|not(?: too)?|without|mild)[\s-]+"
ENGLISH = [(re.compile(rx, re.I), ko) for rx, ko in ((LESS + r"(?:acid\w*|sour\w*)", "산미 적은"), (r"(?:high|bright)[\s-]+acidity|\bbright\b|\bacid\w*|\bsour\w*", "산미 있는"), (LESS + r"bitter\w*", "쓴맛 적은"), (r"\bbitter\w*", "쓴맛 있는"), (r"\blight[\s-]+bod\w+", "가벼운"),
 (r"\b(?:full|heavy)[\s-]+bod\w+|\bbold\b", "묵직한"), (r"\bnutty\b", "고소한"), (r"\bnuts?\b", "견과"), (r"\bchocolat\w+", "초콜릿"), (r"\b(?:sweet\w*|caramel)\b", "달콤한"), (r"\bfruit\w*", "과일향"), (r"\bberr(?:y|ies)\b", "베리"), (r"\bcitrus\w*", "시트러스"), (r"\b(?:floral|flowery)\b", "꽃향"), (r"\btea[\s-]*like\b", "홍차"),
 (r"\bwin(?:e|ey|y)\b", "와인"), (r"\b(?:spicy|spices?)\b", "향신료"), (r"\bsmoky\b", "스모키"), (r"\bclean\b", "깔끔한"))]
FILL = {"with", "for", "me", "some", "something", "but", "or", "in", "taste", "tastes", "tasting", "flavor", "flavour", "notes"} | {w for w in COMMON if w.isascii()}


def korean(q: str) -> str:
    """'nutty low acidity coffee'를 '고소한 산미 적은'으로. 맛, 산지, 가공이 아닌 낱말이 하나라도 있으면 원두 이름일 수 있어 그대로 둔다."""
    if re.search("[가-힣]", q): return q
    s, land = q, {w: k for k, v in LANDS.items() for w in v.split() if w.isascii()}
    for rx, ko in ENGLISH: s = rx.sub(f" {ko} ", s)
    if s == q: return q
    for k in ("costa rica", "el salvador", "papua new guinea"): s = re.sub(k, k.replace(" ", ""), s, flags=re.I)
    w = [land.get(x.lower()) or SAME.get(x.lower()) or x for x in re.findall(r"\w+", s) if x.lower() not in FILL]
    return " ".join(w) if all(re.search("[가-힣]", x) for x in w) else q


def wish(q: str) -> dict | None:
    """맛으로 찾는 말이면 {want, avoid, acid, body, bitter, rest}. 맛 낱말이 없으면 None. acid 등은 1(많이)이나 -1(적게), rest는 맛이 아닌 낱말(산지, 가공, 로스터, 원두 이름)."""
    left, w = " " + q.strip() + " ", {"want": [], "avoid": [], "acid": 0, "body": 0, "bitter": 0}
    def take(rx, f):
        nonlocal left
        left = re.sub(rf"(?P<un>(?<=\s)(?:안|덜)\s*)?(?:{rx})(?P<no>[가-힣]{{0,2}}?{NO})?", lambda m: (f(bool(m["un"] or m["no"])), " ")[1], left)
    each = rf"{ACID}|{BITTER}|{BODY}|단\s?맛"
    left = re.sub(rf"({each})(?:이랑|랑|와|과|이나|나|도|,)?\s+({each})(?=(?:\s*(?:둘\s*다|모두))?({NO}))", r"\1 \3 \2", left)   # '산미와 쓴맛 없는'은 둘 다 없는 것이다
    left = re.sub(r"둘\s*다|모두", " ", left)
    for name, rx in (("acid", ACID), ("bitter", BITTER), ("body", BODY)): take(rx, lambda no, name=name: w.__setitem__(name, -1 if no else 1))
    take(LOW_BODY, lambda no: None if w["body"] else w.__setitem__("body", 1 if no else -1))
    for rx, ks in SAY: take(rx, lambda no, ks=ks: ks in w["avoid" if no else "want"] or w["avoid" if no else "want"].append(ks))
    if not (w["want"] or w["avoid"] or w["acid"] or w["body"] or w["bitter"]): return None
    return w | {"rest": [x for x in re.sub(r"[^\w]", " ", left).split() if not REST.fullmatch(x)]}


def told(t: dict, w: dict) -> str:
    """고르는 화면에 보일 맛 한 줄. 판매자가 적은 낱말이 먼저고, 물어본 것의 눈금을 붙인다."""
    level = lambda name, v: f"{name} {['', '적음', '적음', '보통', '많음', '많음'][v]}"
    ko = [x for x in t["notes"] if re.search("[가-힣]", x) and kinds(x)]   # 영어로만 적은 곳은 갈래 이름으로 보여 준다
    return ", ".join([*(ko[:3] or [KINDS[k][0] for k in t["kinds"][:3]]), *(level(n, t[k]) for k, n in (("acid", "산미"), ("body", "바디"), ("bitter", "쓴맛")) if w[k] and t.get(k))])


def fits(w: dict, t: dict) -> float | None:
    """바라는 맛에 얼마나 맞는가. 하나라도 어긋나거나 알 수 없으면 None. 눈금(1~5)이 있으면 눈금으로, 없으면 맛 낱말로 본다."""
    have, s = set(t.get("kinds", [])), 0.0
    for ks in w["want"]:
        hit = [k for k in ks if k in have]
        if not hit: return None
        s += 1 + 0.5 / (1 + min(t["kinds"].index(k) for k in hit))   # 판매자가 먼저 적은 맛일수록 앞에
    if any(k in have for ks in w["avoid"] for k in ks): return None
    for name in ("acid", "body", "bitter"):
        if not w[name]: continue
        v = t.get(name)
        if v is None: return None
        if w[name] > 0 and v < 4 or w[name] < 0 and v > 2: return None
        s += 1 + (v - 3 if w[name] > 0 else 3 - v) * 0.25
    return s
