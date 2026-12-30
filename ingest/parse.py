"""로스터 상품 페이지에서 뽑은 공식 추출법의 '숫자'와 검토에서 고친 값을 합쳐 data/catalog.json을 만든다.

사용: uv run ingest/parse.py
  해외는 overseas.json, 국내는 korea_all.json, korea_more.json, unspecialty.json, korea_new.json, korea_recipes.json, korea_chains.json에 뽑아 둔 값을 쓰므로 원본 페이지가 없어도 같은 목록이 나온다.
  값을 고칠 때는 catalog.json이 아니라 review.json(원두 정보)과 review_recipes.json(추출법)에 적고 다시 만든다.
사용: uv run ingest/parse.py <페이지 폴더> <상품 피드 폴더> <두 번째로 모은 페이지 폴더>
  받아 둔 해외 페이지에서 다시 뽑아 overseas.json부터 새로 만든다.
- 네트워크에 접속하지 않는다. 상품 설명문과 사진은 저장하지 않고 숫자와 출처 주소만 남긴다.
- 원문에 없는 숫자가 하나라도 들어가면 그 추출법은 버린다(evidence_ok).
"""
import collections, html, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server.check import check

HERE = Path(__file__).resolve().parent
ROASTERS = {
    "onyxcoffeelab.com": ("Onyx Coffee Lab", "오닉스 커피랩", "US"),
    "www.vervecoffee.com": ("Verve Coffee Roasters", "버브 커피 로스터스", "US"),
    "www.klatchcoffee.com": ("Klatch Coffee", "클래치 커피", "US"),
    "monogramcoffee.com": ("Monogram Coffee", "모노그램 커피", "CA"),
    "www.49thcoffee.com": ("49th Parallel Coffee Roasters", "포티나인스 패러렐", "CA"),
    "www.assemblycoffee.co.uk": ("Assembly Coffee", "어셈블리 커피", "GB"),
    "ozonecoffee.co.uk": ("Ozone Coffee", "오존 커피", "GB"),
    "rightsidecoffee.com": ("Right Side Coffee", "라이트 사이드 커피", "ES"),
    "nomadcoffee.es": ("Nomad Coffee", "노마드 커피", "ES"),
    "onacoffee.com.au": ("ONA Coffee", "오나 커피", "AU"),
    "philocoffea.com": ("PHILOCOFFEA", "필로코페아", "JP"),
}
NOT_BEAN = r"(?i)stocking stuffer|collection|tasting box|mug|shirt|gift|subscri|suscrip|grinder|molino|kettle|dripper|carafe|chai|syrup|bundle|pack\b|curso|taza|class|bowls|cafe only|calendar|drip bag|ドリップバッグ|セット|ギフト|定期|steeped|instant|capsule|pods?\b|sampler|flight"
ORIGINS = {"Ethiopia": "에티오피아", "Kenya": "케냐", "Rwanda": "르완다", "Burundi": "부룬디", "Colombia": "콜롬비아", "Costa Rica": "코스타리카", "Guatemala": "과테말라", "Honduras": "온두라스", "El Salvador": "엘살바도르", "Nicaragua": "니카라과", "Panama": "파나마", "Brazil": "브라질", "Peru": "페루", "Ecuador": "에콰도르", "Bolivia": "볼리비아", "Mexico": "멕시코", "Indonesia": "인도네시아", "Sumatra": "인도네시아", "Yemen": "예멘", "China": "중국", "India": "인도", "Papua New Guinea": "파푸아뉴기니", "Tanzania": "탄자니아", "Uganda": "우간다"}
ORIGIN_KO = ORIGINS | {"Vietnam": "베트남", "Cameroon": "카메룬", "Timor-Leste": "동티모르", "Thailand": "태국", "Myanmar": "미얀마"}
ES_JP = {"Etiopía": "Ethiopia", "Kenia": "Kenya", "Ruanda": "Rwanda", "Brasil": "Brazil", "Perú": "Peru", "Panamá": "Panama", "México": "Mexico", "エチオピア": "Ethiopia", "ケニア": "Kenya", "コロンビア": "Colombia", "コスタリカ": "Costa Rica", "グアテマラ": "Guatemala", "ホンジュラス": "Honduras", "パナマ": "Panama", "ブラジル": "Brazil", "ルワンダ": "Rwanda", "ペルー": "Peru", "エクアドル": "Ecuador", "ボリビア": "Bolivia", "インドネシア": "Indonesia"}
PROCESSES = [("무산소 발효", r"(?i)anaer[oó]bi|アナエロビック"), ("카보닉 매서레이션", r"(?i)carbonic"), ("허니", r"(?i)\bhoney\b|ハニー"), ("내추럴", r"(?i)\bnatural\b|ナチュラル"), ("워시드", r"(?i)\bwashed\b|\blavado\b|ウォッシュド|水洗"), ("디카페인", r"(?i)\bdecaf|descafeinado|デカフェ")]


def text(path):
    t = path.read_text(encoding="utf-8", errors="ignore")
    t = re.sub(r"<(script|style|svg|noscript|header|footer).*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"</(p|div|li|tr|h\d|td|th|span|dt|dd)>|<br\s*/?>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ").replace("\u202f", " ")
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t]+", " ", t))


def f2c(f): return round((f - 32) * 5 / 9)
def num(s): return float(s.replace(",", "."))
def sec(s):
    m, x = s.split(":"); return int(m) * 60 + int(x)


def rec(method, tool, ev, **k):
    r = dict(method=method, tool=tool, dose_g=None, water_g=None, yield_g=None, temp_c=None, time_s=None, grind=None, ratio=None, steps=[])
    r.update(k); r["_ev"] = re.sub(r"\s*\n\s*", " / ", ev.strip()); return r


def esp(ev, dose, out, t=None, temp=None):
    return rec("espresso", "에스프레소 머신", ev, dose_g=dose, yield_g=out, time_s=t, temp_c=temp)


def steps(rows): return [dict(t=t, to_g=g, label=l) for t, g, l in rows]


def onyx(t):
    out = []
    m = re.search(r"Overview\n(?P<tool>[^\n]*)\nCoffee: (\d+)g\nWater: (\d+)g @ (\d+)°F\nGrind\n(\d+)µm.*?Recipe\n(?P<s>.*?)Drain (\d+:\d+)", t, re.S)
    if m:
        s = [(sec(a), float(g), "뜸 들이기" if "Bloom" in l else "나선으로 붓기" if "Spiral" in l else "붓기") for a, l, g in re.findall(r"(\d+:\d\d) -\s*(\w[^\n]*?) - (\d+)g", m["s"])]
        out.append(rec("filter", m["tool"].replace("&", "+"), m[0].split("Ready")[0], dose_g=num(m[2]), water_g=num(m[3]), temp_c=[f2c(int(m[4]))] * 2, grind=f"{m[5]}µm", time_s=[sec(m[7])] * 2, steps=steps(s), _f=int(m[4])))
    m = re.search(r"Overview\nCoffee: (\d+)g\nYield: (\d+)g\nRecipe\nLine Pressure: ([^\n]+)\n9 Bar: (\d+)s", t)
    if m: out.append(esp(m[0], num(m[1]), [num(m[2])] * 2, [int(m[4])] * 2) | {"note": f"낮은 압력 {m[3]} 뒤 9bar로 {m[4]}초"})
    return out


def verve(t):
    out = []; i = t.find("Verve's Coffee Department"); b = t[i:i + 900].split("Verve Coffee Calculator")[0]
    for m in re.finditer(r"\n([^\n]+)\nCoffee\s+([\d.]+)g\nGrind\s+([^\n]+)\nWater\s+([\d.]+)g\nRatio\s+([^\n]+)\nTime\s+(\d+:\d\d)", b):
        g = {"Medium": "중간", "Med-Fine": "중간보다 곱게", "Med/Fine": "중간보다 곱게", "Med-Coarse": "중간보다 굵게", "Med/Coarse": "중간보다 굵게"}.get(m[3].strip(), m[3])
        out.append(rec("filter", m[1].strip(), m[0], dose_g=num(m[2]), water_g=num(m[4]), time_s=[sec(m[6])] * 2, grind=g))
    return out


def klatch(t):
    m = re.search(r"Dose: ([\d.]+) ?g[^\n]*\nTemperature: \d+°F \[(\d+)°C\]\nTime: (\d+)(?:-(\d+))? seconds\nOut: ([\d.]+) ?g", t)
    return [esp(m[0], num(m[1]), [num(m[5])] * 2, [int(m[3]), int(m[4] or m[3])], [int(m[2])] * 2)] if m else []


def monogram(t):
    out = []
    m = re.search(r"Dose: 21g\nBrewing Water: 340g.*?2\.5-3 minutes", t, re.S)
    if m and "250 grams total" in m[0]:
        out.append(rec("filter", "푸어오버 드리퍼", m[0], dose_g=21, water_g=340, temp_c=[f2c(200)] * 2, time_s=[150, 180], grind="중간보다 굵게", _f=200, steps=steps([(0, 50, "뜸 들이기"), (30, 250, "가운데서 바깥으로 붓기"), (None, 340, "물이 거의 빠지면 마지막 붓기")])))
    m = re.search(r"Dose: (\d+) grams in\nOutput: (\d+)-(\d+) grams out\nTime: (\d+)-(\d+) sec", t)
    if m: out.append(esp(m[0], num(m[1]), [num(m[2]), num(m[3])], [int(m[4]), int(m[5])]))
    return out


def p49(t):
    m = re.search(r"(\d+) grams of freshly ground coffee / Timer for (\d+) - (\d+) seconds / Pull (\d+) - (\d+) grams of liquid espresso / Grouphead at (\d+) - (\d+)°F", t)
    if m: return [esp(m[0], num(m[1]), [num(m[4]), num(m[5])], [int(m[2]), int(m[3])], [f2c(int(m[6])), f2c(int(m[7]))]) | {"_f": 1}]
    m = re.search(r"1 ?g(?:ram)? of (?:freshly ground )?coffee to 16-17g water / Slurry temperature \(coffee\+water\): [^–]+– (\d+) - (\d+)", t)
    return [rec("filter", "필터", m[0], ratio="1:16~17", temp_c=[int(m[1]), int(m[2])])] if m else []


def assembly(t):
    m = re.search(r"\nRecipe\n(.{20,560}?)Tip:", t, re.S)
    if not m: return []
    b = m[1]; q = re.search(r"Ratio - (\d+)g to (\d+)(ml|g)", b); w = re.search(r"Temp - (\d+)°C", b)
    if not q: return []
    temp = [int(w[1])] * 2 if w else None
    if b.startswith("Espresso"):
        s = re.search(r"Time - (\d+) - (\d+) sec", b)
        return [esp(b, num(q[1]), [num(q[2])] * 2, [int(s[1]), int(s[2])] if s else None, temp)]
    s = re.search(r"Time - (\d+:\d\d)-(\d+:\d\d)", b); bl = re.search(r"Bloom - (\d+)g, (\d+) sec", b); p = re.search(r"pour to (\d+)g.*?to (\d+)g", b, re.S)
    st = steps([(0, num(bl[1]), "뜸 들이기"), (int(bl[2]), num(p[1]), "원을 그리며 붓기"), (None, num(p[2]), "물이 가루까지 내려갈 때마다 세 번 나눠 붓기")]) if bl and p else []
    tool = "원뿔형 드리퍼" if "conical" in b else "바닥이 평평한 드리퍼" if "flat" in b else "드리퍼"
    return [rec("filter", tool, b, dose_g=num(q[1]), water_g=num(q[2]), temp_c=temp, time_s=[sec(s[1]), sec(s[2])] if s else None, steps=st)]


def ozone(t):
    m = re.search(r"(?i)recipe[^\n]*\n(?P<b>Dose: ([\d.]+)g\n(?:Time|Yield)[^\n]+\n(?:Time|Yield)[^\n]+)", t)
    if not m: return []
    b = m["b"]; y = re.search(r"Yield: ([\d.]+)g", b); s = re.search(r"Time: (\d+)(?: ?(?:to|-) ?(\d+))? sec", b)
    return [esp(b, num(m[2]), [num(y[1])] * 2, [int(s[1]), int(s[2] or s[1])])] if y and s else []


def rightside(t):
    i = t.find("Receta de extracci"); b = t[i:].split("Tueste y envío")[0] if i >= 0 else ""
    w = re.search(r"(\d+) ?ºC", b); temp = [int(w[1])] * 2 if w else None
    m = re.search(r"Dosis: ([\d.,]+) ?g\s*·\s*Yield: ([\d.,]+) ?g\s*·\s*Tiempo: (\d+)", b)
    if m: return [esp(b, num(m[1]), [num(m[2])] * 2, [int(m[3])] * 2, temp)]
    m = re.search(r"añadir ([\d.,]+) ?g de café.*?pulsos: ([\dg +]+)\((\d+) ?g.*?~ ?(\d+:\d\d)", b, re.S)
    if not m: return []
    acc = 0; s = []
    for k, g in enumerate(re.findall(r"(\d+) ?g", m[2])):
        acc += int(g); s.append((0 if k == 0 else None, acc, "뜸 들이기" if k == 0 else "붓기"))
    return [rec("filter", "V60", b, dose_g=num(m[1]), water_g=num(m[3]), temp_c=temp, time_s=[sec(m[4])] * 2, grind="중간보다 굵게" if "medio gruesa" in b else None, steps=steps(s), _sum=True)]


def nomad(t):
    m = re.search(r"Método: ([^\n]+)\n.*?Café: (\d+) ?g\nAgua: (\d+) ?g\nTemperatura: (\d+) ?°C(.*?)Tiempo total de extracción: (\d+:\d\d)", t, re.S)
    if not m: return []
    s = [(sec(a), float(g), "뜸 들이기" if k == 0 else "붓기") for k, (g, a) in enumerate(re.findall(r"(\d+) ?g: (\d\d:\d\d) >", m[5]))]
    return [rec("filter", m[1], m[0], dose_g=num(m[2]), water_g=num(m[3]), temp_c=[int(m[4])] * 2, time_s=[sec(m[6])] * 2, steps=steps(s))]


def ona(t):
    i = t.find("AGE BEST USED"); b = t[i:i + 520].split("FREEZE DATE")[0] if i >= 0 else ""
    m = re.search(r"Dose ([\d.]+)g in the portafilter to extract ([\d.]+)g in the cups in (\d+) seconds at ([\d.]+) degrees", b)
    if m: return [esp(b, num(m[1]), [num(m[2])] * 2, [int(m[3])] * 2, [num(m[4])] * 2)]
    m = re.search(r"DOSE\n([\d.]+)g\nEXTRACTION\n([\d.]+)g[^\n]*\nEXTRACTION TIME\n(\d+) ?- ?(\d+) sec", b)
    if m:
        w = re.search(r"TEMPERATURE\n([\d.]+)°C", b)
        return [esp(b, num(m[1]), [num(m[2])] * 2, [int(m[3]), int(m[4])], [num(w[1])] * 2 if w else None)]
    m = re.search(r"Dose ([\d.]+)g in a V60 and add (\d+)g of water in (\d) pours of (\d+)g at (\d+) degrees C\. Start with a (\d+)g bloom for (\d+) seconds.*?finish at (\d+:\d\d)", b, re.S)
    if m:
        n, g = int(m[3]), int(m[4]); s = [(0, g, "뜸 들이기"), (int(m[7]), 2 * g, "붓기")] + [(None, k * g, "물이 다 빠지면 붓기") for k in range(3, n + 1)]
        return [rec("filter", "V60", b, dose_g=num(m[1]), water_g=num(m[2]), temp_c=[int(m[5])] * 2, time_s=[sec(m[8])] * 2, steps=steps(s), _sum=True)]
    return []


def philo(t):
    m = re.search(r"抽出レシピ ?｜([^\n]+)\n豆：(\d+)g（([^）]+)）(.*?)お湯：(\d+)g ?（(\d+)℃([^）]*)）(.*?)(\d+:\d\d)\n落ち切り", t, re.S)
    if not m: return []
    s = [(sec(a), float(g), "뜸 들이기" if k == 0 else "붓기") for k, (a, g) in enumerate(re.findall(r"(\d+:\d\d)\n(\d+)g（", m[8]))]
    late = re.search(r"([\d,]+)投目は(\d+)℃", m[7])
    grind = {"中粗挽き": "중간보다 굵게", "粗挽き": "굵게", "中挽き": "중간"}.get(m[3], m[3]); k = re.search(r"で([\d−\-〜~]+)クリック", m[4])
    r = rec("filter", "V60 (4:6 방식)" if "4:6" in m[1] else "하리오 V60", m[0], dose_g=num(m[2]), water_g=num(m[5]), temp_c=[int(m[6])] * 2, time_s=[sec(m[9])] * 2, steps=steps(s), grind=grind + (f", 코만단테 {k[1].replace('−', '~')}클릭" if k else ""))
    if late: r["note"] = f"{late[1].replace(',', '·')}번째 물은 {late[2]}℃로 낮춘다"
    return [r]


PARSERS = {"onyxcoffeelab.com": onyx, "www.vervecoffee.com": verve, "www.klatchcoffee.com": klatch, "monogramcoffee.com": monogram, "www.49thcoffee.com": p49, "www.assemblycoffee.co.uk": assembly, "ozonecoffee.co.uk": ozone, "rightsidecoffee.com": rightside, "nomadcoffee.es": nomad, "onacoffee.com.au": ona, "philocoffea.com": philo}


def evidence_ok(r):
    """추출법의 모든 숫자가 원문 구절 안에 있는지 확인한다. 화씨 환산과 붓는 양의 합산만 예외로 다시 계산한다."""
    ev = r["_ev"].replace(",", "."); have = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", ev)}
    want = [r["dose_g"], r["water_g"], *(y / 2 if "_twice" in r else y for y in r["yield_g"] or [])]
    if "_f" not in r: want += r["temp_c"] or []
    if any(v is not None and float(v) not in have for v in want): return False
    times = {sec(x) for x in re.findall(r"\d+:\d\d", ev)} | {int(x) for x in have if x == int(x)} | {int(x * 60) for x in have} | {int(a) * 60 + int(b) for a, b in re.findall(r"(\d+) ?(?:min\w*\.? |m ?|분 ?)(\d+) ?(?:s|초)", ev)} | {int(a) * 60 for a in re.findall(r"(\d+) ?(?:분|m\b)", ev)}
    if any(v not in times for v in r["time_s"] or []): return False
    if any(s["t"] not in times | {0, None} for s in r["steps"]): return False
    if r.get("_sum"): return r["steps"][-1]["to_g"] == r["water_g"]
    return all(float(s["to_g"]) in have for s in r["steps"])


def clean(title):
    """상품명 앞의 판매 안내를 떼고 (이름, 판매 종료 여부)를 돌려준다."""
    t = html.unescape(title); ended = bool(re.search(r"^Archive:|【終売】", t))
    t = re.sub(r"<br\s*/?>", " ", re.sub(r"【[^】]*】", "", t)); return re.sub(r"\s+", " ", re.sub(r"^Archive:\s*", "", t.strip())).strip(), ended


def only(found): return found[0] if len(set(found)) == 1 else None


def describe(p, body):
    s = p["title"] + " " + " ".join(p.get("tags") or []); full = s + " " + body[:2500]
    pick = lambda z: next((en for en in ORIGINS if re.search(rf"\b{en}\b", z)), None) or next((en for es, en in ES_JP.items() if es in z), None)
    en = pick(p["title"]) or pick(s) or only([k for k in ORIGINS if re.search(rf"\b{k}\b", body)])
    proc = next((k for k, r in PROCESSES if re.search(r, p["title"])), None) or only([k for k, r in PROCESSES if re.search(r, full)])
    n = re.search(r"(?i)(?:tasting notes|flavou?r notes|taste notes|notas(?: de cata)?|cupping notes|notes)\s*:\s*([^\n|•<]{4,90})", re.sub(r"<[^>]+>", "\n", p.get("body_html") or ""))
    notes = n[1].strip(" .") if n else ", ".join(x.split(".", 1)[1] for x in p.get("tags") or [] if x.startswith("Taste Notes."))
    return en, proc, html.unescape(notes) or None


def same(n): return re.sub(r"블렌드|블랜드|블렌딩|블랜딩|커피|원두|\W|_", "", n.lower().replace("네추럴", "내추럴").replace("내츄럴", "내추럴").replace("인헤르또", "인헤르토"))


def review(products):
    """사람과 검토 에이전트가 원본을 보고 확인한 고침(review.json). 번호를 매긴 뒤에 적용해 이미 저장된 원두의 번호가 바뀌지 않는다.
    was가 지금 값과 다르면 원본이 달라진 것이므로 멈춘다."""
    f = HERE / "review.json"; by = {p["id"]: p for p in products}; out, bad = set(), []
    for x in json.loads(f.read_text(encoding="utf-8")) if f.exists() else []:
        p = by.get(x["id"])
        if not p: bad.append(f"{x['id']} 없음"); continue
        if x.get("drop"): out.add(x["id"]); continue
        if p.get(x["field"]) != x["was"] and p.get(x["field"]) != x["to"]: bad.append(f"{x['id']} {x['field']}: {p.get(x['field'])!r} (적힌 값 {x['was']!r})"); continue
        p[x["field"]] = x["to"]
    if bad: raise SystemExit("review.json이 지금 자료와 맞지 않습니다:\n" + "\n".join(bad))
    return [p for p in products if p["id"] not in out]


TOOL = {"V60": "하리오 V60", "V60 (4:6 방식)": "하리오 V60 (4:6 방식)", "핸드드립": "드리퍼", "푸어오버 드리퍼": "드리퍼", "필터": "드리퍼", "Dwell": "드웰 드리퍼", "Aeropress": "에어로프레스", "AEROPRESS (INVERT)": "에어로프레스 (뒤집어서)", "April 드리퍼": "에이프릴 드리퍼",
        "Origami + Kalita Wave 185": "오리가미 + 칼리타 웨이브 185 필터", "Origami + Hario Cone": "오리가미 + 하리오 원뿔 필터", "Origami + Cafec Cone": "오리가미 + 카펙 원뿔 필터", "Orea V4": "오레아 V4", "Orea": "오레아", "Orea Baby O": "오레아 베이비 O"}
def spell(r):
    """국내와 해외를 따로 읽어 갈린 기구·분쇄도 표기를 하나로 맞춘다."""
    r["tool"] = TOOL.get(r["tool"], r["tool"])
    if g := r.get("grind"):
        g = re.sub(r"(?<=\d) ?(?:µm|㎛|um|μm)", "μm", g); g = re.sub(r"(?<=\d) ?[-–] ?(?=\d)", "~", g).replace("EK43s", "EK43S")
        r["grind"] = re.sub(r"(코만단테(?: C40| MK4)? (?:약 )?\d+(?:~\d+)?)(?![\d~]|클릭)", r"\1클릭", g)


def review_recipes(products):
    """검토에서 확인한 추출법 고침(review_recipes.json). 공통·전용을 세기 전에 적용한다. was가 지금 값과 다르면 멈춘다."""
    f = HERE / "review_recipes.json"; by = {p["id"]: p for p in products}; bad = []
    for x in json.loads(f.read_text(encoding="utf-8")) if f.exists() else []:
        for i in x["ids"]:
            p = by.get(i)
            if not p: bad.append(f"{i} 없음"); continue
            if a := x.get("add"):
                if not evidence_ok(a): bad.append(f"{i} {a['tool']}: 근거에 없는 숫자가 있음"); continue
                spell(b := json.loads(json.dumps(a)) | dict(_own_ev=True)); bare = lambda r: {k: v for k, v in r.items() if k[0] != "_"}
                if all(bare(r) != bare(b) for r in p["recipes"]): p["recipes"].append(b)
                continue
            hit = [r for k, r in enumerate(p["recipes"]) if (x["index"] == k if "index" in x else r["tool"] == x["tool"] and x.get("dose", r["dose_g"]) == r["dose_g"])]
            if len(hit) != 1: bad.append(f"{i} {x.get('tool', x.get('index'))}: 맞는 추출법 {len(hit)}개"); continue
            r = hit[0]
            if x.get("drop"): p["recipes"].remove(r); continue
            for k, v in x.get("set", {}).items():
                if k in x.get("was", {}) and r.get(k) not in (x["was"][k], v): bad.append(f"{i} {r['tool']} {k}: {r.get(k)!r} (적힌 값 {x['was'][k]!r})")
                r[k] = v
            if e := x.get("ev"): r["_more"] = e
            if (n := x.get("note")) and n not in (r.get("note") or ""): r["note"] = f"{r['note']}. {n}" if r.get("note") else n
    if bad: raise SystemExit("review_recipes.json이 지금 자료와 맞지 않습니다:\n" + "\n".join(bad))


def overseas(pages, feeds, more):
    """받아 둔 해외 상품 페이지에서 원두와 추출법을 뽑아 overseas.json에 적는다. 페이지가 없는 컴퓨터에서는 이 파일로 목록을 만든다."""
    products, dropped = [], collections.Counter()
    for host, (name, ko, cc) in ROASTERS.items():
        feed = {p["handle"]: p for p in json.loads((feeds / f"p_{host}.json").read_text(encoding="utf-8"))["products"]}
        for f in sorted(pages.glob(f"{host}__*.html")):
            h = f.stem.split("__", 1)[1]; p = feed.get(h) or next((v for k, v in feed.items() if re.sub("[^a-zA-Z0-9-]", "_", k)[:90] == h), None)
            if not p or re.search(NOT_BEAN, p["title"] + " " + (p.get("product_type") or "")): dropped["원두가 아님"] += 1; continue
            t = text(f); rs = PARSERS[host](t)
            if host == "monogramcoffee.com": rs = [r for r in rs if r["method"] == ("espresso" if re.search("(?i)espresso", p["title"]) else "filter")]
            if not rs: dropped[f"{name}: 추출법 없음"] += 1; continue
            good = [r for r in rs if evidence_ok(r)]
            if not good: dropped[f"{name}: 원문 대조 실패"] += 1; continue
            name_, ended = clean(p["title"]); en, proc, notes = describe(p, re.sub(r"<[^>]+>", " ", p.get("body_html") or ""))
            if any(q["roaster"] == name and q["name"] == name_ for q in products): dropped["같은 이름 중복"] += 1; continue
            products.append(dict(id=f"{cc.lower()}-{len(products) + 1:03d}", roaster=name, roaster_ko=ko, country=cc, name=name_, ended=ended, name_ko=None, kind="블렌드" if re.search(r"(?i)blend|ブレンド", p["title"] + " " + (p.get("product_type") or "") + " " + " ".join(p.get("tags") or [])) else "싱글오리진", origin=ORIGINS.get(en), process=proc, notes=notes, url=f"https://{host}/products/{p['handle']}", checked="2026-12-23", channel="로스터 공식 사이트", recipes=good))
    extra, lost = world.load(more, (rec, esp, steps), text, evidence_ok); dropped.update(lost)
    (HERE / "overseas.json").write_text(json.dumps({"first": products, "more": extra, "dropped": dropped}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")


def main(*folders):
    if folders: overseas(*folders)
    saved = json.loads((HERE / "overseas.json").read_text(encoding="utf-8")); products, extra, dropped = saved["first"], saved["more"], saved["dropped"]
    korea = [k for f in ("korea_all.json", "korea_more.json") for k in json.loads((HERE / f).read_text(encoding="utf-8"))] + [k for f in ("unspecialty.json", "korea_new.json", "korea_recipes.json", "korea_chains.json") for k in json.loads((HERE / f).read_text(encoding="utf-8"))["new"]]; where = {u: k for k in korea for u in (k["url"], *k["also"])}; used = set()
    def add_korea(k):
        used.add((k["url"], k["name"])); products.append(dict({a: b for a, b in k.items() if a != "also"}, id=f"kr-{len(products) + 1:03d}", country="KR", notes=None, checked=k.get("checked", "2026-12-23"), recipes=[dict(r) for r in k["recipes"]]))
        products[-1]["_also"] = k["also"]
        if k["also"]: products[-1]["also"] = k["also"]   # 여러 곳에서 팔면 품절은 모두 보고 정한다
    for old in json.loads((HERE / "korea.json").read_text(encoding="utf-8")):   # 먼저 넣었던 20종은 번호를 지킨다
        add_korea(where[f"https://www.koke.kr/products/{old['koke']}"])
    # 나중에 모은 로스터는 뒤에 붙인다. 앞에 넣으면 이미 저장된 원두 번호가 바뀐다.
    for x in extra:
        en, rs, blend = x.pop("en"), x.pop("recipes"), x.pop("blend")
        products.append(dict(id=f"{x['country'].lower()}-{len(products) + 1:03d}", name_ko=None, kind="블렌드" if blend else "싱글오리진" if en else None, origin=ORIGIN_KO.get(en), notes=None, ended=False, checked="2026-12-23", channel="로스터 공식 사이트", **x, recipes=rs))
    for k in korea:
        if (k["url"], k["name"]) not in used: add_korea(k)
    # 국내 원두 번호는 이름으로 기억해 둔다. 다시 모아도 이미 저장된 원두의 번호가 바뀌지 않는다.
    f = HERE / "korea_ids.json"; ids = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}; last = max(int(x.split("-")[1]) for x in [*ids.values(), *(p["id"] for p in products if p["country"] != "KR")])
    for p in products:
        if p["country"] != "KR": continue
        k = f"{p['roaster_ko']}|{same(p['name_ko'])}"
        if k not in ids: last += 1; ids[k] = f"kr-{last:03d}"
        p["id"] = ids[k]
    f.write_text(json.dumps(ids, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    for p in products:
        if p["process"] == "무산소 발효": p["process"] = "무산소"
        if p["notes"]: p["notes"] = p["notes"].replace("\u00a0", " ")
        for r in p["recipes"]: spell(r)
    review_recipes(products)
    # 같은 로스터의 여러 원두에 똑같이 붙은 추출법은 '로스터 공통'으로 표시한다.
    key = lambda p, r: (p["roaster"], json.dumps({k: v for k, v in r.items() if not k.startswith("_")}, sort_keys=True))
    c = collections.Counter(key(p, r) for p in products for r in p["recipes"])
    for p in products:
        for r in p["recipes"]:
            r["_n"] = c[key(p, r)]
    for p in products:
        for r in p["recipes"]:
            n = r.pop("_n"); r["scope"] = r.get("_scope") or ("roaster" if n >= 3 or r.get("_common") else "bean"); r["shared_by"] = n
            r["mode"] = check(r)["mode"]   # 앱과 같은 검산 코드로 정한다
            ev = r["_ev"] if r.get("_own_ev") else p.get("raw") or r["_ev"]; r["evidence"] = re.sub(r"\s*⟨[^⟩]*⟩", "", ev)[:700 if r.get("conflict") or r["mode"] == "source" else 260] + (" / " + r["_more"] if r.get("_more") else "")
            for mark, host, label in (("[코케 홈카페", "koke.kr", "코케 홈카페(로스터 추천 레시피)"), ("[언스페셜티", "unspecialty.com", "언스페셜티(로스터 추출 가이드)")):   # 다른 곳에 실린 추출법은 그 글의 주소를 적는다
                at = next((u for u in p.get("_also", []) if host in u), None)
                if r["evidence"].startswith(mark) and host not in p["url"] and at and not r.get("source"): r["source"] = {"label": label, "url": at}
            for k in [k for k in r if k.startswith("_")]: del r[k]
    for p in products: p.pop("raw", None); p.pop("_also", None)
    out = HERE.parent / "data" / "catalog.json"
    names = dict(l.split("=", 1) for l in (HERE / "names_ko.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
    fresh = {x["url"] for x in extra}
    for p in products:
        p["name_ko"] = p["name_ko"] or names.get(p["name"])
        # 새로 모은 원두는 이름에 산지가 없는 것이 많아 한글 이름 앞에 산지를 붙인다(예: 봄베 → 에티오피아 봄베).
        if p["url"] in fresh and p["name_ko"] and p["origin"] and p["origin"] not in p["name_ko"] and "수마트라" not in p["name_ko"]: p["name_ko"] = f"{p['origin']} {p['name_ko']}"
    products = review(products)
    # 카페인을 뺀 원두는 원래 가공(워시드 등)과 '디카페인'을 함께 적는다.
    for p in products:
        if p["process"] and "디카페인" not in p["process"] and re.search(r"(?i)디카페인|디카프|decaf", f"{p['name_ko']} {p['name']}"): p["process"] += ", 디카페인"
    out.write_text(json.dumps(products, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return products, dropped


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    P, D = main(*map(Path, sys.argv[1:4]))
    R = [r for p in P for r in p["recipes"]]
    print(len(P), "원두", len(R), "추출법", collections.Counter(p["roaster"] for p in P))
    print(collections.Counter(r["mode"] for r in R), collections.Counter(r["scope"] for r in R), collections.Counter(p["country"] for p in P)); print(D)
