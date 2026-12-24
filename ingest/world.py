"""두 번째로 모은 로스터(유럽·인도·남아공)의 상품 페이지에서 공식 추출법 숫자를 뽑는다.

parse.py가 부른다. 페이지는 robots.txt와 agents.md를 확인하고 프로그램임을 밝힌 채 받은 것만 쓴다.
사이트마다 (이름, 한글 이름, 나라, 해석 함수)를 적고, 해석 함수는 원문에 있는 숫자만 돌려준다.
"""
import html, re


def n(s): return float(s.replace(",", "."))
def ms(s): m, x = s.split(":"); return int(m) * 60 + int(x)
def span(a, b=None): return [n(a), n(b or a)]
def secs(a, b=None): return [int(a), int(b or a)]
def mins(a, b=None): return [int(n(a) * 60), int(n(b or a) * 60)]


def clock(s):
    """'2:45', '4:00-4:30 min', '27 secs', '4 min', '3–4 min', '2 minutes 30 seconds'을 초 범위로 바꾼다."""
    m = re.search(r"(\d+:\d\d)(?:\s*[-–]\s*(\d+:\d\d))?", s)
    if m: return [ms(m[1]), ms(m[2] or m[1])]
    m = re.search(r"(\d+) ?min\w* (\d+) ?s", s)
    if m: return [int(m[1]) * 60 + int(m[2])] * 2
    m = re.search(r"(\d+(?:[.,]\d)?)(?:\s*[-–/]\s*(\d+(?:[.,]\d)?))? ?(min|s)", s)
    if not m: return None
    return mins(m[1], m[2]) if m[3] == "min" else secs(m[1], m[2])


def make(api):
    rec, esp, steps = api

    def backyard(t):
        m = re.search(r"Brühtemperatur: (\d+) ?°C\nDosis: ([\d,]+) g\nBrühzeit: (\d+)(?:\s*-\s*(\d+))? Sekunden\nGetränk: ([\d,]+) g", t)
        if m: return [esp(m[0], n(m[2]), span(m[5]), secs(m[3], m[4]), span(m[1]))]
        m = re.search(r"Brühtemperatur: (\d+) ?°C\nDosis: ([\d,]+) g\nBrühzeit: (\d+:\d\d) Minuten\nGetränk: (\d+) ml", t)
        return [rec("filter", "필터", m[0], dose_g=n(m[2]), water_g=n(m[4]), temp_c=span(m[1]), time_s=clock(m[3])) | {"note": "물의 양은 원문에 '음료(Getränk)'로 적혀 있다"}] if m else []

    def circle(t):
        i = t.find("Everything at a glance"); b = t[i:].split("THIS IS\n")[0].replace("1.", "1") if i >= 0 else ""
        tool = {"Filter Coffee Machine": "커피메이커", "French Press": "프렌치프레스", "Pour Over": "핸드드립", "Chemex": "케멕스", "AeroPress": "에어로프레스", "Aeropress": "에어로프레스"}; g = {"extra fine": "아주 곱게", "fine": "곱게", "fine - medium": "중간보다 곱게", "medium": "중간", "medium - coarse": "중간보다 굵게", "coarse": "굵게"}; out = []
        for m in re.finditer(r"([^\n]+)\nWeight\n(\d+) g\nGrind\n([^\n]+)\nWater\n(\d+) (?:g|ml)\nTemparature\n(\d+) °C\nDuration\n([^\n]+)", b):
            if m[1] == "Espresso Machine": out.append(esp(m[0], n(m[2]), span(m[4]), clock(m[6]), span(m[5])))
            elif m[1] in tool: out.append(rec("filter", tool[m[1]], m[0], dose_g=n(m[2]), water_g=n(m[4]), temp_c=span(m[5]), time_s=clock(m[6]), grind=g.get(m[3])))
        return out

    def puchero(t):
        m = re.search(r"\nReceta espresso\n\+\n([\d,.]+) ?g in – ([\d,.]+) ?g out – (\d+)″ – (\d+) ?ºC", t)
        if m: return [esp(m[0], n(m[1]), span(m[2]), secs(m[3]), span(m[4]))]
        m = re.search(r"\nReceta ([^\n]+)\n\+\nDosis: ([\d,.]+) ?g[^\n]*\n(?:[^\n]*\n)?Agua: (\d+) ?g (?:\(ratio[^)]*\) )?a (\d+) ?ºC[^\n]*\n(?:Ratio[^\n]*\n)?Vertidos\n(.*?)@(\d\d:\d\d) tiempo final", t, re.S)
        if not m: return []
        s = [(ms(a), n(g), "뜸 들이기" if k == 0 else "붓기") for k, (a, g) in enumerate(re.findall(r"@(\d\d:\d\d) hasta (\d+)", m[5]))]
        if not s or s[-1][1] != n(m[3]): return []
        return [rec("filter", m[1].strip(), m[0], dose_g=n(m[2]), water_g=n(m[3]), temp_c=span(m[4]), time_s=[ms(m[6])] * 2, steps=steps(s))]

    def gardelli(t):
        out = []
        m = re.search(r"V60 STYLE\nCoffee:\s*([\d.]+) ?g\nGrind:\s*([^\n]+)\nWater:\s*(\d+) ?g[^\n]*?at (\d+) ?(?:°C|Celsius)[^\n]*\n(?:Filter model:\s*[^\n]*\n)?Time:\s*(\d+:\d\d)", t)
        if m:
            k = re.search(r"Comandante (\d+) click", m[2]); out.append(rec("filter", "V60", m[0], dose_g=n(m[1]), water_g=n(m[3]), temp_c=span(m[4]), time_s=clock(m[5]), grind=f"중간, 코만단테 {k[1]}클릭" if k else None))
        m = re.search(r"For 2 servings[^\n]*\nGrind Dose: (\d+)/(\d+) grams\nBrew Time: (\d+)/(\d+) seconds\nBrew Weight: (\d+)/(\d+) grams \(for each cup\)\nWater Temperature: (\d+)/(\d+)", t)
        if m: out.append(rec("espresso", "에스프레소 머신", m[0], dose_g=n(m[2]), yield_g=[2 * n(m[5]), 2 * n(m[6])], time_s=secs(m[3], m[4]), temp_c=span(m[7], m[8]), _twice=True) | {"note": f"두 잔 기준. 잔마다 {m[5]}~{m[6]}g씩 받는다. 원두는 {m[1]}~{m[2]}g"})
        return out

    def quaffee(t):
        i = re.search(r"(?i)(?:our|starting) brews:?", t); b = t[i.end():i.end() + 330] if i else ""; out = []
        for m in re.finditer(r"(?i)\n(AeroPress|Plunger|Pour.?over ?/ ?filter)\n(\d+) ?g: ?(\d+) ?g(?: \(([^)]*)\))?", b):
            tool = {"a": "에어로프레스", "p": "프렌치프레스"}[m[1][0].lower()] if "over" not in m[1].lower() else "핸드드립"
            out.append(rec("filter", tool, m[0], dose_g=n(m[2]), water_g=n(m[3]), time_s=clock(m[4]) if m[4] and re.fullmatch(r"\d+ ?mins?", m[4]) else None))
        return out

    def dshot(t):
        m = re.search(r"Množství kávy: (\d+) g ?, teplota: (\d+) °C ?, množství vody: (\d+) g a délka extrakce: cca (\d+) min", t)
        if m: return [rec("filter", "필터", m[0], dose_g=n(m[1]), water_g=n(m[3]), temp_c=span(m[2]), time_s=mins(m[4]))]
        m = re.search(r"([\d,]+)(?:\s*[-–]\s*([\d,]+))? g ?, teplota: (\d+)(?:\s*[-–]\s*(\d+))? °C ?, (?:váha|hmotnost|množství) nápoje: ([\d,]+)(?:\s*[-–]\s*([\d,]+))? g ?,? ?a délka extrakce: (\d+)(?:\s*[-–]\s*(\d+))? (?:s|vteřin)", t)
        return [esp(m[0], n(m[1]), span(m[5], m[6]), secs(m[7], m[8]), span(m[3], m[4])) | ({"note": f"원두는 {m[1]}~{m[2]}g 범위"} if m[2] else {})] if m else []

    def nord(t):
        m = re.search(r"Káva (\d+) g\nVoda (\d+) ml\n(?:Poměr [^\n]+\n)?(?:Teplota (\d+) °C\n)?Čas ([^\n]+)", t)
        if not m: return []
        if n(m[2]) < 90: return [esp(m[0], n(m[1]), span(m[2]), clock(m[4]), span(m[3]) if m[3] else None)]
        return [rec("filter", "April 드리퍼" if "April brewer" in t else "필터", m[0], dose_g=n(m[1]), water_g=n(m[2]), temp_c=span(m[3]) if m[3] else None, time_s=clock(m[4]))]

    def candy(t):
        m = re.search(r"(?:recommended preparation|\nmethod)\n([^\n]+)\namount of (coffee|water)\n([\d,.]+) ?g\namount of (?:coffee|water)\n([\d,.]+) ?g\nwater temperature\n(\d+) ?°C\n(?:final time of brewing|total time)\n([^\n]+)", t)
        if not m: return []
        dose, water, k = n(m[3]), n(m[4]), {}
        if m[2] == "water":  # 원문에서 원두와 물의 이름표가 뒤바뀐 쪽. 본문의 '20 g of ground coffee'로 확인될 때만 쓴다
            if not re.search(rf"Add {m[3]} ?g of ground coffee", t): return []
            k = {"note": f"원문 표는 원두와 물의 이름표가 뒤바뀌어 있어 본문의 '원두 {m[3]}g'에 맞췄다"}
        if water < 90: return [esp(m[0], dose, span(m[4]), clock(m[6]), span(m[5])) | k]
        return [rec("filter", m[1].strip(), m[0], dose_g=dose, water_g=water, temp_c=span(m[5]), time_s=clock(m[6])) | k]

    def naivo(t):
        tool = {"V60 Pourover": "V60", "Aeropress": "에어로프레스", "French Press": "프렌치프레스", "Chemex": "케멕스", "Moka Pot": "모카포트", "South Indian Filter": "인도식 필터"}; out = []
        for m in re.finditer(r"\n(Espresso|V60 Pourover|Aeropress|French Press|Chemex|Moka Pot|South Indian Filter)\n([\d.]+) ?g\nCoffee Dose\n([\d.]+) ?(?:ML|ml|g|G)\nof (?:water|espresso)\n.{0,60}?Coffee to (?:water|espresso)\.\n(\d+)(?:-(\d+))? ?[°o]C\nTemperature\n([^\n]+)\nBrew time", t, re.S):
            c = clock(m[6])
            if m[1] == "Espresso": out.append(esp(m[0], n(m[2]), span(m[3]), c, span(m[4], m[5])))
            else: out.append(rec("filter", tool[m[1]], m[0], dose_g=n(m[2]), water_g=n(m[3]), temp_c=span(m[4], m[5]), time_s=c))
        return out

    def keen(t):
        out = []
        m = re.search(r"Pour-over recipe\n(?:Filter\n)?(\d+) ?g coffee\n(\d+) ?g water\n(\d+:\d\d) minu", t)
        if m: out.append(rec("filter", "핸드드립", m[0], dose_g=n(m[1]), water_g=n(m[2]), time_s=clock(m[3])))
        m = re.search(r"Espresso recipe\n(?:Espresso[^\n]*\n)?(\d+) ?g? coffee\n(\d+) ?g? out\n(\d+) sec", t)
        if m: out.append(esp(m[0], n(m[1]), span(m[2]), secs(m[3])))
        return out

    def lab(t):
        i = re.search(r"RECIPE FOR GOOD COFFEE\?|COFFEE RECIPE", t); b = t[i.start():].split("SIMILAR PRODUCTS")[0] if i else ""
        m = re.search(r"BREWING METHOD\n([^\n]+)\n(?:dose|doza)\n([\d,.]+) ?g\n(?:brewing )?time\n([^\n]+)\n(?:yield)\n(\d+)(?: ?g)?(?:\ntemperature(?: ?°C)?\n(\d+))?(?:°C)?(?:\n(?:grinding|grind size)\n([^\n]+))?", b, re.I)
        if m: method, dose, tm, y, temp, gr = m.groups()
        else:
            m = re.search(r"BREWING METHOD\n([^\n]+)\nDOSE\n([\d,.]+) ?g\nYIELD\n(\d+) ?g\nBREWING TIME\n([^\n]+)", b)
            if not m: return []
            method, dose, y, tm = m.groups(); temp = gr = None
        if "ESPRESSO" in method.upper(): return [esp(m[0], n(dose), span(y), clock(tm), span(temp) if temp else None)]
        s = [(ms(a), n(g), "뜸 들이기" if k == 0 else "붓기") for k, (a, g) in enumerate(re.findall(r"(\d:\d\d) – (\d+) ?g\b", b))]
        if len(s) == 1: s = [(0, s[0][1], "한 번에 모두 붓기")]
        if s and s[-1][1] != n(y): s = []
        g = {"medium": "중간", "coarse": "굵게", "fine": "곱게", "medium-coarse": "중간보다 굵게", "medium-fine": "중간보다 곱게"}.get((gr or "").strip().lower())
        return [rec("filter", {"CLEVER": "클레버", "ORIGAMI": "오리가미", "CHEMEX": "케멕스", "AEROPRESS": "에어로프레스"}.get(method.strip().upper(), method.strip()), b[m.start():] if s else m[0], dose_g=n(dose), water_g=n(y), temp_c=span(temp) if temp else None, time_s=clock(tm), grind=g, steps=steps(s))]

    def stow(t):
        i = t.find("Make coffee at home\n"); b = t[i + 20:].split("A story about coffee")[0] if i >= 0 else ""; tools = re.findall(r"([^\n]+)\n[−+]\n", b); out = []
        blocks = re.split(r"\n(?=Coffee: )", b)[1:]
        if len(blocks) != len(tools): blocks = blocks[:1]
        for tool, x in zip(tools, blocks):
            d = re.match(r"Coffee: ([\d.]+) g\n", x); w = re.search(r"Water: (\d+) (?:ml|g)", x); y = re.search(r"(?:Beverage weight \(yield\)|Yield): ([\d.]+) g", x); c = re.search(r"(?i)(?:extraction time|\ntime): ([^\n]+)", x); temp = re.search(r"(?:at|temperature:) ([\d.]+) ?°C", x); head = x[:260]
            if not d or not c: continue
            tm = clock(c[1])
            if tool == "Espresso" and y: out.append(esp(head, n(d[1]), span(y[1]), tm, span(temp[1]) if temp else None))
            elif tool in ("V60", "Chemex") and w: out.append(rec("filter", {"Chemex": "케멕스"}.get(tool, tool), head, dose_g=n(d[1]), water_g=n(w[1]), temp_c=span(temp[1]) if temp else None, time_s=tm))
        return out

    def stoll(t):
        out = []
        m = re.search(r"Espresso-Rezept\n1\n(\d+) g fein mahlen[^\n]*\n2\nMaschine auf (\d+) °C einstellen\.\n3\nRund (\d+) Sekunden beziehen\.\n4\n(\d+) g in der Tasse", t)
        if m: out.append(esp(m[0], n(m[1]), span(m[4]), secs(m[3]), span(m[2])))
        m = re.search(r"Filter-Rezept\n1\n(\d+) g mittelfein[^\n]*\n2\n(\d+) g Wasser mit (\d+) °C aufgiessen, (\d+) Sekunden quellen lassen\.\n3\nLangsam auf (\d+) g aufgiessen – bis (\d:\d\d) ?\.\n4\nNach (\d:\d\d)", t)
        if m: out.append(rec("filter", "핸드드립", m[0], dose_g=n(m[1]), water_g=n(m[5]), temp_c=span(m[3]), time_s=clock(m[7]), grind="중간보다 곱게", steps=steps([(0, n(m[2]), "뜸 들이기"), (int(m[4]), n(m[5]), f"{m[6]}까지 천천히 붓기")])))
        return out

    def henauer(t):
        out = []
        m = re.search(r"Mittelgrob gemahlener Kaffee: (\d+) ?g\nWasser: (\d+) ?ml\nTemperatur: (\d+) ?°C\n—\nErster Guss: Den Kaffee mit (\d+) ?ml Wasser (\d+) ?[Ss]ek\.? quellen lassen\nZweiter Guss: [^\n]*?bis (\d+) ?ml auffüllen\n—\nTotale Extraktionszeit: (\d+) ?min(?: (\d+) ?sek)?", t)
        if m: out.append(rec("filter", "핸드드립", m[0], dose_g=n(m[1]), water_g=n(m[2]), temp_c=span(m[3]), time_s=[int(m[7]) * 60 + int(m[8] or 0)] * 2, grind="중간보다 굵게", steps=steps([(0, n(m[4]), "뜸 들이기"), (int(m[5]), n(m[6]), "부드럽게 붓기")])))
        m = re.search(r"Fein gemahlener Kaffee: (\d+) ?g\nExtraktionsmenge für 2 Espress[io]s?: (\d+) ?g\n—\nExtraktionszeit: (\d+) ?[Ss]ek", t)
        if m: out.append(esp(m[0], n(m[1]), span(m[2]), secs(m[3])))
        return out

    def badger(t):
        m = re.search(r"(?i)Espresso recipe:?\nDose: ([\d.]+) ?g\nYield: ([\d.]+) ?g?\nTime: ~?(\d+)(?:\s*[-–]\s*(\d+))? sec", t)
        f = re.search(r"Use a ratio of (\d+)g coffee / (\d+)ml water", t)
        if f and not m: return [rec("filter", "필터", f[0], dose_g=n(f[1]), water_g=n(f[2]))]
        return [esp(m[0], n(m[1]), span(m[2]), secs(m[3], m[4]))] if m else []

    def curious(t):
        m = re.search(r"Recommended recipe for espresso:\nDose: ([\d.]+)(?:-([\d.]+))? grams\nYield: ([\d.]+)(?:-([\d.]+))? grams\nTime: (\d+)(?:-(\d+))? seconds", t)
        return [esp(m[0], n(m[1]), span(m[3], m[4]), secs(m[5], m[6])) | ({"note": f"원두는 {m[1]}~{m[2]}g 범위"} if m[2] else {})] if m else []

    def slovak(t):
        out = []; i = t.find("\nRecepty\n"); b = t[i:i + 4200] if i >= 0 else ""
        for m in re.finditer(r"(\d+) g kávy na (\d+) ?ml vody[^\n]*\n(\d+) klikov[^\n]*\n(\d+) stupňov voda\nextrakcia (?:do )?([^\n]+)\n((?:- [^\n]+\n)+)", b):
            head = re.findall(r"\n(v60|aeropress)(?=\n)", b[:m.start()]); s = []
            for k, l in enumerate(x for x in m[6].splitlines() if "nálev" in x):
                w = re.search(r"dokopy tam je (\d+) ?g", l) or re.search(r"(\d+) ?g vody", l); c = re.search(r"pri (?:(\d+) min\w*\.? ?)?(?:(\d+) sek)?", l) if k else None
                s.append((int(c[1] or 0) * 60 + int(c[2] or 0) if c else 0, n(w[1]), "뜸 들이기" if k == 0 else "붓고 섞기" if "premiešam" in l else "붓기"))
            if not head or not s or s[-1][1] != n(m[2]): continue
            r = rec("filter", {"v60": "V60", "aeropress": "에어로프레스"}[head[-1]], m[0], dose_g=n(m[1]), water_g=n(m[2]), temp_c=span(m[4]), time_s=clock(m[5]), grind=f"코만단테 {m[3]}클릭", steps=steps(s))
            if head[-1] == "aeropress": r["note"] = "에어로프레스를 드리퍼처럼 쓰는 방식. 2분에 필터 뚜껑을 끼우고 내린다"
            if not any(o["tool"] == r["tool"] for o in out): out.append(r)
        return out

    def terres(t):
        m = re.search(r"(\d+) ?g ?- ?(\d+) ?ml ?/(?: ?(\d+) clics Comandante ?/)? ?water (\d+)°[^\n]*?3 steps \((\d:\d\d) (\d+)g, (\d:\d\d) (\d+)g, (\d:\d\d) (\d+)g\) End of extraction (\d+(?::\d\d)?) ?min", t)
        if m: return [rec("filter", "바닥이 평평한 드리퍼", m[0], dose_g=n(m[1]), water_g=n(m[2]), temp_c=span(m[4]), time_s=clock(m[11] + " min"), grind=f"코만단테 {m[3]}클릭" if m[3] else None, steps=steps([(ms(m[5]), n(m[6]), "뜸 들이기"), (ms(m[7]), n(m[8]), "붓기"), (ms(m[9]), n(m[10]), "붓기")]))]
        m = re.search(r"(\d+) ?g ?- ?(\d+) ?ml ?/ ?water (\d+)°[^\n]*?Pour (\d+)g of water with the Switch in the closed position at (\d:\d\d) open the Switch and pour in up to (\d+)g Allow to drip then at (\d:\d\d) pour in up to (\d+)g Extraction complete at (\d:\d\d)", t)
        return [rec("filter", "하리오 스위치", m[0], dose_g=n(m[1]), water_g=n(m[2]), temp_c=span(m[3]), time_s=clock(m[9]), steps=steps([(0, n(m[4]), "스위치를 닫고 붓기"), (ms(m[5]), n(m[6]), "스위치를 열고 붓기"), (ms(m[7]), n(m[8]), "붓기")]))] if m else []

    return {
        "www.backyard-coffee.com": ("Backyard Coffee", "백야드 커피", "DE", backyard), "www.coffeecircle.com": ("Coffee Circle", "커피 서클", "DE", circle),
        "gardellicoffee.com": ("Gardelli Specialty Coffees", "가르델리 커피", "IT", gardelli), "keencoffee.com": ("Keen Coffee", "킨 커피", "NL", keen),
        "coffeelab.pl": ("Coffeelab", "커피랩 폴란드", "PL", lab), "www.doubleshot.cz": ("Doubleshot", "더블샷", "CZ", dshot), "www.nordbeans.cz": ("Nordbeans", "노드빈스", "CZ", nord),
        "www.candycane.coffee": ("Candycane Coffee", "캔디케인 커피", "CZ", candy), "stow.si": ("Stow Specialty Coffee", "스토우 커피", "SI", stow),
        "stoll-kaffee.ch": ("Stoll Kaffee", "슈톨 카페", "CH", stoll), "henauer-kaffee.ch": ("Henauer Kaffee", "헤나우어 카페", "CH", henauer),
        "badgeranddodo.ie": ("Badger & Dodo", "배저 앤 도도", "IE", badger), "naivo.in": ("Naivo Coffee", "나이보 커피", "IN", naivo),
        "curiouslifecoffee.com": ("Curious Life Coffee", "큐리어스 라이프 커피", "IN", curious), "quaffee.co.za": ("Quaffee", "쿼피", "ZA", quaffee),
        "www.coffeein.sk": ("Coffeein", "커피인", "SK", slovak), "www.terresdecafe.com": ("Terres de Café", "테르 드 카페", "FR", terres),
        "somospuchero.com": ("Puchero", "푸체로", "ES", puchero)}


# 나라 이름의 여러 언어 표기 → 카탈로그의 영어 이름
ORIGIN = {"Ethiopia": r"[ÄA]e?thiopi|Ethiopi|Etiopi|Etióp|Etiopí", "Kenya": r"Ken[yi]a|Keňa|\bKena\b|Kenij", "Rwanda": r"R[wu]anda", "Burundi": r"Burundi", "Colombia": r"[CK]olumbi|Colombia|Kolombi", "Costa Rica": r"Costa[ -]Rica|Kostari[ck]", "Guatemala": r"G[uv]atemal", "Honduras": r"Hondura", "El Salvador": r"Salvador|Salwador", "Nicaragua": r"Ni[ck]aragu", "Panama": r"Panam", "Brazil": r"Bra[zs][iy]l|Brazíl", "Peru": r"Per[uú]\b|Peruvian", "Bolivia": r"Bol[ií]vi", "Mexico": r"M[eé][xj]i[ck]o", "Indonesia": r"Indon[eé]s|Sumatra", "India": r"\bIndi[ae]n?\b", "Vietnam": r"Vi?etnam", "Uganda": r"Uganda", "Tanzania": r"Tan[zs]ani", "Yemen": r"Yemen|Jemen", "Ecuador": r"E[ck][uv]ador", "Thailand": r"Thai", "Myanmar": r"Myanmar", "Timor-Leste": r"Timor", "Cameroon": r"Kamerun|Cameroon", "China": r"\bChina\b|Yunnan"}
PROCESS = [("무산소 발효", r"ana[eé]r[oó]b"), ("카보닉 매서레이션", r"carbonic"), ("허니", r"\bhoney\b|\bmiel\b"), ("내추럴", r"\bnatural|naturál|naturalne|\btrocken"), ("세미 워시드", r"semi-?washed"), ("워시드", r"\bwashed\b|\blavado\b|gewaschen|promyt|umyt|praná|\bmyta\b|oprana"), ("디카페인", r"\bdecaf|descafein|entkoffein|bezkofein")]
DROP = r"(?i)^green (?!apple)|\bset\b|sampler|taster|bundle|\bpack\b|probier|abo\b|capsul|kapsel|instant|\btea\b|\btee\b|gift|training|course|drip bag|brew bag|cascara|coffees for|for the french|selection box|decaffeinator"
STOLL = r"/produkt/(brazil|bras|classic-(?:hausm|milano|roma|napoli)|napoli|roma|milano|decaff|ethiopia|honduras|kenya|mexico|nicaragua|peru|colombia|guatemala|rwanda|burundi|costa|el-salvador|india|panama|uganda)"


def title(raw):
    un = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
    a = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S); o = re.search(r'og:title"[^>]*content="([^"]*)', raw) or re.search(r'content="([^"]*)"[^>]*og:title', raw)
    return un(a[1]) if a else "", un(o[1]) if o else ""


def tidy(host, h1, og):
    s = og if host in ("naivo.in", "henauer-kaffee.ch") or not h1 else h1
    s = re.sub(r"\s*[-–|]\s*(Naivo Coffee Company|COFFEELAB|doubleshot|STOW|Puchero|Quaffee).*$", "", s)
    if host == "www.backyard-coffee.com": s = re.sub(r",? \d+g$", "", s.split(" | ")[0])
    if host == "www.doubleshot.cz": s = re.sub(r"^(Farm|Fun|Start) • ", "", s)
    if host == "www.coffeein.sk": s = re.sub(r"(?i)\s*[-–]?\s*(\(?\d+ g,.*$|svetl[éáe] pražen\S*.*$)", "", s).strip(" -–(")
    if host == "quaffee.co.za": s = re.sub(r"(?i)\s*(green )?coffee( beans)?\b|\s*[–-]?\s*roasted (at|in|by) .*$|\s*[–-]\s*(VY|BV|CT)\b.*$", "", s)
    if host == "curiouslifecoffee.com": s = re.sub(r"\s*[–-] \d+ grams", "", s)
    return re.sub(r"\s+", " ", s).strip(" -–")


def about(h1, name, og, url, t, cc):
    """산지와 가공법을 상품 이름 → 주소 → 이름표가 붙은 항목 순서로 찾는다. 하나로 정해지지 않으면 비운다."""
    slug = url.split("//")[1].split("/", 1)[1].replace("-", " "); z = [h1 or name, slug] + ([og] if og.startswith(name) else [])
    def one(s): f = [k for k, r in ORIGIN.items() if re.search(r, s, re.I)]; return f
    en = None
    for s in z:
        f = one(s)
        if f: en = f[0] if len(f) == 1 else None; break
    else:
        m = re.search(r"(?i)\n(?:origin|country|land|herkunft|anbauland|origen|pa[ií]s|p[ůo]vod|země|kraj|krajina|država|izvor|region)\s*:?\s*\n?\s*([^\n]{3,60})", t); f = one(m[1]) if m else []; en = f[0] if len(f) == 1 else None
        if not en and cc == "IN": en = "India" if re.search(r"(?i)chikmagalur|coorg|karnataka|tamil nadu|kerala|araku|yercaud|sakleshpur|mudigere|bilgiri", t[:9000]) else None
    code = re.search(r"\((FW|SW|PN|W|N|H)\)", name) if cc == "ZA" else None
    if code: return en, {"FW": "워시드", "W": "워시드", "SW": "세미 워시드", "PN": "펄프드 내추럴", "N": "내추럴", "H": "허니"}[code[1]]
    pr = next((k for s in z for k, r in PROCESS if re.search(r, s, re.I)), None)
    if not pr:
        m = re.search(r"(?i)\n(?:process(?:ing)?(?: method)?|proceso|proces|aufbereitung(?:sart)?|verarbeitung|zpracování|spôsob spracovania|spracovanie|obróbka|predelava|treatment|postharvest)\s*:?\s*\n?\s*([^\n]{3,60})", t); f = [k for k, r in PROCESS if m and re.search(r, m[1], re.I)]
        pr = None if {"내추럴", "워시드"} <= set(f) or not f else f[0]
    return en, pr


def load(folder, api, text, ok):
    """받아 둔 페이지를 모두 읽어 카탈로그 항목(추출법 포함)을 만든다."""
    out, drop = [], {}
    for host, (name, ko, cc, f) in make(api).items():
        for p in sorted((folder / host).glob("*.html")):
            raw = p.read_text(encoding="utf-8", errors="ignore"); url = re.match(r"<!--(.*?)-->", raw)[1]; t = text(p); rs = f(t)
            if not rs: continue
            h1, og = title(raw); nm = tidy(host, h1, og)
            if not nm or re.search(DROP, nm + " " + og) or (host == "stoll-kaffee.ch" and not re.search(STOLL, url)): drop["원두가 아님"] = drop.get("원두가 아님", 0) + 1; continue
            good = [r for r in rs if ok(r)]
            if len(good) < len(rs): drop[f"{name}: 원문 대조 실패"] = drop.get(f"{name}: 원문 대조 실패", 0) + len(rs) - len(good)
            if not good or any(q["roaster"] == name and q["name"].lower() == nm.lower() for q in out): drop["같은 이름 중복"] = drop.get("같은 이름 중복", 0) + 1; continue
            en, pr = about(h1, nm, og, url, t, cc)
            out.append(dict(roaster=name, roaster_ko=ko, country=cc, name=nm, en=en, process=pr, blend=bool(re.search(r"(?i)blend|zmes|směs|mischung|mezcla", nm + " " + og)), url=url.split("?")[0], recipes=good))
    return out, drop
