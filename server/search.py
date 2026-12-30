"""원두 목록 검색. 글자 검색(FTS5 trigram)으로 후보를 모은 뒤, 이름이 실제로 겹치는 정도로 다시 줄 세운다."""
import difflib, json, math, re, sqlite3, threading, unicodedata
from functools import cache, cached_property, lru_cache, wraps
from pathlib import Path

NOTES = set("chocolate milk caramel berry berries floral orange citrus almond nut nuts nutty vanilla cherry plum grape brown sugar sweet acidity body aroma cup 초콜릿 초콜렛 밀크 카라멜 캐러멜 베리 플로럴 오렌지 시트러스 아몬드 견과류 바닐라 체리 자두 포도 흑설탕 단맛 산미 바디".split())   # 봉투의 컵노트. 원두 이름으로 보지 않는다
FIRM = {"company", "컴퍼니", "커피컴퍼니", "co", "cafe", "카페"}
WIDE = 80   # 로스터만 아는 봉투에서 보여 줄 원두의 수. 화면에서 글자를 쳐 줄일 수 있다
KIN = 60   # 이름으로 못 찾았을 때 '더 보기'에 붙이는, 산지와 가공이 같은 원두의 수
SHOW, LONG = 8, 20   # 바로 보여 줄 후보와, '더 보기'까지 합친 후보의 수
FEW = 3   # 이만큼 적은 로스터의 봉투에만 있는 낱말이 하나는 맞아야 로스터를 짐작한다('SINGLE ORIGIN'만으로는 하지 않는다)
SIGN, LEAD = 0.35, 1.15   # 봉투 글자로 로스터를 짐작할 때: 겹치는 정도와, 둘째 로스터보다 앞서야 하는 비율
# 봉투에 적힌 나라 이름. 목록의 산지(origin)와 견준다
LANDS = {"에티오피아": "ethiopia", "콜롬비아": "colombia kolumbien kolumbia", "과테말라": "guatemala", "케냐": "kenya", "코스타리카": "costarica", "브라질": "brazil brasil", "파나마": "panama", "온두라스": "honduras", "인도": "india", "페루": "peru", "인도네시아": "indonesia sumatra 수마트라 java 자바 sulawesi 술라웨시", "르완다": "rwanda", "엘살바도르": "elsalvador", "니카라과": "nicaragua",
         "볼리비아": "bolivia", "에콰도르": "ecuador", "멕시코": "mexico", "부룬디": "burundi", "탄자니아": "tanzania", "우간다": "uganda", "예멘": "yemen", "콩고": "congo", "베트남": "vietnam", "중국": "china yunnan 윈난 운남", "파푸아뉴기니": "papuanewguinea", "하와이": "hawaii", "자메이카": "jamaica", "미얀마": "myanmar", "태국": "thailand", "도미니카": "dominican", "동티모르": "timorleste easttimor"}
WAYS = ("디카페인", "내추럴", "워시드", "허니", "무산소")   # tokens()가 여러 말을 이 다섯으로 모은다
DATA = Path(__file__).resolve().parent.parent / "data"
# 어느 봉투에나 있는 말. 제품을 가려내는 데 쓰지 않는다.
COMMON = set("coffee roasters roaster roastery roasted roast coffees beans bean whole filter espresso specialty net wt weight single origin blend the of and de la el lab 커피 원두 로스터스 커피로스터스 커피로스터리 로스터리 커피랩 에스프레소 필터 블렌드 싱글오리진 홀빈 스페셜티 레시피 추출법".split())
SAME = {"geisha": "gesha", "게샤": "게이샤", "블랜드": "블렌드", "디카프": "디카페인", "디캐프": "디카페인", "decaffeinated": "decaf", "수세식": "워시드", "건식": "내추럴", "네추럴": "내추럴", "natural": "내추럴", "washed": "워시드", "lavado": "워시드", "honey": "허니", "decaf": "디카페인", "anaerobic": "무산소", "오가닉": "유기농", "organic": "유기농", "딸기": "스트로베리", "수박": "워터멜론", "복숭아": "피치", "장미": "로즈",
        "버본": "버번", "부르봉": "버번", "핑크버본": "핑크버번", "핑크부르봉": "핑크버번", "후일라": "우일라", "내츄럴": "내추럴", "애너로빅": "무산소", "에너로빅": "무산소", "아나에로빅": "무산소", "아나에어로빅": "무산소", "언에어로빅": "무산소", "아줄": "아술", "아시엔다": "하시엔다", "인헤르또": "인헤르토", "잔슨": "잰슨",
        "예가체페": "예가체프", "이르가체페": "예가체프", "뚱구리": "퉁구리", "웨웨테낭고": "우에우에테낭고", "고구구": "고고구", "시다모": "시다마", "세이": "sey"}

# 이 말이 원두 이름에 있는데 물어본 말에는 없으면 다른 제품일 수 있다(클래식 블렌드와 클래식 플러스 블렌드).
VARIANT = {"plus": "플러스", "dark": "다크", "light": "라이트", "drip": "드립", "limited": "리미티드", "디카페인": "디카페인"}

# 목록에 넣지 않은 유명 브랜드(프랜차이즈 등). 이름이 비슷한 다른 로스터의 원두로 착각하지 않게 한다.
ABSENT = re.compile(r"(?<![a-z가-힣])(?:이디야|ediya|투썸|twosome|블루 ?보틀|blue ?bottle|폴 ?바셋|paul ?bassett|할리스|hollys|메가 ?커피|메가 ?mgc|mega ?mgc|컴포즈|빽 ?다방|더 ?벤티(?![가-힣])|매머드 ?(?:커피|익스프레스)|엔제리너스|angel-?in-?us|파스쿠찌|pascucci|탐앤탐스|카페 ?베네|caffe ?bene|던킨|dunkin|팀 ?홀튼|tim ?hortons|커피빈(?![가-힣])|coffee ?bean ?(?:&|and)|네스프레소|nespresso|일리(?: ?커피|(?![가-힣]))|illy(?![a-z])|라바짜|lavazza)", re.I)


def kept(f):
    """짧은 글자는 답을 기억해 둔다. 목록을 읽을 때 같은 이름을 수만 번 다듬으므로 서버가 훨씬 빨리 깨어난다."""
    memo = lru_cache(1 << 15)(f); return wraps(f)(lambda s: memo(s) if s and len(s) <= 200 else f(s))


PLAIN = re.compile(r"[\x00-\x7f가-힣]*")   # 바꿀 것이 없는 글자


@kept
def norm(s: str) -> str:
    s = re.sub(r"(?<=[A-Za-z가-힣]) ?\+(?![\w+])", " 플러스", s or "")   # 'Classic Espresso +'는 '클래식 플러스'다
    s = re.sub(r"(\d+) ?°(?= ?(?:blend|블렌드))", r"\1도", s, flags=re.I)   # '44° BLEND'는 '44도 블렌드'다
    s = re.sub(r"(?<!\d)1kg커피", "1킬로커피", s, flags=re.I)   # 같은 로스터를 부르는 두 이름
    if PLAIN.fullmatch(s): return s.lower().replace("스윗", "스위트")
    s = "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))
    return unicodedata.normalize("NFC", s).lower().replace("스윗", "스위트")


def tokens(s: str) -> list[str]: return list(_tokens(s))


@kept
def _tokens(s: str) -> tuple[str, ...]:
    s = re.sub(r"(?i)\b(lote?|로테|로트) ([a-z]|\d{1,2})\b", lambda m: f"lote{'abcdefghij'[int(m[2]) % 10] if m[2].isdigit() else m[2]}", s or "")   # '로테 B'처럼 한 글자로 갈리는 이름
    s = re.sub(r"(?<![가-힣])([가-힣])~? (?=커피|블렌드)", r"\1", s)   # '킨 커피'와 '킨커피', '어 블렌드'와 '어블렌드'를 같은 말로 본다(한 글자 낱말은 아래에서 버려지기 때문)
    s = re.sub(r"([가-힣]{2,})커피(로스터스|로스터리)?(?![가-힣])", r"\1 커피 \2", s)   # '펠트커피'와 '펠트'
    out = [SAME.get(t, t) for t in re.findall(r"\d+도(?= ?(?:blend|블렌드))|[a-z]+|[가-힣]+|\d{3,}|[぀-ヿ一-鿿]+", norm(s))]
    return tuple(dict.fromkeys(t for t in out if len(t) > 1))


def printed(s: str) -> set[str]:
    """봉투에 인쇄된 낱말. 'Single Origin'처럼 흔한 말도 남긴다. 흔한 정도는 견줄 때 셈한다."""
    return {w for w in re.findall(r"[a-z]{2,}|[가-힣]{2,}|\d+[a-z가-힣]+", norm(s)) if w not in ("www", "co", "kr", "com", "http", "https")}


@kept
def squeeze(s: str) -> str: return re.sub(r"[^a-z가-힣0-9぀-ヿ一-鿿]", "", norm(s))


@lru_cache(1 << 16)
def jamo(s: str) -> str: return unicodedata.normalize("NFD", s)


def far(a: str, b: str, need: float) -> bool:
    """글자 수와 겹치는 글자만 세어도 닮은 정도가 need에 못 미치는가. 대부분의 낱말은 여기서 끝나 순서까지 견주지 않는다."""
    n = need * (len(a) + len(b)) / 2; return min(len(a), len(b)) < n or sum(min(a.count(c), b.count(c)) for c in set(a)) < n


@lru_cache(200000)
def sound(a: str, b: str) -> float:
    """외국어를 한글로 적는 방식의 차이(패럴렐/패러렐, 말라워/말라오)를 자모 단위로 비교한다. 0.75에 못 미치면 0이다."""
    if min(len(a), len(b)) < 3 or not ("가" <= a[0] <= "힣" and "가" <= b[0] <= "힣"): return 0.0
    if far(x := jamo(a), y := jamo(b), 0.75): return 0.0
    r = difflib.SequenceMatcher(None, x, y).ratio(); return r if r >= 0.75 else 0.0


@lru_cache(1 << 17)   # 봉투 글은 길어서 같은 낱말끼리 100만 번쯤 견준다
def like(a: str, b: str) -> float:
    if a == b: return 1.0
    if (r := sound(a, b)) >= 0.75: return max(0.8 * r, _like(a, b))   # 소리만 비슷하면 점수를 깎아 확정보다 후보 제시로 가게 한다
    return _like(a, b)


@lru_cache(200000)
def _like(a: str, b: str) -> float:
    if min(len(a), len(b)) >= 4 and (a in b or b in a) and min(len(a), len(b)) / max(len(a), len(b)) >= 0.6: return 0.9
    if min(len(a), len(b)) < 3 or abs(len(a) - len(b)) > 2: return 0.0
    if far(a, b, 0.8): return 0.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r if r >= (0.8 if len(a) >= 5 or "가" <= a[0] <= "힣" and len(a) >= 4 else 0.86) else 0.0


def alone(f):
    """봉투는 스레드에서 견주므로, 함께 쓰는 것을 고치는 일은 한 번에 하나만 한다."""
    @wraps(f)
    def g(self, *a, **k):
        with self.lock: return f(self, *a, **k)
    return g


class Index:
    def __init__(self, path=DATA / "catalog.json", bags=None):
        f = DATA / "bags.json"; self.base = self.bags = json.loads(f.read_text(encoding="utf-8")) if bags is None and f.exists() else bags or []
        self.items = json.loads(Path(path).read_text(encoding="utf-8")); self.by_id = {p["id"]: p for p in self.items}
        aka = json.loads((DATA / "aka.json").read_text(encoding="utf-8"))   # 봉투에는 영어로 적힌 외래어 이름(싸우스폴 → South Pole). 찾을 때만 쓴다
        for p in self.items:
            if n := aka.get(f"{p['roaster_ko']} {p['name_ko']}"): p["aka"] = [*(p.get("aka") or []), n]
        self.lock = threading.RLock(); self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create virtual table f using fts5(id unindexed, body, tokenize='trigram')")
        self.tok, self.sq, self.sp, df = {}, {}, {}, {}
        for p in self.items:
            self.db.execute("insert into f values(?,?)", (p["id"], norm(self._all(p))))
            n = [tokens(p["name"]), tokens(p["name_ko"] or ""), tokens(p.get("name_en") or ""), *map(tokens, p.get("aka") or [])]; ro = set(tokens(p["roaster"]) + tokens(p["roaster_ko"]) + tokens(p.get("roaster_en") or "")) - COMMON
            self.tok[p["id"]] = (n, ro); self.sq[p["id"]] = squeeze(self._all(p)); self.sp[p["id"]] = " ".join(filter(None, map(squeeze, re.split(r"\W+", norm(self._all(p))))))
            for t in set().union(*n) | ro: df[t] = df.get(t, 0) + 1
        self.same = {}   # 띄어쓰기와 기호를 뺀 이름이 똑같은 원두
        for p in self.items:
            for n in {squeeze(x) for x in (p["name_ko"], p["name"], p.get("name_en"), *(p.get("aka") or [])) if x} - {""}: self.same.setdefault(n, []).append(p["id"])
        self.ros, uses = {}, {}   # 로스터마다 (붙여 쓴 한글 이름, 영문 낱말, 원래 이름 낱말, 한글 낱말)
        for p in self.items:
            w = lambda k: set(tokens(p.get(k) or "")) - COMMON
            ko = w("roaster_ko") - {"포티나인스"}; ko = ko - {"네덜란드", "폴란드"} or ko   # 이름이 같은 로스터를 가르려고 붙인 나라 이름은 말하지 않아도 된다
            self.ros[p["roaster"]] = (squeeze(p["roaster_ko"]), w("roaster_en"), w("roaster") or self.tok[p["id"]][1], ko)
            for t in set().union(*self.tok[p["id"]][0]): uses.setdefault(t, set()).add(p["roaster"])
        self.weak = {t for t, r in uses.items() if len(r) >= 3} | {"project", "프로젝트"}   # 여러 로스터의 원두 이름에 나오는 말
        self.idf = lambda t: 0.15 if t in COMMON else math.log(1 + len(self.items) / (1 + df.get(t, 0))) / math.log(1 + len(self.items))

    @staticmethod
    def _all(p): return " ".join(p.get(k) or "" for k in ("name", "name_ko", "name_en", "roaster", "roaster_ko", "roaster_en")) + " " + " ".join(p.get("aka") or [])

    def lexical(self, q: str) -> list[str]:
        """글자가 겹치는 원두를 모두, 많이 겹치는 순으로. 여기서 수를 자르면 정답이 비교에 들지 못해 다른 원두가 확정될 수 있다."""
        grams = {w[i:i + 3] for w in tokens(q) if w not in COMMON for i in range(max(1, len(w) - 2)) if len(w) >= 3}
        ids = []
        if grams:
            m = " OR ".join('"' + g.replace('"', "") + '"' for g in sorted(grams))
            with self.lock: ids = [r[0] for r in self.db.execute("select id from f where f match ? order by bm25(f)", (m,))]
        short = [w for w in tokens(q) if len(w) == 2 and w not in COMMON]   # trigram은 두 글자 낱말을 못 찾는다
        ids += [i for i, (n, ro) in self.tok.items() if any(w in ro or any(w in x for x in n) for w in short)]
        return list(dict.fromkeys(ids))

    # --- 이름이 얼마나 겹치는가 -------------------------------------------
    def inside(self, t: str, pid: str) -> bool:
        """한 낱말 안에 있거나, 낱말 첫머리부터 띄어쓰기만 다르게 이어질 때만 같은 말이다. 'magenta blend' 속의 'table'은 아니다."""
        return t in self.sp[pid] or bool(re.search(r"(?<!\S)" + " ?".join(t), self.sp[pid]))

    def overlap(self, q: list[str], pid: str, z="") -> dict:
        names, ro = self.tok[pid]; best = (0.0, 0.0)
        # '언더 프레셔', '페를라 델 오턴'처럼 한 낱말을 띄어 쓴 것도 같은 말로 본다
        whole = [b for b in set().union(ro, *names) if len(b) >= 4 and b in z]
        q = list(dict.fromkeys([b for b in whole if b not in q] + [t for t in q if not any(t != b and t in b for b in whole)])) if whole else q
        cover = lambda src, dst: (sum(self.idf(a) * max((like(a, b) for b in dst), default=0) for a in src), sum(self.idf(a) for a in src) or 1)
        allnames = set().union(*names)
        sq = self.sq[pid]; w = [(self.idf(t), 1.0 if len(t) >= 4 and t in sq and self.inside(t, pid) else max((like(t, b) for b in allnames | ro), default=0)) for t in q]
        qc = sum(i * m for i, m in w) / (sum(i for i, _ in w) or 1)                       # 물어본 말 중 이 원두로 설명되는 비율
        for n in names:
            if n:
                a, b = cover(n, q); best = max(best, (a / b, b))          # 원두 이름 중 물어본 말에 나온 비율
        rq = max((like(a, b) for a in q if a not in COMMON for b in ro), default=0)
        bare = any(names) and any(n and not (n - ro - COMMON) for n in map(set, names))   # '듁스 블렌드'처럼 로스터 이름뿐인 원두
        return {"query": qc, "name": best[0], "roaster": rq, "bare": bare, "variant": bool((set(VARIANT.values()) & set(names[1])) - {VARIANT.get(t, t) for t in q})}

    def called(self, roaster: str) -> set[str]:
        """그 로스터를 부르는 낱말."""
        return {w for s in self.ros.get(roaster, ("",))[1:] for w in s}

    def roasters_in(self, q: str) -> set[str]:
        """물어본 말에 나온 로스터. COFFEE나 내추럴처럼 어느 봉투에나 있는 말만 같을 때는 로스터로 보지 않는다."""
        t = [x for x in tokens(q) if x not in COMMON and x not in self.weak]; z = squeeze(q); out = set()
        near = lambda b, ko=False: max((max(like(a, b), sound(a, b)) if ko else like(a, b) for a in t), default=0) >= 0.85
        for r, (ko, en, name, kos) in self.ros.items():
            if len(ko) >= 4 and ko in z: out.add(r)
            elif any(all(near(b, s is kos) for b in s) for s in (en, name, kos) if s): out.add(r)
        return out

    def search(self, query: str, roaster: str | None = None, k=5, photo=False) -> list[dict]:
        q = tokens(f"{query} {roaster or ''}"); z = squeeze(f"{query} {roaster or ''}"); known = self.roasters_in(f"{query} {roaster or ''}")
        exact = [] if photo else self.same.get(z, [])   # 흔한 말이나 한 글자뿐인 이름은 아래의 낱말 비교로는 찾지 못한다
        if not known and not exact and ABSENT.search(query): return []   # 목록에 없는 브랜드라고 밝혔으면 다른 로스터의 원두를 권하지 않는다
        rank = {i: 1 / (60 + n) for n, i in enumerate(self.lexical(f"{query} {roaster or ''}"))}
        if known:
            for p in self.items:
                if p["roaster"] in known: rank.setdefault(p["id"], 0)
        for i in exact: rank.setdefault(i, 0)
        out = []
        for i, near in rank.items():
            if i not in exact and known and self.by_id[i]["roaster"] not in known: continue
            o = self.overlap(q, i, z)
            s = 0.75 * o["name"] + 0.25 * o["roaster"] if photo else 0.75 * o["query"] + 0.25 * o["name"]
            out.append({"id": i, "score": round(s, 3), "rank": round(near, 4), "overlap": {a: round(b, 2) for a, b in o.items()}} | ({"exact": True, "plain": self.plain(z)} if i in exact else {}))
        # 물어본 말이 똑같이 맞으면 한국에서 살 수 있는 원두를 먼저 보여 준다. 사진은 이름이 맞는 정도가 먼저다.
        home = lambda i: self.by_id[i]["country"] != "KR"
        late = lambda x: 0.1 * self.by_id[x["id"]]["ended"] - x["score"]
        out.sort(key=(lambda x: (-round(x["score"], 2), home(x["id"]), late(x), -x["rank"])) if photo else (lambda x: (-round(x["overlap"]["query"], 1), home(x["id"]), late(x), -x["rank"])))
        if exact:   # 이름이 똑같은 원두가 맨 앞이다. 해외 원두는 똑같이 맞는 국내 원두 셋 뒤에 둔다. 어느 쪽도 빠뜨리지 않는다
            same = [x for x in out if x.get("exact")]; rest = [x for x in out if not x.get("exact")]; mine = [x for x in same if not home(x["id"])]
            near = [x for x in rest if not home(x["id"]) and x["overlap"]["query"] >= 0.85][:0 if mine else 3]
            out = mine + near + [x for x in same if x not in mine] + [x for x in rest if x not in near]
        return out[:max(k, len(exact) + 3)] if exact else out[:k]

    def plain(self, z: str) -> bool:
        """이름이 똑같아도 하나로 정하기엔 너무 짧거나 흔한가. '숲', '에스프레소 블렌드', '브라질', 로스터 이름뿐인 것."""
        rest = re.sub("|".join(sorted(filter(None, map(squeeze, COMMON)), key=len, reverse=True)), "", z)
        return len(z) < 3 or not rest or rest in self.weak or any(z == r[0] for r in self.ros.values())

    def decide(self, hits: list[dict], photo=False) -> str:
        """confirm(확정) / choose(고르기) / none(없음). 틀린 제품을 확정하지 않는 쪽으로 기운다."""
        if not hits: return "none"
        a = hits[0]; gap = round(a["score"] - (hits[1]["score"] if len(hits) > 1 else 0), 3)
        if photo:
            # 이름이 로스터 이름뿐이면 그 로스터의 어느 봉투에나 맞으므로 확정하지 않고 고르게 한다
            if a["overlap"]["name"] >= 0.8 and a["overlap"]["roaster"] >= 0.85 and gap >= 0.08 and not a["overlap"].get("bare"): return "confirm"
            return "choose" if a["overlap"]["name"] >= 0.6 or a["overlap"]["roaster"] >= 0.85 else "none"
        second = hits[1]["overlap"]["query"] if len(hits) > 1 else 0
        if not a.get("exact") and any(x.get("exact") for x in hits): return "choose"
        if a.get("exact"):   # 이름이 똑같은 원두가 하나뿐이고 다른 원두로 읽힐 여지가 없을 때만 확정한다
            if len(hits) > 1 and hits[1].get("exact"): return "choose"
            if not a["plain"] and (second < 0.85 or a["overlap"]["query"] - second >= 0.06): return "confirm"
            return "choose"
        if a["overlap"]["query"] >= 0.85 and a["overlap"]["query"] - second >= 0.06 and not a["overlap"].get("variant"): return "confirm"   # 둘 다 맞으면 고르게 한다
        if a["overlap"]["query"] >= 0.5: return "choose"
        # 로스터나 원두 이름 하나는 분명히 맞았으면 없다고 하지 않고 후보로 보여 준다
        return "choose" if a["overlap"]["query"] >= 0.3 and (a["overlap"]["roaster"] >= 0.75 or a["overlap"]["name"] >= 0.95) else "none"

    @staticmethod
    @lru_cache(4096)
    def core(s: str) -> str: return "".join(t for t in re.findall(r"[a-z]+|[가-힣]+", norm(re.sub(r"(?<=[가-힣]{2})(?:커피|로스터스|로스터리|로스터즈|커피랩|컴퍼니)+(?![가-힣])|(?<![가-힣])카페(?=[가-힣]{2})", " ", s or ""))) if t not in COMMON | FIRM)

    def maker(self, roaster: str, exact=False) -> set[str]:
        """봉투의 로스터 칸에 적힌 로스터가 누구인가. '서가 커피 로스터리'와 '서가로스터리'처럼 업종을 뺀 이름이 같은 것도 찾는다."""
        who, z = [t for t in tokens(roaster) if t not in FIRM], squeeze(re.sub(r"(?i)company|컴퍼니", " ", roaster)); core = self.core; names = {core(x) for x in (roaster, " ".join(re.findall(r"[가-힣]+", roaster)), " ".join(re.findall(r"[A-Za-z]+", roaster)))}; out = set()
        for p in self.items:
            if p["roaster"] in out: continue
            if any(len(n) > 1 and n in (core(p["roaster_ko"]), core(p.get("roaster_en") or p["roaster"])) for n in names) or not exact and who and self.overlap(who, p["id"], z)["roaster"] >= 0.8: out.add(p["roaster"])
        return out

    @cached_property
    def _stuck(self) -> dict[str, set[str]]:
        """블렌드 이름을 띄어쓰기 없이 붙인 것. 3자가 안 되거나 컵노트와 같은 말은 넣지 않는다."""
        cut = lambda x: {squeeze(x), squeeze(re.sub(r"블렌드|블렌딩|blend", "", x, flags=re.I))} if len(x) > 4 else set(); return {p["id"]: {n for x in (p["name_ko"], p["name"], *(p.get("aka") or [])) if x for n in cut(x) if len(n) > 2 and n not in NOTES} if p["kind"] == "블렌드" else set() for p in self.items}
    def stuck(self, i): return self._stuck[i]

    @cached_property
    def vocab(self) -> set[str]:
        """목록과 봉투에 나온 낱말. 사용자의 사진에서는 이 안의 낱말만 기억한다."""
        return set().union(*(printed(self._all(p)) for p in self.items), *(b["words"] for b in self.base))

    @alone
    def learn(self, seen: list[dict]):
        """사용자가 사진을 찍고 직접 고른 원두의 봉투 글(store.seen)을 모아 둔 봉투 글에 보탠다."""
        self.bags = [*self.base, *(b for b in seen if b["id"] in self.by_id)]; [self.__dict__.pop(k, None) for k in ("_rare", "_who", "_new")]

    def kin(self, words: list[str], text: str) -> dict[str, float]:
        """봉투에 적힌 산지와 가공방식이 맞는 원두와 그 정도. 이름을 못 읽었을 때 고를 거리로만 쓴다."""
        z = squeeze(text); land = {k for k, v in LANDS.items() if any(n in z for n in (k, *v.split()))} - ({"인도"} if "인도네시아" in z and "인도" not in z.replace("인도네시아", "") else set()); way = {w for w in WAYS if w in words}; out = {}
        if "decaf" in z or "디카페인" in z: way.add("디카페인")
        for p in self.items:
            o = set(re.split(r"[,/ ]+", p["origin"] or "")); w = set(tokens(f"{p['process'] or ''} {p['name_ko'] or ''}")) & set(WAYS)
            a, b = len(land & o) / len(land | o) if land and p["origin"] else 0, len(way & w) / len(way | w) if way and w else 0
            if ("디카페인" in way) != ("디카페인" in w): a, b = a / 2, b / 2   # 디카페인은 봉투에 꼭 적는다
            if a or b: out[p["id"]] = round(a + b, 2)
        return out

    @alone
    def signs(self, text: str) -> tuple[str | None, dict[str, float], dict[str, float]]:
        """봉투 글자만 보고 짐작한 로스터와, 원두마다 그리고 로스터마다 봉투 글자가 겹치는 정도. 같은 로스터의 봉투는 도안과 글자가 비슷하다.
        짐작일 뿐이라 고를 원두를 보여 줄 때만 쓰고, 확정에는 쓰지 않는다."""
        w = printed(text); by = lambda b: self.by_id[b["id"]]["roaster"]; bags = [b for b in self.bags if b["id"] in self.by_id]
        if not w or not bags: return None, {}, {}
        if not hasattr(self, "_rare"):
            who = {}
            for b in bags: [who.setdefault(x, set()).add(by(b)) for x in b["words"]]
            n = len({by(b) for b in bags}); self._rare = {x: math.log(1 + n / len(r)) for x, r in who.items()}; self._new = 0.6 * math.log(1 + n); self._who = who
        rare = lambda x: self._rare.get(x, self._new); near = {x: {y for y in self._rare if y == x or min(len(x), len(y)) > 3 and abs(len(x) - len(y)) < 3 and like(x, y) >= 0.75} for x in w}; mine = sum(map(rare, w)); each, best = {}, {}
        for b in bags:
            v = set(b["words"]); s = sum(rare(x) for x in w if near[x] & v) / math.sqrt(mine * sum(map(rare, v))); each[b["id"]] = max(each.get(b["id"], 0), s); best[by(b)] = max(best.get(by(b), 0), s)
        plain = self.weak | NOTES | set(WAYS) | {t for k, v in LANDS.items() for t in (k, *v.split())}   # 산지, 품종, 등급, 맛은 어느 로스터의 봉투에나 있다. 이것만 같아서는 로스터를 짐작하지 않는다
        top = sorted(best.items(), key=lambda x: -x[1])[:2]; ok = set().union(*(r for x, y in near.items() if x not in plain and (r := set().union(*(self._who[z] for z in y))) and len(r) <= FEW)); best = {r: s for r, s in best.items() if r in ok}
        return (top[0][0] if top[0][0] in ok and top[0][1] >= SIGN and (len(top) < 2 or top[0][1] >= LEAD * top[1][1]) else None), each, best

    def bag(self, roaster: str, name: str, raw: str, k=8) -> tuple[str, list[dict]]:
        """AI가 칸을 나눠 읽은 봉투를 찾는다. 확정은 로스터 칸이 그 원두의 로스터와 맞고, 이름 칸을 읽었고, '플러스'나 '다크'처럼 제품을 가르는 말도 서로 맞을 때만 한다. 봉투에 원두 이름을 여럿 인쇄해 두고 표시하는 로스터가 있어, 이름 칸이 비면 고르게 한다."""
        known = self.maker(roaster) or self.maker(name, exact=True); mine = lambda i: self.by_id[i]["roaster"] in known
        note = lambda s: [t for t in tokens(s) if t not in NOTES]; title, words = tokens(f"{roaster} {name}"), note(f"{roaster} {name} {raw}"); mark = {VARIANT.get(t, t) for t in tokens(name)} & set(VARIANT.values())
        # '어느 푸른 저녁'과 '어느푸른저녁'처럼 띄어쓰기만 다른 이름. 짧은 이름은 다른 말 속에 우연히 들기 쉬워 보지 않는다
        stuck, every = squeeze(f"{roaster} {name}"), squeeze(f"{roaster} {name} {raw}"); one_word = self.stuck
        only = {*WAYS, "natural", "washed", "honey", "decaf", "디카프", "게이샤", "geisha", "gesha"}
        near = cache(lambda t, titled: any(like(t, a) >= 0.75 or sound(t, a) >= 0.8 for a in (title if titled else words)))
        @cache
        def said(i, titled=False):
            """로스터 이름과 흔한 말을 뺀 원두 이름이 봉투에 얼마나 적혀 있는가."""
            if any(n in (stuck if titled else every) for n in one_word(i)): return 1.0
            names, ro = self.tok[i]; rest = [x for x in ([t for t in n if t not in ro and t not in COMMON] for n in names) if x]
            if not rest: return 0.8 * (mine(i) and any(n and all(near(t, titled) for t in n) for n in names))   # '리밀 블렌드'처럼 로스터 이름이 곧 원두 이름일 때
            if not mine(i): rest = [x for x in rest if len(x) > 1 or x[0] not in only]   # '내추럴 커피'처럼 가공이나 품종뿐인 이름은 어느 봉투에나 적힌 말이라, 로스터가 맞을 때만 센다
            return max((sum(near(t, titled) for t in x) / len(x) for x in rest), default=0)
        kinds = lambda i: {VARIANT.get(t, t) for n in self.tok[i][0] for t in n} & set(VARIANT.values()); seen = {VARIANT.get(t, t) for t in tokens(raw)}
        # 이름 칸에는 '와이칸'만 읽혔어도 봉투에 '다크'가 있고 같은 로스터에 '와이칸 다크'가 있으면 어느 쪽인지 모른다
        twin = lambda i: any(j != i and self.by_id[j]["roaster"] == self.by_id[i]["roaster"] and (kinds(j) - kinds(i)) & seen and said(j) >= min(1, said(i)) for j in self.by_id)
        out = {}
        rest = " ".join([w for w in dict.fromkeys(note(raw)) if not w.isdigit()][:25])
        for q in dict.fromkeys((f"{roaster} {name}", f"{roaster} {rest}", name)):   # 이름 칸이나 로스터 칸을 잘못 읽었어도 나머지 글자로 찾는다
            h = self.search(q, k=40, photo=True) if q.strip() else []; v = self.decide(h, True)
            if v == "confirm" and name.strip() and mine(i := h[0]["id"]) and not h[0]["overlap"]["variant"] and mark <= kinds(i) and not twin(i): return "confirm", h[:k]
            if v != "none": out |= {x["id"]: x for x in h if x["id"] not in out and said(x["id"]) >= 0.5}
        out |= {i: {"id": i, "score": 0.5, "overlap": self.overlap(words, i)} for i in self.by_id if i not in out and (mine(i) and said(i) >= 0.5 or any(n in every for n in one_word(i)))}   # 로스터를 알면 그 로스터의 원두는 모두 견준다
        home = lambda i: (self.by_id[i]["country"] != "KR", self.by_id[i]["ended"])
        sign, each, ros = self.signs(f"{roaster} {name} {raw}"); guess = not known and bool(sign); known = known or ({sign} if sign else set())   # 여기서부터는 고르는 화면이라 짐작한 로스터도 쓴다
        out |= {i: {"id": i, "score": 0.5, "overlap": self.overlap(words, i)} for i in self.by_id if i not in out and (mine(i) and said(i) >= 0.5 or said(i, True) == 1)}   # 이름을 로스터 칸에 읽었거나 소리만 비슷한 것
        fit = lambda i: round(said(i, True) + 0.5 * mine(i) + (0.5 if each.get(i, 0) >= 0.7 else 0), 1)
        best = sorted(out.values(), key=lambda x: (-fit(x["id"]), not mine(x["id"]), -round(said(x["id"]), 1), home(x["id"])[0], -round(self.overlap(words, x["id"])["query"], 2), home(x["id"])[1]))
        # 로스터를 알면 그 로스터의 원두를 모두 준다. 비슷한 이름, 봉투 글자가 겹치는 것, 블렌드인지 적혀 있으면 그쪽을 먼저 둔다
        one, mix = "single origin" in norm(raw), "blend" in norm(raw) or "블렌드" in raw; kind = "싱글오리진" if one and not mix else "블렌드" if mix and not one else None
        kin = self.kin(words, f"{roaster} {name} {raw}")
        near_by = lambda i: (-round(said(i, True), 1), -round(said(i), 1), -round(each.get(i, 0), 1), -kin.get(i, 0), bool(kind) and self.by_id[i]["kind"] != kind, home(i), self.by_id[i]["name_ko"])
        wide = sorted((i for i in self.by_id if mine(i)), key=near_by)[:WIDE]; sure = {x["id"] for x in best if said(x["id"], True) == 1}
        if not wide:   # 로스터를 짐작도 못 했으면, 글자가 조금이라도 겹치는 로스터 두 곳의 원두 가운데 비슷한 것을 뒤에 붙인다
            weak = sorted((r for r in ros if ros[r] >= 0.2), key=lambda r: -ros[r])[:2]; ids = [x["id"] for x in best[:5]]; hint = [i for i in sorted((i for i in self.by_id if self.by_id[i]["roaster"] in weak and i not in ids and (said(i) > 0 or each.get(i, 0) >= 0.2)), key=near_by)][:3]
            order = ids + hint + [x["id"] for x in best[5:LONG] if x["id"] not in hint]
        elif guess and name.strip() and best and best[0]["id"] in sure: order = [x["id"] for x in best[:5]] + [i for i in wide if i not in {x["id"] for x in best[:5]}][:3] + [x["id"] for x in best[5:SHOW]] + wide   # 로스터는 짐작일 뿐이므로 읽은 이름이 맞는 원두를 먼저 둔다
        elif best and best[0]["id"] in sure and mine(best[0]["id"]): order = [x["id"] for x in best[:SHOW]] + wide
        else: order = wide[:5] + ([x["id"] for x in best if not mine(x["id"]) and said(x["id"], True) >= 0.5][:3] if name.strip() or not sign else []) + wide[5:]   # 짐작이 틀렸을 때를 위해 이름이 비슷한 다른 로스터의 원두도 조금 둔다
        order = list(dict.fromkeys(order)); v = "choose" if order and (best or wide or not name.strip()) else "none"   # 이름을 읽었는데 글자가 조금 겹치는 것뿐이면 못 찾은 것이다. 비슷한 것은 그 아래에 보여 준다
        # 이름과 로스터가 함께 맞은 것이 없으면, 산지와 가공이 같은 원두를 맨 뒤에 붙인다. 하나도 못 찾았어도 여기서 고를 수 있다
        ro = set() if wide else self.roasters_in(raw)   # 로스터 이름이 다른 칸이나 작은 글씨에만 있을 때
        far = [] if any(mine(i) and i in sure for i in order) else sorted((i for i in self.by_id if i not in order and (i in kin or self.by_id[i]["roaster"] in ro)), key=lambda i: (self.by_id[i]["roaster"] not in ro, -round(said(i), 1), -kin.get(i, 0), bool(kind) and self.by_id[i]["kind"] != kind, home(i), self.by_id[i]["name_ko"]))[:KIN]
        return v, [{"id": i, "score": max(0.3, fit(i) / 1.5), "overlap": self.overlap(words, i), "more": n >= SHOW or i in far, "sure": bool(wide) or i in sure} for n, i in enumerate(order + far)]

    def suggest(self, q: str, k=5) -> list[str]:
        """입력하는 동안 보여 줄 후보. 덜 친 낱말도 찾는다."""
        words = [w for w in (squeeze(x) for x in q.split()) if w]
        hit = [p for p in self.items if words and all(w in self.sq[p["id"]] for w in words)]
        first = lambda p: 0 if squeeze(p["name_ko"]).startswith(words[0]) or squeeze(p["name"]).startswith(words[0]) else 1
        same = [self.by_id[i] for i in self.same.get(squeeze(q), [])]
        out = [p for p in sorted(hit, key=lambda p: (p["country"] != "KR", p["ended"], first(p), len(p["name_ko"]))) if p not in same]
        mine = [p for p in same if p["country"] == "KR"]; far = [p for p in same if p not in mine]; near = [p for p in out if p["country"] == "KR"][:0 if mine else 3]
        return [p["id"] for p in (mine + near + far + [p for p in out if p not in near])[:max(k, len(same) + len(near))]]

    def similar(self, text: str, method="filter", k=3, skip=()) -> list[dict]:
        """공식 추출법이 없을 때 보여 줄 비슷한 원두. 산지와 가공방식이 같은 것을 먼저 고른다."""
        q = norm(text); words = tokens(text); out = []
        for i, p in self.by_id.items():
            if i in skip or not any(r["method"] == method and r["scope"] == "bean" and r["mode"] != "source" for r in p["recipes"]): continue
            parts = [(p[k] or "").split(", ") for k in ("origin", "process")]; same = [x for v in parts for x in v if x and x in q]
            fit = sum(sum(x in q for x in v if x) / len(v) for v in parts)   # 네 나라를 섞은 블렌드는 한 나라가 같아도 그만큼만 비슷하다
            if same: out.append({"id": i, "score": round(self.overlap(words, i)["query"] + 0.3 * fit + (0.2 if p["country"] == "KR" and not p["ended"] else 0), 3), "why": same})   # 같은 점이 없으면 참고로도 보여 주지 않는다
        return sorted(out, key=lambda x: -x["score"])[:k]
