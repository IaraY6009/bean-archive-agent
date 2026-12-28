"""원두 목록 검색. 글자 검색(FTS5 trigram)으로 후보를 모은 뒤, 이름이 실제로 겹치는 정도로 다시 줄 세운다."""
import difflib, json, math, re, sqlite3, unicodedata
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
# 어느 봉투에나 있는 말. 제품을 가려내는 데 쓰지 않는다.
COMMON = set("coffee roasters roaster roastery roasted roast coffees beans bean whole filter espresso specialty net wt weight single origin blend the of and de la el lab 커피 원두 로스터스 로스터리 커피랩 에스프레소 필터 블렌드 싱글오리진 홀빈 스페셜티 레시피 추출법".split())
SAME = {"geisha": "gesha", "게샤": "게이샤", "블랜드": "블렌드", "디카프": "디카페인", "디캐프": "디카페인", "decaffeinated": "decaf", "수세식": "워시드", "건식": "내추럴", "네추럴": "내추럴", "natural": "내추럴", "washed": "워시드", "lavado": "워시드", "honey": "허니", "decaf": "디카페인", "anaerobic": "무산소", "오가닉": "유기농", "organic": "유기농", "딸기": "스트로베리", "수박": "워터멜론", "복숭아": "피치", "장미": "로즈",
        "버본": "버번", "부르봉": "버번", "핑크버본": "핑크버번", "핑크부르봉": "핑크버번", "후일라": "우일라", "내츄럴": "내추럴", "애너로빅": "무산소", "에너로빅": "무산소", "아나에로빅": "무산소", "아나에어로빅": "무산소", "언에어로빅": "무산소", "아줄": "아술", "아시엔다": "하시엔다", "인헤르또": "인헤르토", "잔슨": "잰슨",
        "예가체페": "예가체프", "이르가체페": "예가체프", "뚱구리": "퉁구리", "웨웨테낭고": "우에우에테낭고", "고구구": "고고구", "시다모": "시다마", "세이": "sey"}

# 이 말이 원두 이름에 있는데 물어본 말에는 없으면 다른 제품일 수 있다(클래식 블렌드와 클래식 플러스 블렌드).
VARIANT = {"plus": "플러스", "dark": "다크", "light": "라이트", "drip": "드립", "limited": "리미티드", "디카페인": "디카페인"}

# 추출법을 모으지 못한 유명 브랜드. 이름이 비슷한 다른 로스터의 원두로 착각하지 않게 한다.
ABSENT = re.compile(r"(?<![a-z가-힣])(?:스타벅스|starbucks|이디야|ediya|투썸|twosome|블루 ?보틀|blue ?bottle|폴 ?바셋|paul ?bassett|할리스|hollys|메가 ?커피|메가 ?mgc|mega ?mgc|컴포즈|빽다방|커피빈(?![가-힣])|coffee ?bean ?(?:&|and)|네스프레소|nespresso|일리(?: ?커피|(?![가-힣]))|illy(?![a-z])|라바짜|lavazza)", re.I)


def norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))
    return unicodedata.normalize("NFC", s).lower().replace("스윗", "스위트")


def tokens(s: str) -> list[str]:
    s = re.sub(r"(?i)\b(lote?|로테|로트) ([a-z]|\d{1,2})\b", lambda m: f"lote{'abcdefghij'[int(m[2]) % 10] if m[2].isdigit() else m[2]}", s or "")   # '로테 B'처럼 한 글자로 갈리는 이름
    s = re.sub(r"(?<![가-힣])([가-힣])~? (?=커피|블렌드)", r"\1", s)   # '킨 커피'와 '킨커피', '어 블렌드'와 '어블렌드'를 같은 말로 본다(한 글자 낱말은 아래에서 버려지기 때문)
    s = re.sub(r"([가-힣]{2,})커피(?![가-힣])", r"\1 커피", s)   # '펠트커피'와 '펠트'
    out = [SAME.get(t, t) for t in re.findall(r"[a-z]+|[가-힣]+|\d{3,}|[぀-ヿ一-鿿]+", norm(s))]
    return list(dict.fromkeys(t for t in out if len(t) > 1))


def squeeze(s: str) -> str: return re.sub(r"[^a-z가-힣0-9぀-ヿ一-鿿]", "", norm(s))


@lru_cache(200000)
def sound(a: str, b: str) -> float:
    """외국어를 한글로 적는 방식의 차이(패럴렐/패러렐, 말라워/말라오)를 자모 단위로 비교한다."""
    if min(len(a), len(b)) < 3 or not ("가" <= a[0] <= "힣" and "가" <= b[0] <= "힣"): return 0.0
    return difflib.SequenceMatcher(None, unicodedata.normalize("NFD", a), unicodedata.normalize("NFD", b)).ratio()


def like(a: str, b: str) -> float:
    if a == b: return 1.0
    if (r := sound(a, b)) >= 0.75: return max(0.8 * r, _like(a, b))   # 소리만 비슷하면 점수를 깎아 확정보다 후보 제시로 가게 한다
    return _like(a, b)


@lru_cache(200000)
def _like(a: str, b: str) -> float:
    if min(len(a), len(b)) >= 4 and (a in b or b in a) and min(len(a), len(b)) / max(len(a), len(b)) >= 0.6: return 0.9
    if min(len(a), len(b)) < 3 or abs(len(a) - len(b)) > 2: return 0.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r if r >= (0.8 if len(a) >= 5 or "가" <= a[0] <= "힣" and len(a) >= 4 else 0.86) else 0.0


class Index:
    def __init__(self, path=DATA / "catalog.json"):
        self.items = json.loads(Path(path).read_text(encoding="utf-8")); self.by_id = {p["id"]: p for p in self.items}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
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
            ids = [r[0] for r in self.db.execute("select id from f where f match ? order by bm25(f)", (m,))]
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
        a = hits[0]; gap = a["score"] - (hits[1]["score"] if len(hits) > 1 else 0)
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
