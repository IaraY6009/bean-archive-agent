"""새로 찾은 국내 공식몰 일곱 곳에서 추출법까지 공개한 원두. 실행: python ingest/korea_recipes.py <수집 폴더>  → ingest/korea_recipes.json(맛과 원두).
추출법은 판매 페이지의 글에서 뽑고, 숫자가 원문에 없으면 멈춘다. 이름·원산지·가공·컵 노트는 페이지를 읽고 표로 옮겼다. 파일 첫 줄은 <!--주소-->다."""
import html, json, re, sys, urllib.parse as U
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from korea import B, F, ICE_NOTE, P, V, evidence_ok
from korea_new import tasted
from korea_sites import esp
from server.sale import ended
from unspecialty import same

DAY, ICED = "2026-12-30", V + " (아이스)"
sec = lambda s: int(s.split(":")[0]) * 60 + int(s.split(":")[1])
num = lambda s: float(s) if "." in s else int(s)
near = lambda s: [num(x) for x in re.findall(r"[\d.]+", s)][:2] * (1 if len(re.findall(r"[\d.]+", s)) > 1 else 2)   # '91 ~ 92' → [91, 92], '93' → [93, 93]
def plus(m, a, b): x, d = num(m[a]), num(m[b]); return [x - d, x + d]
def total(gs):
    out = []
    for g in gs: out.append((out[-1] if out else 0) + g)
    return out
pour = lambda at, to: [(a, g, B if i == 0 else P) for i, (a, g) in enumerate(zip(at, to))]
def cut(t, a, b): m = re.search(rf"{a}.*?(?={b}|$)", t); return m[0].strip(" -*﻿") if m else ""


def maison(t):
    out = []
    for name in ("HOT", "ICE"):
        s = cut(t, rf"{name} 원두량", r"ICE 원두량|환경을 위한|친환경 패키지|원두백|배 송 안 내" if name == "HOT" else r"환경을 위한|친환경 패키지|원두백|배 송 안 내|목표 추출 완료")
        m = re.search(r"원두량 ([\d.]+) g / 물 추출량 (\d+) ml / 물 온도 ([\d.]+)°C → 75°C 분쇄도 Mahlkönig EK43 · ([\d.]+)", s); run, to, bad = 0, [], None
        for part in re.split(r"(?=(?:첫 번째|두 번째|세 번째|네 번째|마지막) 푸어링)", s)[1:]:
            run += int(re.search(r"(\d+) ml를", part)[1]); say = re.search(r"(?:누적 물량|총 추출용 물량) (\d+) ml", part)
            if say and int(say[1]) != run: bad = bad or f"나눠 붓는 양을 더하면 {run}g인데 원문에는 누적 {say[1]}g이라고 적혀 있습니다."; run = int(say[1])
            to.append(run)
        if to[-1] != int(m[2]): bad = bad or f"물의 양은 {m[2]}g인데 나눠 붓는 양의 합은 {to[-1]}g입니다."
        time = re.search(r"대략 (\d)분 ?(\d+)초|약 (\d)분 (\d+)초에 추출을 마무리", s); w = [int(x) for x in time.groups() if x] if time else None
        more = re.search(r"바이패스 물 ?을? ?([\d~–]+) ?ml", s); note = "마지막 물은 75도로 낮춰 붓는다" + (f". 추출한 뒤 물 {more[1].replace('–', '~')}g을 더해 입맛에 맞춘다" if more else "") + (f". {ICE_NOTE}" if name == "ICE" else "")
        tool = (V if "V60 핸드 드립 레시피" in t else "드리퍼") + (" (아이스)" if name == "ICE" else "")
        out.append((F(tool, num(m[1]), int(m[2]), sorted([num(m[3]), num(re.search(r"첫 번째 푸어링 — ([\d.]+)°C", s)[1])]), [w[0] * 60 + w[1]] * 2 if w else None, pour([0] + [None] * 9, to), summed=not bad) | dict(grind=f"EK43 {m[4]}", note=note) | (dict(conflict=bad) if bad else {}), f"핸드 드립 레시피 {s}"))
    return out


def ildio(t):
    s = cut(t, "<추출 가이드>", r"Review|서버에 얼음을"); m = re.search(r"도징량 (\d+)g 추출시간 (\d+)~(\d+)초 추출량 (\d+)~(\d+)g", s); out = [(esp(int(m[1]), [int(m[4]), int(m[5])], [int(m[2]), int(m[3])]), s)]
    if m := re.search(r"브루잉 원두 (\d+)g 물 양 (\d+)g 물 온도 (\d+)℃ 분쇄도 ([\d.~]+)mm 드리퍼 하리오 V60 추출시간 2분 30초", s):
        g = [int(x) for x in re.findall(r"(\d+)g(?:을|의)", s[m.end():])]; at = [0, *([None] * 3)]; bloom = int(re.search(r"(\d+)초간 뜸", s)[1]); at[1] = bloom
        out.append((F(V, int(m[1]), int(m[2]), near(m[3]), [150, 150], pour(at, total(g)), summed=True) | dict(grind=f"{m[4]}mm"), s))
    for name, tool in (("HOT", V), ("ICED", ICED)):   # 로스터가 따로 적은 추천 레시피. 드리퍼 이름은 적혀 있지 않다
        if m := re.search(rf"<{name}> 원두 (\d+)g 분쇄도 ([\d.~]+)mm 물 (\d+)g / (\d+)℃ 추출시간 ([\d:]+) ?~ ?([\d:]+)(.*?)(?=<ICED>|$)", s):
            g = [int(x) for x in re.findall(r"(\d+)g의", m[7])]; out.append((F("드리퍼" + (" (아이스)" if name == "ICED" else ""), int(m[1]), int(m[3]), near(m[4]), [sec(m[5]), sec(m[6])], pour([0, int(re.search(r"(\d+)초간", m[7])[1]), None, None], total(g)), summed=True) | dict(grind=f"{m[2]}mm") | (dict(note=ICE_NOTE) if name == "ICED" else {}), s))
    return out


def signature(t):
    s = cut(t, "BREW GUIDE ▶", r"안내 사항|상품 원산지|적립 \d").replace("–", "-"); own = cut(t, "추출은 UFO Dripper", "—"); out = []
    if m := re.search(r"Brew Ratio는 약 1:16.1정도로 (\d+)g의 커피와 (\d+)g", own):
        out.append((F("UFO 드리퍼", int(m[1]), int(m[2]), [94, 94], [120, 140], pour([0, 35, None, None], [40, 110, 160, 210]), summed=True) | dict(grind="코만단테 23-25클릭, EK43 15.5-16", note="시바리스트 FAST 필터를 쓰고, 마지막 물 50g은 79도로 낮춰 붓는다"), own))
    if m := re.search(r"Espresso - (\d+)g / (\d+)~(\d+)g, (\d+)~(\d+)초, (\d+)°C Hot Filter - (\d+)g / (\d+)g, ([\d:]+)~([\d:]+), (\d+)°C Iced Filter - (\d+)g / (\d+)g, ([\d:]+)~([\d:]+), (\d+)°C", s):
        n = [x if ":" in x else int(x) for x in m.groups()]; c = re.search(r"Hot Filter: 코만단테 ([\d~]+)클릭.*?Iced Filter: 코만단테 ([\d~]+)클릭", t); ev = f"{c[0]} / {s}"
        return out + [(esp(n[0], n[1:3], n[3:5], [n[5]] * 2), ev), (F(V, n[6], n[7], [n[10]] * 2, [sec(n[8]), sec(n[9])], []) | dict(grind=f"코만단테 {c[1]}클릭"), ev), (F(ICED, n[11], n[12], [n[15]] * 2, [sec(n[13]), sec(n[14])], []) | dict(grind=f"코만단테 {c[2]}클릭"), ev)]
    m = re.search(r"Espresso 추출 비율\(Brew Ratio\) - 약 1:1.5 ~ 1:1.8 (\d+)g / (\d+)-(\d+)g 추출 추출 시간 (\d+) - (\d+)초", s); d, a, b = (int(x) for x in m.groups()[:3])
    out.append((esp(d, [a, b], [int(m[4]), int(m[5])]) | ({} if b / d < 2 else dict(conflict=f"비율은 1:1.5~1:1.8인데 {d}g으로 {a}~{b}g을 뽑으라고 적혀 있습니다.")), s))
    hot, ice = cut(s, "Hot Filter Coffee", "Iced Filter"), cut(s, "Iced Filter Coffee", "$")
    steps = lambda x: [int(g) for g in m[1].split("-")] if (m := re.search(r"280g, ([\d-]+)|(?<=210g, )([\d-]+)", x)) and m[1] else [int(g) for g in m[2].split("-")] if m else [int(g) for g in re.findall(r"(?:Blooming|pour) - (\d+)g", x)]
    tm = lambda x: [sec(v) for v in re.search(r"추출 시간 ([\d:]+) ~ ([\d:]+)", x).groups()]; at = lambda x, n: [0, 30 if "30sec" in x else None, *([None] * n)]
    first = hot.split("추출 비율(Brew Ratio) - 1 : 15 ")[0]; g = steps(first); out.append((F("드리퍼", 18.5, 280, None, tm(hot), pour(at(first, 5), total(g)), summed=bool(g)) | (dict(note="원두는 18.5~19g 범위") if "19g" in first else {}), "Hot Filter: " + first))
    g = [] if "40 ~ 50g" in ice else steps(ice); out.append((F("드리퍼 (아이스)", 28, 210, None, tm(ice), pour(at(ice, 5), total(g)), summed=bool(g)), "Iced Filter: " + ice)); return out


def callas(t):
    s = cut(t, "에스프레소 추출 가이드", "NOTICE").replace("–", "-"); m = re.search(r"DOSE ([\d.]+) - ([\d.]+)g 원두 YIELD (\d+)g ±(\d+)g TIME (\d+)초 ±(\d+)초 TEMP ([\d.]+) - ([\d.]+)℃", s)
    return [(esp(num(m[2]), plus(m, 3, 4), plus(m, 5, 6), [num(m[7]), num(m[8])], note=f"원두는 {m[1]}~{m[2]}g 범위, IMS H26.5 바스켓 기준"), s)]


def august(t):
    if "BREWING GUIDE HOT 기준" in t:
        s = cut(t, "BREWING GUIDE", "ICE로"); return [(F("드리퍼", 18, 260, [95, 95], None, pour([0, 45, None], [50, 160, 260])) | dict(grind="EK34 10-10.5", note="마지막 물은 커피 위로 물이 1cm 아래로 내려갔을 때 붓는다"), s)]
    s = cut(t, "분류 도징량", "ROASTING Level|REVIEW").replace("–", "-"); out = []
    for name, a in (("Hot", r"Hot (15)-(16)g (250)g 1:16"), ("Ice", r"Ice (17)-(18)g (220)g 1:12")):
        m = re.search(a + r" (\d+) ±1℃", s); g = re.search(r"EK43s/([\d.]+) C40/(\d+)-(\d+)", s); part = s[m.start():]; last = re.search(rf"pour up to {m[3]}g \((\d분) ?(중반|초반|후반) 추출완료\)", part.split("Ice")[0] if name == "Hot" else part)
        note = [f"원두는 {m[1]}~{m[2]}g 범위"] + ([f"{last[1]} {last[2]}에 추출이 끝난다"] if last else []) + (["뜸 들일 때는 물 온도를 올린다"] if name == "Hot" and "뜸 과정에서는 온도를 올려" in s else [])
        out.append((F("드리퍼" + (" (아이스)" if name == "Ice" else ""), int(m[2]), int(m[3]), [int(m[4]) - 1, int(m[4]) + 1], None, pour([0, 45, None], [60, 160, int(m[3])])) | dict(grind=f"코만단테 {g[2]}-{g[3]}클릭, EK43s {g[1]}", note=". ".join(note)), s))
    return out


def nap(t):
    out = []
    for name in ("HOT", "ICE"):
        s = cut(t, rf"Filter {name}\.", "Check out"); m = re.search(r"Ratio : (\d+)g / (\d+)g Water Temp : (\d+) ~ (\d+)℃ Grind : (Coarse|Medium fine)", s); st = re.findall(r"([\d:]{5})~ \+?\d+g（Total: (\d+)g）", s); end = sec(re.search(r"Approx ([\d:]+)", s)[1])
        out.append((F(V if name == "HOT" else ICED, int(m[1]), int(m[2]), [int(m[3]), int(m[4])], [end, end], pour([sec(a) for a, _ in st], [int(g) for _, g in st])) | dict(grind={"Coarse": "굵게", "Medium fine": "중간보다 곱게"}[m[5]]) | (dict(note="서버에 얼음 100g을 담아 놓고 추출한다") if name == "ICE" else {}), s))
    return out


def changgo(t):
    s = cut(t, "에스프레소 \\(18g 바스켓 기준\\)", "분쇄선택"); m = re.search(r"원두 양 : (18)g 추출 양 : (36)g .*?추출 온도 : (\d+)도 ~ (\d+)도 추출 시간 : (\d+)초 ± (\d+)초", s); out = [(esp(18, [36, 36], plus(m, 5, 6), [int(m[3]), int(m[4])]), s)]
    for name, tool in (("HOT", V), ("ICE", ICED)):
        m = re.search(rf"{name} 원두 양 : (\d+)g 추출 온도 : (\d+)도 ~ (\d+)도 뜸 물 양 : (\d+)g \((\d+)초\) 1차 물 양 : (\d+)g\(ml\) 2차 물 양 : (\d+)g", s); to = total([int(m[4]), int(m[6]), int(m[7])])
        out.append((F(tool, int(m[1]), to[-1], [int(m[2]), int(m[3])], [120, 150], pour([0, int(m[5]), None], to), summed=True) | (dict(note="서버에 얼음을 조금 넣고 추출한다") if name == "ICE" else {}), s))
    return out


# 주소의 상품 번호: (한글 이름, 영문 이름, 블렌드인가, 원산지, 가공, 컵 노트[, 페이지에 없거나(unstated) 일부만 적힌(partial) 칸]). 지역 이름만 적힌 블렌드는 나라가 하나로 정해지는 지역만 나라로 옮겼다
SHOPS = {
 ("메종 노트르테르", "Maison Notre Terre", maison): {
  "109": ("베트남 96B THA1 내추럴", None, 0, "베트남", "내추럴", "오렌지, 볶은 곡물, 구운 아몬드, 카카오"), "58": ("브라질 과리로바 허니 더블 발효", None, 0, "브라질", "허니", "플로랄, 레몬그라스, 와인, 포도, 헤이즐넛"),
  "110": ("에콰도르 핀카스 델 푸투시오 티피카 메호라도 워시드", None, 0, "에콰도르", "워시드", "플로랄, 베르가못, 자몽, 루바브, 감과즙, 꿀, 토마토"), "108": ("에티오피아 게샤빌리지 수르마 모스토 허니 E25", None, 0, "에티오피아", "무산소, 허니", "인동초, 얼그레이, 복숭아, 로즈, 레몬"),
  "96": ("에티오피아 예가체프 아베바 워시드", None, 0, "에티오피아", "워시드", "백합, 황도, 망고스틴, 아카시아 꿀"), "100": ("예멘 압둘 하킴 내추럴", None, 0, "예멘", "내추럴", "요거트, 열대과일, 플로랄, 럼"),
  "47": ("온두라스 핀카스 미에리쉬 옐로우 파카마라 워시드", None, 0, "온두라스", "워시드", ""), "71": ("온두라스 핀카스 미에리쉬 오아시스 게이샤 워시드", None, 0, "온두라스", "워시드", "부케 꽃, 구아바, 베리, 꿀, 쥬시"),
  "76": ("콜롬비아 EFM 497 핑크 버번 허니 더블 발효", None, 0, "콜롬비아", "허니", "망고, 패션푸르트, 블랙커런트, 오렌지, 카라멜"), "98": ("콜롬비아 아로마나티보 게이샤 에코 허니 락틱", None, 0, "콜롬비아", "허니", "인동초, 자스민, 금귤꽃, 시트러스, 달콤함, 카카오"),
  "81": ("콜롬비아 아로마나티보 컨티늄 허니 락틱", "AROMANATIVO Continuum", 0, "콜롬비아", "허니", "자스민, 로즈, 레몬그라스, 바질, 베리, 시트러스, 카카오, 사탕수수"), "54": ("콜롬비아 엘 모멘토 파라이소 디카페인", None, 0, "콜롬비아", "디카페인", "복숭아, 크랜베리, 밀크, 캬라멜, 누가, 견과류"),
  "115": ("콜롬비아 페나스 블랑카스 디카페인", None, 0, "콜롬비아", "디카페인", "파인애플, 라임, 견과류, 티무트 페퍼, 캐러멜"), "105": ("탄자니아 아카시아힐스 파카마라 워시드", None, 0, "탄자니아", "워시드", "플로랄, 포멜로, 사탕수수"),
  "73": ("파나마 에스메랄다 엘벨로 게이샤 내추럴", None, 0, "파나마", "내추럴", "자스민, 로즈, 블랙베리, 커런트, 코코아, 바닐라, 시나몬"), "114": ("파나마 에스메랄다 하라미요 게이샤 내추럴", None, 0, "파나마", "내추럴", "오렌지꽃, 장미, 베르가못, 블랙체리, 딸기, 건자두, 초콜릿"),
  "87": ("파나마 핀카 하트만 내추럴", None, 0, "파나마", "내추럴", "라즈베리, 블루베리, 건자두, 코코아, 와이니"), "104": ("파나마 하이유 로스 라호네스 게이샤 내추럴", None, 0, "파나마", "내추럴", "로즈, 오렌지 꽃, 리치, 라스베리, 꿀, 체리"), "95": ("페루 치리로마 크라운 게이샤", None, 0, "페루", "무산소, 워시드", "로즈, 인동초, 베르가못, 레몬그라스, 복숭아, 파인애플")},
 ("시그니쳐로스터스", "Signature Roasters", signature): {
  "58": ("에티오피아 아리차 워시드 다크로스트", None, 0, "에티오피아", "워시드", "초콜릿, 블랙커런트, 황설탕, 복숭아, 자스민"), "2": ("시너지 블렌드", "SYNERGY", 1, "에티오피아, 콜롬비아", "내추럴, 워시드", "파인애플, 자몽, 오렌지, 쥬시, 긴 여운"),
  "4": ("디카페인 시그니쳐 셀렉션", "Decaf Signature Selection", 0, "콜롬비아", "디카페인", "바닐라빈, 시러피, 캐러멜, 브라운 슈가"), "100": ("과테말라 COE 2위 엘모리토 게이샤 워시드", None, 0, "과테말라", "워시드", "플로럴, 아카시아 꿀, 복숭아 잼, 쥬시"),
  "14": ("콜롬비아 라 플라타 AA+ 워시드", "COLOMBIA La Plata AA+ Washed", 0, "콜롬비아", "워시드", "황설탕, 오렌지필, 밀크 초콜릿, 시러피"), "61": ("콜롬비아 후일라 워시드 다크로스트", None, 0, "콜롬비아", "워시드", "버터스카치, 달고나, 크리미, 다크초콜릿"),
  "84": ("에티오피아 '문규 셀렉션' 내추럴 3", "Ethiopia 'Moonkyu Selection' Natural 3", 0, "에티오피아", "내추럴", "베르가못, 딸기, 파파야, 살구, 쥬시"), "87": ("파나마 밤비토 에스테이트 커피 '하이랜드 그레이스' 게이샤 워시드", None, 0, "파나마", "워시드", "자스민, 베르가못, 만다린 오렌지, 메이어레몬, 실키"),
  "105": ("과테말라 비스타 에르모사 게이샤 내추럴", None, 0, "과테말라", "내추럴", "플로럴, 자두, 복숭아, 체리, 적사과, 건과일"), "91": ("콜롬비아 세로 아줄 by 문규프로토콜 게이샤 내추럴", None, 0, "콜롬비아", "내추럴", "히비스커스, 드라이 레드와인, 딸기 잼, 열대과일")},
 ("일디오커피로스터스", None, ildio): {
  "672": ("봄볕", None, 1, "에티오피아, 과테말라, 콜롬비아", None, "유자, 오렌지, 머스캣 포도, 캐모마일", dict(unstated=["process"])), "690": ("결실", None, 1, "과테말라, 에티오피아, 브라질", "내추럴", "사과, 배, 건자두, 잣", dict(partial=["process"])),
  "697": ("여운", None, 1, "에티오피아", "워시드, 내추럴", "블루베리, 딸기, 얼그레이, 라벤더, 긴 여운"), "681": ("파란", None, 1, "에티오피아", "워시드, 내추럴", "체리, 라즈베리, 상그리아, 꿀, 긴 여운")},
 ("올웨이즈어거스트", "Always Au8ust", august): {
  "259": ("에티오피아 와테 워시드", "Ethiopia Guji Hambella Wate", 0, "에티오피아", "워시드", "플로럴, 오렌지, 리치"), "250": ("과테말라 팜포힐라 루이루11 애너로빅 내추럴", "Guatemala Pampojila", 0, "과테말라", "무산소, 내추럴", "아몬드크루아상, 로즈힙, 체리, 포도캔디"),
  "247": ("엘살바도르 라스 라데라스", "El Salvador Las Laderas", 0, "엘살바도르", "워시드", "구아바, 무화과, 복숭아, 크림"), "253": ("에티오피아 부르사 휴레 74158 모스토 애너로빅 내추럴", "Ethiopia Bursa Hure", 0, "에티오피아", "무산소, 내추럴", "청포도, 베리, 파인애플, 열대과일"),
  "249": ("콜롬비아 엘트리운포 수단루메 모스토 내추럴", "Colombia El Triunfo", 0, "콜롬비아", "내추럴", "닥터페퍼, 레드와인, 키위, 파인애플"), "256": ("볼리비아 트라피체 자바 코코내추럴", "Bolivia Trapiche", 0, "볼리비아", "내추럴", "녹차, 레이즌, 자두주스, 배, 시트러스"),
  "248": ("코스타리카 하시엔다 코페이 미란 옐로우 카투아이", "CostaRica Hacienda Copey", 0, "코스타리카", "내추럴", "파파야, 구아바, 열대과일, 꽃차"), "246": ("에티오피아 구지 우라가 타베 내추럴", "Ethiopia Guji Uraga Tabe", 0, "에티오피아", "내추럴", "자두, 리치, 서양배, 생강, 레몬티"),
  "251": ("코스타리카 하시엔다 코페이 이타다키 게이샤 트래디셔널 워시드", "Costa Rica Hacienda Copey ITADAKI", 0, "코스타리카", "워시드", "화이트 티, 베르가못, 리치, 오렌지블라썸"), "252": ("온두라스 엘 푸엔테 엘 세퀸 바티안 워시드", "Honduras El Puente · El Sequin", 0, "온두라스", "워시드", "말린 오렌지, 아쌈티, 리치, 적사과"),
  "142": ("에티오피아 두완초", "ETHIOPIA DUWANCHO", 0, "에티오피아", "워시드", "브랜디, 오렌지, 플로럴, 살구, 허니듀")},
 ("칼라스커피", None, callas): {
  "11": ("밀키웨이 블렌드", "Milkyway Blend", 1, "과테말라, 콜롬비아", "내추럴, 워시드", "구운 견과, 오렌지 잼, 플로럴, 캐러멜, 브라운 슈가", dict(partial=["origin"])), "12": ("와일드플라워 블렌드", "Wildflower Blend", 1, "에티오피아", "내추럴, 워시드", "플로럴, 복숭아, 텐저린, 사탕수수", dict(partial=["origin"])), "13": ("누아르블랑 블렌드", "Noir Blanc Blend", 1, "과테말라", "워시드", "통카 빈, 밀크 초콜릿, 메이플 시럽, 마카다미아")},
 ("커피냅 로스터스", "Coffee Nap Roasters", nap): {
  "99": ("콜롬비아 엘 파라이소 더블 무산소 발효 레드 플럼", "COLOMBIA El Paraiso Double Anaerobic Fermentation – Red Plum", 0, "콜롬비아", "무산소", "라즈베리, 석류, 쥬시, 체리, 스톤 프룻"), "98": ("에티오피아 시다마 벤사 분초 허니", "ETHIOPIA Sidama Bensa Buncho Honey", 0, "에티오피아", "허니", "스톤 프룻, 베리, 자스민, 스위트 캔디, 꿀"),
  "100": ("시즈널 블렌드 '겨울'", "SEASONAL BLEND. '겨울'", 1, "에티오피아, 르완다, 과테말라", "허니, 내추럴, 워시드", "")},
 ("커피창고", "Coffee Changgo", changgo): {"3817": ("에티오피아 아리차 G1 내추럴", "Ethiopia Aricha G1 Natural", 0, "에티오피아", "내추럴", "")},
}


def text(raw):
    raw = "".join(q for q in re.split(r"(?=<script\b)|(?<=</script>)|(?=<svg\b)|(?<=</svg>)|(?=<style\b)|(?<=</style>)", raw) if not q.startswith(("<script", "<svg", "<style")))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^<>]{0,800}>", " ", re.sub(r"^<!--.*?-->", "", raw))).replace("﻿", " "))


def main(folder):
    names = {(x["roaster_ko"], x["url"]) for x in json.loads((HERE / "korea_shops_names.json").read_text(encoding="utf-8"))}; out, taste = [], {}
    files = {re.sub(r"\?icid=[^&]*$", "", re.match(r"<!--(.*?)-->", f.open(encoding="utf-8", errors="ignore").read(800))[1]): f for f in Path(folder).glob("full/*/*.html")}
    for (ro, en_ro, parse), beans in SHOPS.items():
        for n, (ko, en, blend, origin, process, notes, *more) in beans.items():
            u = [u for r, u in names if r == ro and re.search(rf"/{n}(?:/|$)|product_no={n}\b", u)]
            if len(u) != 1: sys.exit(f"페이지가 하나가 아닙니다: {ro} {ko} {u}")
            raw = files[u[0]].read_text(encoding="utf-8"); got = []; t = text(raw)
            for r, ev in parse(t):
                ev = re.sub(r"\s+", " ", ev).strip()
                if not evidence_ok(r, ev): sys.exit(f"원문에 없는 숫자가 있습니다: {ro} {ko} {r} {ev}")
                got.append(r | {"_ev": ev})
            out.append(dict(roaster=ro, roaster_ko=ro, roaster_en=en_ro, name=ko, name_ko=ko, name_en=en, kind="블렌드" if blend else "싱글오리진", origin=origin, process=process, ended=ended(raw), url=u[0], also=[], channel="로스터 공식 사이트", recipes=got, checked=DAY, **(more[0] if more else {})))
            if notes: taste[f"{ro}|{same(ko)}"] = tasted(notes.split(", "))
    (HERE / "korea_recipes.json").write_text(json.dumps({"taste": taste, "new": out}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); P_ = main(sys.argv[1])
    for p in P_: print(p["roaster"], "|", p["name"], "| 품절" if p["ended"] else "|", [(r["tool"], r["dose_g"], r["water_g"] or r["yield_g"], r["temp_c"], r["time_s"], r["grind"], [(s["t"], s["to_g"]) for s in r["steps"]], r.get("conflict", "")) for r in p["recipes"]])
    print(len(P_), "종", sum(len(p["recipes"]) for p in P_), "개")
