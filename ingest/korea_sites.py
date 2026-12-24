"""국내 로스터 자사몰의 추출법. 상품 페이지에 글자로 적힌 것과, 상세 이미지에 그림으로 넣은 것을 읽는다.
그림은 OCR로 찾아 숫자를 옮긴 뒤 원본 그림을 눈으로 대조한 표(korea_images.json)만 쓴다."""
import html, json, re
from pathlib import Path
from korea import B, P, V, F, ICE_NOTE, evidence_ok, secs
HERE = Path(__file__).parent

ROASTERS = {  # 주소: (한글 이름, 영문 이름)
 "coffeenaproasters.com": ("커피냅 로스터스", "Coffee Nap Roasters"), "lussolab.co.kr": ("커피루소", "Caffe Lusso"), "manufactcoffee.com": ("매뉴팩트커피", "Manufact Coffee"), "namusairo.com": ("나무사이로", "Namusairo"), "sowncoffee.com": ("소운", "SOWN"), "hankookcoffee.co.kr": ("한국커피", "Hankook Coffee"),
 "beanbrothers.co.kr": ("빈브라더스", "Bean Brothers"), "coffeecg.com": ("커피창고", "Coffee Changgo"), "elcafe.co.kr": ("엘카페 커피로스터스", "El Cafe Coffee Roasters"), "1kgcoffee.co.kr": ("1kg커피", "1kg Coffee"), "caffemuseo.co.kr": ("카페뮤제오", "Caffe Museo"), "coffeelibre.kr": ("커피리브레", "Coffee Libre"), "coffeemontage.com": ("커피몽타주", "Coffee Montage"),
 "birosocoffee.com": ("비로소커피", "Biroso Coffee"), "deepbluelakecoffee.com": ("딥블루레이크", "Deep Blue Lake"), "waveoncoffee.com": ("웨이브온 커피", "Waveon Coffee"), "bonanzacoffee.kr": ("보난자커피", "Bonanza Coffee"), "milestonecoffee.kr": ("마일스톤 커피", "Milestone Coffee"), "werk.co.kr": ("베르크 로스터스", "Werk Roasters"),
 "mcnulty.co.kr": ("맥널티커피", "McNulty Coffee"), "fritz.co.kr": ("프릳츠", "Fritz Coffee Company"), "terarosa.com": ("테라로사", "Terarosa"), "coffee.pebblecompany.com": ("듁스커피", "Dukes Coffee Roasters"), "bunkercompany.co.kr": ("벙커컴퍼니", "Bunker Company"),
 "momos.co.kr": ("모모스커피", "Momos Coffee"), "leesarcoffee.com": ("리사르커피", "Leesar Coffee"),
 "centercoffee.co.kr": ("센터커피", "Center Coffee"), "www.beanproject.co.kr": ("빈프로젝트", "Bean Project"), "feltcoffee.com": ("펠트", "Felt Coffee"), "www.hautecoffee.co.kr": ("하우트 커피컴퍼니", "Haute Coffee Company"), "www.underpressure.co.kr": ("언더프레셔", "Under Pressure"), "www.bncr.co.kr": ("보사노바 커피로스터스", "Bossanova Coffee Roasters"), "www.youngndaughters.com": ("영앤도터스", "Young & Daughters"), "decacoffeelab.com": ("디카커피랩", "Deca Coffee Lab"),
 "ikovoxcoffee.com": ("이코복스커피", "Ikovox Coffee"), "nosmokewithoutfire.maryjanefactory.com": ("노스모크위드아웃파이어", "No Smoke Without Fire"), "lowkeycoffee.com": ("로우키", "Lowkey Coffee"), "www.chatchatcof.com": ("챁챁커피", "Chat Chat Coffee"),
}
esp = lambda d, y, t=None, c=None, **k: dict(method="espresso", tool="에스프레소 머신", dose_g=d, water_g=None, yield_g=y, temp_c=c, time_s=t, grind=None, ratio=None, steps=[], **k)
sec = lambda s: secs(s if re.search("분|초|:", s) else s + "초")
rng = lambda a, b=None: [float(a), float(b or a)]


def nap(t):
    out = []
    for kind, b in re.findall(r"(?s)Filter ?(HOT|ICE)?\.?\s*\n(.*?Finish brew[^\n]+)", t):
        m = re.search(r"Ratio : (\d+)g / (\d+)g\s*Water Temp : (\d+) ~ (\d+)", b); s = [(int(a) * 60 + int(c), int(g)) for a, c, g in re.findall(r"(\d\d):(\d\d)~[^（(]*[（(]Total: (\d+)g", b)]; f = re.search(r"Approx (\d\d):(\d\d)", b)
        if not (m and s and f): continue
        iced = kind == "ICE"; ice = re.search(r"Ice cubes : (\d+)g", b); end = int(f[1]) * 60 + int(f[2])
        r = F(V + (" (아이스)" if iced else ""), int(m[1]), int(m[2]), rng(m[3], m[4]), [end, end], [(a, g, B if k == 0 else P) for k, (a, g) in enumerate(s)])
        r["grind"] = "중간보다 곱게" if "Medium fine" in b else "굵게" if "Coarse" in b else None
        if iced: r["note"] = f"서버에 얼음 {ice[1]}g을 담아 놓고 추출한다" if ice else ICE_NOTE
        out.append((r, b))
    m = re.search(r"(?s)ESPREESSO\.\s*\n(Dose : ([\d.]+)g - ([\d.]+)\s*Beverage : ([\d.]+)g - ([\d.]+)g\s*Water Temp : (\d+) ~ (\d+).*?Approx (\d+) to (\d+) seconds)", t)
    if m: out.append((esp(float(m[2]), rng(m[4], m[5]), [int(m[8]), int(m[9])], rng(m[6], m[7]), note=f"원두는 {m[2]}~{m[3]}g 범위") | (dict(grind="아주 곱게") if "Very Fine" in m[1] else {}), m[1]))
    return out

def lusso(t):
    m = re.search(r"Espresso Guide \(2샷 기준\)\s*원두량\s*(\d+)g\s*/?\s*\(±(\d+)\)\s*추출 시간\s*(\d+)s\s*\(±(\d+)\)\s*추출량\s*(\d+)g\s*\(±(\d+)\)", t); out = []
    if m: d, x, s, y, g, z = map(int, m.groups()); out.append((esp(d, [g - z, g + z], [s - y, s + y], note=f"원두는 {d}g에서 ±{x}g까지"), re.sub(r"\s*\n\s*(?=\(±)", " ", m[0])))
    m = re.search(r"How to Brew(.*?)추출\s?기구\s*([^\n]+)\s*원두\s*(\d+)g\s*추출\s?시간\s*(\d+분 \d+초)\s*(총 물 투입량|총 추출량|추출량)\s*(\d+)g", t, re.S)
    if m:
        water = "물" in m[5] or re.search(r"1:1[4-9]", m[1])
        r = F({"Hario V60": V, "Kalita Wave 185": "칼리타 웨이브 185"}.get(m[2].strip(), m[2].strip()), int(m[3]), int(m[6]) if water else None, None, sec(m[4]), [])
        if not water: r["note"] = f"추출량 {m[6]}g"
        out.append((r, m[0]))
    return out

def manufact(t):
    m = re.search(r"추출도구 : 하리오 V60.*?물온도 : (\d+)~(\d+)도.*?도징양 : (\d+)g \(아이스 (\d+)g\).*?추출 시간 : (2분 30초) 이내.*?추출량 : (\d+)g.*?물을 (\d+)ml 부어주고.*?30초 간격으로 나눠 총 (\d+)ml의 물", t, re.S)
    if not m:
        m = re.search(r"EK43 기준 9 포인트.*?물온도 : (\d+)도.*?도징양 : (\d+)g \(아이스 (\d+)g\).*?추출 시간 : (2분 30초) 이내.*?물을 (\d+)ml 부어주고.*?30초 간격으로 나눠 총 (\d+)ml의 물", t, re.S)
        return [(F(D_, int(m[2]), int(m[6]), rng(m[1]), sec(m[4]), []) | dict(grind="EK43 9", note=f"물 {m[5]}ml로 뜸을 들이고 30초 간격으로 나눠 붓는다. 아이스는 원두 {m[3]}g"), m[0])] if m else []
    return [(F(V, int(m[3]), int(m[8]), rng(m[1], m[2]), sec(m[5]), []) | dict(grind="EK43 10~10.5", note=f"물 {m[7]}ml로 뜸을 들이고 30초 간격으로 나눠 붓는다. 아이스는 원두 {m[4]}g"), m[0])]

def namu(t):
    m = re.search(r"BREWING Hario V60.*?간격을 줄이면", t, re.S)
    if not m or "온수 320g" not in m[0] or "140-130g" not in m[0] or "50-50-50g" not in m[0]: return []
    n = "온도는 라이트 94℃, 미디엄 92℃, 다크 90℃"; g = dict(grind="950μm 안팎(±50), EK43 10~13, 코만단테 C40 21~27클릭") if "950㎛" in m[0] and "21 ~ 27clicks" in m[0] else {}
    e = re.search(r"ESPRESSO\s*원두량\s*다크\s*20g\s*미디엄~웰던\s*21g\s*추출시간\s*24”~ 32” 내외\s*추출온도\s*90 ~ 95℃.*?추출량\s*40g 내외", t, re.S)
    return ([(esp(20, [40, 40], [24, 32], [90, 95], note="원두는 다크 20g, 미디엄~웰던 21g. " + n), e[0])] if e else []) + [(F(V, 20, 320, [88, 96], [140, 140], [(0, 50, B), (30, 190, P), (70, 320, P)], True, note=n, style="향미·클린컵 중심", **g), m[0]), (F(V, 20, 320, [88, 96], [170, 170], [(0, 50, B), (30, 150, P), (60, 240, P), (90, 320, P)], True, note=n, style="단맛·바디감 중심", **g), m[0]),
            (F(V + " (아이스)", 21, 210, [88, 96], [130, 130], [(0, 60, B), (30, 110, P), (60, 160, P), (90, 210, P)], True, note="서버에 얼음을 충분히 채우고 추출한다", **g), m[0])]

def sown(t):
    out = []; i = t.find("FILTER BREW GUIDE"); f = t[i:i + 2600].split("배송안내")[0] if i >= 0 else ""; h, _, ic = re.split(r"\n(ICED?)\n", f, maxsplit=1) if re.search(r"\nICED?\n", f) else (f, "", ""); ic = ic.split("ESPRESSO BREW")[0]
    if "총 232g" in h: out.append((F(D_, 14, 232, [95, 95], None, [(0, 50, B), (None, 100, "물이 다 빠지면 붓기"), (None, 170, "물이 다 빠지면 붓기"), (None, 232, "물이 다 빠지면 붓기")], note="약간 가늘게 분쇄한다"), h))
    if "총 158g" in ic: out.append((F(D_ + " (아이스)", 14, 158, [96, 96], [150, 190], [(0, 40, B), (None, 75, "물이 다 빠지면 붓기"), (None, 120, "물이 다 빠지면 붓기"), (None, 158, "물이 다 빠지면 붓기")], note="서버에 얼음 74g을 담아 놓고 추출한다"), ic))
    for b, iced in ((h, 0), (ic, 1)):
        m = re.search(r"(\d+)g의 커피를 약간 가는.*?(\d+)g의 물을 부어.*?40초가 되면 (\d+)g이 될 때까지", b, re.S)
        if m: out.append((F(D_ + (" (아이스)" if iced else ""), int(m[1]), int(m[3]), None, None if iced else [150, 150], [(0, int(m[2]), B), (40, int(m[3]), P)], note="서버에 얼음 45g을 담아 놓고 추출한다" if iced else "약간 가늘게 분쇄한다"), b))
    m = re.search(r"에스프레소\s*\n\s*커피양 : (\d+)g[^\n]*\n추출양 : (\d+)g\s*\n추출시간 : (\d+)초", t)
    if m: out.append((esp(int(m[1]), rng(m[2]), [int(m[3])] * 2, note="18g VST 바스켓 기준"), m[0]))
    return out
D_ = "드리퍼"

def hankook(t):
    m = re.search(r"에스프레소\s*물\s*(\d+)℃\s*원두\s*(\d+)g\s*추출 시간\s*(\d+)\s*~\s*(\d+)\s*초\s*추출량\s*(\d+)\s*~\s*(\d+)\s*g", t)
    return [(esp(int(m[2]), rng(m[5], m[6]), [int(m[3]), int(m[4])], rng(m[1])), m[0])] if m else []

def bb(t):
    out = []
    for tool, d, c, w in re.findall(r"사용 기구 : (하리오 V60|클레버)\s*\n?-? ?원두 (\d+)g\(굵은소금\)\s*/?\s*물 (\d+)℃ (\d+)g", t): out.append((F(tool, int(d), int(w), rng(c), None, []) | dict(grind="굵은소금 굵기"), f"{tool} / 원두 {d}g(굵은소금) / 물 {c}℃ {w}g"))
    m = re.search(r"도징량 (\d+)g\s*/?\s*추출시간 (\d+)~(\d+)초\s*/?\s*추출량\s?(\d+)g", t)
    if m: out.append((esp(int(m[1]), rng(m[4]), [int(m[2]), int(m[3])]), m[0]))
    return out

def bb_linked(raw, title, guide):
    """빈브라더스는 상품 페이지에서 '브루잉 레시피'·'에스프레소 레시피' 페이지로 연결한다. 에스프레소는 원두마다 값이 다르다."""
    out = []
    if "1000000543" in raw:
        g = guide[543]; h = g[g.find("원두 20g : 93℃ 물 320g"):][:180]; c = g[g.find("원두 20g : 93℃ 물 200g"):][:220]
        out += [(F(V, 20, 320, [93, 93], None, [(0, 60, B), (30, 200, P), (None, 320, "물이 다 떨어지면 마지막 붓기")], True), h), (F(V + " (아이스)", 20, 200, [93, 93], None, [(0, 60, B), (30, 140, P), (None, 200, "물이 다 떨어지면 마지막 붓기")], True, note="서버에 얼음 50~60g을 넣고 추출한다. 분쇄는 HOT보다 더 가늘게"), c)]
    if "1000000542" in raw:
        g = guide[542].split("(54mm 바스켓)")[0]; key = "디카페인 (다크" if "디카페인" in title and "다크" in title else "디카페인 (미디엄" if "디카페인" in title else title.split()[0] if title else "?"
        m = re.search(rf"☕ {re.escape(key)}[^\n]*\n원두량 ([\d.]+)(?:~([\d.]+))?g → 에스프레소 (\d+)(?:~(\d+))?g \(추출시간 (\d+)~(\d+)초\)", g)
        if m: out.append((esp(float(m[1]), rng(m[3], m[4]), [int(m[5]), int(m[6])], note="58mm 바스켓 기준" + (f", 원두는 {m[1]}~{m[2]}g 범위" if m[2] else "")), m[0]))
    return out

def cg(t):
    out = []; i = max(t.find("COFFEE RECIPE"), t.find("BASIC RECIPE")); b = t[i:i + 1100] if i >= 0 else ""
    m = re.search(r"원두 양 : (\d+)g\s*추출 양 : (\d+)g\s*추출 비율 : 1 : 2 비율\s*추출 온도 : (\d+)도 ~ (\d+)도\s*추출 시간 : (\d+)초 ± (\d+)초", b)
    if m: s, x = int(m[5]), int(m[6]); out.append((esp(int(m[1]), rng(m[2]), [s - x, s + x], rng(m[3], m[4])), m[0]))
    for k in ("HOT", "ICE"):
        m = re.search(rf"\n{k}\s*\n?\s*원두 양 : (\d+)g\s*추출 온도 : (\d+)도 ~ (\d+)도\s*뜸 물 양 : (\d+)g \(30초\)\s*1차 물 양 : (\d+)g\(ml\)\s*2차 물 양 : (\d+)g\(ml\)\s*추출 비율 : 1 : (\d+) 비율\s*추출 시간 : (\d)분 ~ (\d)분 30초", b)
        if m:
            d, lo, hi, a, g1, g2, _, m1, m2 = map(int, m.groups()); s = [(0, a, B), (30, a + g1, P), (None, a + g1 + g2, P)]
            out.append((F(V + (" (아이스)" if k == "ICE" else ""), d, s[-1][1], [lo, hi], [m1 * 60, m2 * 60 + 30], s, True, **(dict(note="서버에 얼음을 조금 넣고 추출한다") if k == "ICE" else {})), m[0]))
    m = re.search(r"에스프레소 \(반자동 머신\)\s*원두 : (\d+)g\s*추출량 : (\d+)g\s*추출 시간 : (\d+)초±(\d+)초", t)
    if m: s, x = int(m[3]), int(m[4]); out.append((esp(int(m[1]), rng(m[2]), [s - x, s + x]), m[0]))
    return out

def elcafe(t):
    m = re.search(r"물온도 (\d+)~(\d+)도\s*커피량\([^)]*\) ([\d.]+)~([\d.]+)g\s*추출시간 (\d+)~(\d+)sec\s*추출량 (\d+)~(\d+)g", t)
    return [(esp(float(m[3]), rng(m[7], m[8]), [int(m[5]), int(m[6])], rng(m[1], m[2]), note=f"원두는 {m[3]}~{m[4]}g 범위"), m[0])] if m else []

def leesar(t):
    m = re.search(r"에스프레소로 드실 경우 한잔당 6~10g 을 사용하여 15~20g 의 커피가 30~40초", t); n = re.search(r"푸어오버 방법으로 드실 경우 끓인 물을 사용[^\n]*한잔에 원두 10g, 뜨거운물 150~200g", t); out = []
    if m: out.append((esp(6, [15, 20], [30, 40], note="한 잔 기준, 원두는 6~10g 범위"), m[0]))
    if n: out.append((F(D_, 10, 200, None, None, [], note="한 잔 기준, 끓인 물 150~200g 범위"), n[0]))
    return out

K_ = "칼리타"; MORE = "취향에 따라 물을 더한다"
MUSEO = [  # 카페뮤제오는 원두마다 문장으로 적는다. (원문 구절들, 근거로 쓸 부분의 시작과 끝, 추출법)
 (["분쇄된 원두 16~18g을 사용, 28~30초 동안 약 40g"], "에스프레소용으로", "샷만 넣어도", esp(16, [40, 40], [28, 30], note="2샷 기준, 원두는 16~18g 범위. 아메리카노는 뜨거운 물 230ml에 1샷을 넣는다")),
 (["60g(~0:30) → 140g(~1:15) → 80g(~1:50) → 90g(~2:20)"], "핸드드립: 물 온도 88도", "가수", F("드리퍼", 20, None, [88, 88], [140, 140], [(0, 60, B), (30, 200, P), (75, 280, P), (110, 370, P)], True, grind="720㎛", note=MORE, conflict="비율은 1:14(원두 20g에 물 280g)라고 적혀 있는데, 나눠 붓는 양을 모두 더하면 370g입니다.")),
 (["40g로 블루밍 → 260g까지 4회, 2분 40초 내"], "킨토", "2분 40초 내", F("킨토 드리퍼", 20, 260, [92, 92], [160, 160], [], grind="가늘게", note="물 40g으로 뜸을 들이고 260g까지 4회에 나눠 붓는다")),
 (["30g로 30초 블루밍 → 50g씩 3회"], "하리오\n", "가수", F(V, 12, None, [92, 92], None, [(0, 30, B), (30, 80, P), (None, 130, P), (None, 180, P)], True, note=MORE)),
 (["40g로 블루밍 → 240g까지 3회(1:16)"], "오리가미\n", "(1:16)", F("오리가미", 20, 240, [93, 93], None, [], note="물 40g으로 뜸을 들이고 240g까지 3회에 나눠 붓는다", conflict="비율은 1:16이라고 적혀 있는데, 원두 20g에 물 240g이면 1:12입니다.")),
 (["물 40g으로 40초 블루밍 후 4~5회", "320g 추출"], "칼리타 웨이브 —", "320g 추출", F("칼리타 웨이브", 16, 320, [95, 95], None, [], note="물 40g으로 40초 뜸을 들이고 4~5회 나눠 붓는다")),
 (["물 50g으로 30초 블루밍 후 100g·100g·50g"], "프렌치프레스 —", "1:15로 마무리", F("프렌치프레스", 20, None, [94, 94], None, [(0, 50, B), (30, 150, P), (None, 250, P), (None, 300, P)], True)),
 (["원두 17g으로 25~30초간 34g"], "에스프레소 :", "추출합니다", esp(17, [34, 34], [25, 30])),
 (["93℃ 물 30g, 100/100/50으로"], "Kalita:", "가수", F(K_, 20, None, [93, 93], None, [(0, 30, B), (None, 130, P), (None, 230, P), (None, 280, P)], True, note=MORE)),
 (["물 30g으로 30초 블루밍 후 50g·70g·50g"], "칼리타:", "가수", F(K_, 20, None, None, None, [(0, 30, B), (30, 80, P), (None, 150, P), (None, 200, P)], True, note=MORE)),
 (["물 40g으로 블루밍 후 50/60/50g"], "칼리타:", "가수", F(K_, 20, None, [94, 94], None, [(0, 40, B), (None, 90, P), (None, 150, P), (None, 200, P)], True, note=MORE)),
 (["온수 40g으로 30초 블루밍 후 100/100/50g"], "하리오(HARIO):", "마무리", F(V, 20, None, None, [150, 150], [(0, 40, B), (30, 140, P), (None, 240, P), (None, 290, P)], True)),
 (["머신 92도", "원두 18g, 28~30초간 36~40g"], "에스프레소: 머신", "추출", esp(18, [36, 40], [28, 30], [92, 92])),
 (["900um", "Step 3", "80g", "2:10"], "HARIO 드리퍼 기준", "추출 완료", F("하리오 드리퍼", 20, None, [90, 90], [130, 130], [(0, 60, B), (30, 200, P), (90, 280, P)], True, grind="900um")),
 (["하리오) 알파", "0:30 · 100g", "1:00 · 80g"], "HARIO(하리오) 알파", "가수", F("하리오 알파 드리퍼", 20, None, [93, 93], [110, 110], [(0, 40, B), (30, 140, P), (60, 220, P)], True, grind="700㎛", note="뜨겁게 마실 때는 추출한 뒤 물 50g을 더한다")),
 (["원두 15g(700um)", "필터 2장 린싱"], "에어로프레스: 물 온도", "강하게 푸쉬", F("에어로프레스", 15, None, [90, 92], [150, 150], [], grind="700um", conflict="물을 얼마나 붓는지 적혀 있지 않습니다.")),
 (["원두 30g / 물 89°C"], "하리오 —", "물 추가", F(V, 30, None, [89, 89], [200, 200], [(0, 30, B), (90, 80, P), (None, 130, P)], True, note="진하게 추출한 뒤 취향에 따라 물을 더한다")),
 (["93℃ 물 40g으로 1분 브루잉, 물 100g 추가"], "AeroPress:", "가수", F("에어로프레스", 20, None, [93, 93], None, [(0, 40, B), (60, 140, "붓고 가볍게 젓기")], True, note="정방향으로 추출하고 취향에 따라 물을 더한다")),
 (["원두 30g, 92℃ 물을 눈금 1.5까지"], "에어로프레스: 순방향", "40초 후 프레스", F("에어로프레스", 30, None, [92, 92], None, [], note="정방향으로 물을 붓고 가볍게 저은 뒤 40초 후 누른다", conflict="물의 양이 g이 아니라 에어로프레스 눈금(1.5)으로 적혀 있습니다.")),
]
def museo(t):
    i = max(t.find("추천 추출"), t.find("\n추출 기준\n")); b = t[i:].split("상품필수")[0] if i >= 0 else ""; out = []
    for keys, a, z, r in MUSEO:
        if all(k in b for k in keys): j = b.find(a); out.append((r, b[j:b.find(z, j) + len(z)]))
    return out

UNS_ROASTERS = {"인버트커피랩": "Invert Coffee Lab", "BIG SUR COFFEE": "Big Sur Coffee", "TANAT": "Tanat", "커피화 로스터스": "Coffee Hwa Roasters", "SEY": "SEY Coffee", "클라리멘토": "Clarimento", "스티머스 커피": "Steamers Coffee Factory"}
UNS = json.loads((HERE / "korea_unspecialty.json").read_text(encoding="utf-8"))
def unspecialty(no):
    """언스페셜티에 입점한 로스터가 상품마다 올린 추출 가이드(표). 표의 숫자를 그대로 옮긴다."""
    g = UNS["가이드"].get(UNS["상품"].get(no), {}); out = []
    for kind, d in g.items():
        f = {x["label"]: x["value"] for x in d["fields"]}; rows = (d.get("table") or {}).get("rows", [])
        ev = " / ".join([{"filter": "HOT BREWING", "iced": "ICE BREWING", "espresso": "ESPRESSO"}[kind]] + [f"{k} {v}" for k, v in f.items()] + [" ".join(r) for r in rows] + d["tips"])
        num = lambda s: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]
        if kind == "espresso":
            t = num(f["추출 시간"])[:2 if "~" in f["추출 시간"] else 1]
            if rows:   # 인버트커피랩: 메뉴마다 원두량이 다르다. '기본(아메리카노)' 줄을 쓴다.
                v = {r[0]: r for r in rows}; m = v["기본(아메리카노)"]
                r = esp(num(m[1])[0], rng(num(m[2])[0]), rng(t[0]), note=f"{f['바스켓']} 바스켓, 아메리카노용. 에스프레소는 원두 {v['에스프레소'][1]}, 라떼는 {v['라떼'][1]}을 쓴다")
            else: r = esp(num(f["원두 양"])[1], None, rng(*t), note=f"더블 기준, 싱글은 원두 {num(f['원두 양'])[0]:g}g. 추출 비율 {f['추출 비율']}") | dict(ratio=f["추출 비율"])
            out.append((r, ev)); continue
        steps, water, end = [], None, None
        for a, b in rows:
            if a.startswith("추출 종료"): end = secs(re.sub(r"^약 | 이내$", "", b)); continue
            if not re.match(r"\d차", a): continue
            m = re.search(r"\((\d+):(\d\d)", a); tot = num((re.search(r"누적 ([^)]*)", b) or [0, b.split("g")[0]])[1]); steps.append((int(m[1]) * 60 + int(m[2]), tot[-1], B if not steps else P)); water = tot
        c = num(f["물 온도"].replace("°C", "")); tool = {"하리오 01": V}.get(f["드리퍼"], f["드리퍼"]); note = []
        if "SD1R" in tool: tool = V; note.append("SD1R 드리퍼를 써도 된다")
        if kind == "iced": tool += " (아이스)"; note.append(f"추출이 끝나면 서버에 얼음 {num(f['얼음 양'])[0]:g}g을 넣는다")
        if len(water) > 1: note.append(f"물은 {water[0]:g}~{water[1]:g}g 범위")
        r = F(tool, num(f["원두 양"])[0], water[-1], rng(c[0], c[-1]), end, steps); r["grind"] = f["분쇄도"].split(" (")[0].replace(" · ", ", ")
        if note: r["note"] = ". ".join(note)
        out.append((r, ev))
    return out

TEXT = {"leesarcoffee.com": leesar, "caffemuseo.co.kr": museo, "coffeenaproasters.com": nap, "lussolab.co.kr": lusso, "manufactcoffee.com": manufact, "namusairo.com": namu, "sowncoffee.com": sown, "hankookcoffee.co.kr": hankook, "beanbrothers.co.kr": bb, "coffeecg.com": cg, "elcafe.co.kr": elcafe}


def read(host, t):
    """[(추출법, 근거)]. 원문에 없는 숫자가 있으면 버린다."""
    good, bad = [], []
    for r, ev in TEXT.get(host, lambda t: [])(t):
        ev = re.sub(r"\s*\n\s*", " / ", ev).strip(); (good if evidence_ok(r, ev) else bad).append((r, ev))
    return good, bad
