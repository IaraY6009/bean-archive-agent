"""국내 쇼핑몰 상품명 정리: 원두만 고르고, 판매 문구를 떼고, 산지·가공·판매 상태를 읽는다."""
import html, re, unicodedata

NOT = re.compile(r"(?i)생두|드립\s?백|드립커피백|커피백|티백|캡슐|콜드\s?브루|더치|스틱|액상|원액|RTD|인스턴트|파우치|사셰|텀블러|머그|글라스|컵(?!\s?오브)|잔\b|드리퍼|서버|그라인더|저울|주전자|케틀|필터\s?\d|여과지|종이필터|티셔츠|반팔|후드|모자|양말|에코백|파우더|시럽|초콜릿 ?(?:바|세트)|쿠키|케이크|바닐라빈|우유|차 ?세트|정기\s?(?:구독|배송)|구독|상품권|기프트|선물|클래스|교육|수업|세미나|멤버십|키링|스티커|포스터|책\b|매거진|달력|캘린더|엽서|마그넷|컨테이너|보관|캐니스터|텀블|스푼|스카프|저금통|머신|세정|브러시|바스켓|템퍼|탬퍼|샘플러|샘플\b|맛보기|체험|개인결제|결제창|배송비|퇴직|납품|도매|wholesale|sample|capsule|drip ?bag|coffee ?bag|cold ?brew|tumbler|t-shirt|goods\b|gift|subscription|올인원|세트|\bset\b|조각|에이드|자몽|과자|굿즈|롱슬리브|홀더|캡\b|볼캡|비누|향수|캔들|타월|앞치마|노트북|노트\b|인센스|기계|제빙|오일|꿀\b|잼\b|주스|음료|소스|베이스|홍차|말차|녹차|밀크티|토스트|그래놀라|간편커피|포트\b|웨이브 ?사이클론|레인지|필터페이퍼|filter ?paper")
ORI = ["에티오피아", "콜롬비아", "과테말라", "케냐", "코스타리카", "에콰도르", "브라질", "파나마", "온두라스", "엘살바도르", "니카라과", "페루", "볼리비아", "멕시코", "자메이카", "르완다", "부룬디", "탄자니아", "우간다", "콩고", "예멘", "인도네시아", "인도", "파푸아뉴기니", "베트남", "태국", "미얀마", "라오스", "중국", "하와이", "동티모르", "네팔", "도미니카", "말라위", "잠비아", "쿠바", "필리핀", "대만"]
EN = dict(ethiopia="에티오피아", colombia="콜롬비아", guatemala="과테말라", kenya="케냐", brazil="브라질", panama="파나마", honduras="온두라스", ecuador="에콰도르", peru="페루", bolivia="볼리비아", mexico="멕시코", rwanda="르완다", burundi="부룬디", tanzania="탄자니아", uganda="우간다", yemen="예멘", indonesia="인도네시아", nicaragua="니카라과", jamaica="자메이카", china="중국", hawaii="하와이") | {"costa rica": "코스타리카", "el salvador": "엘살바도르", "papua": "파푸아뉴기니"}
HINT = {"예가체프": "에티오피아", "시다모": "에티오피아", "시다마": "에티오피아", "구지": "에티오피아", "하라 ": "에티오피아", "안티구아": "과테말라", "우에우에테낭고": "과테말라", "수프리모": "콜롬비아", "후일라": "콜롬비아", "우일라": "콜롬비아", "나리뇨": "콜롬비아", "만델링": "인도네시아", "수마트라": "인도네시아", "따라주": "코스타리카", "따라쥬": "코스타리카", "타라주": "코스타리카", "산토스": "브라질", "세하도": "브라질", "세라도": "브라질", "블루마운틴": "자메이카", "모카 마타리": "예멘", "킬리만자로": "탄자니아", "코나": "하와이", "보케테": "파나마", "에스메랄다": "파나마"}
PROC = [("무산소", r"무산소|아나에로빅|아나에어로빅|애너로빅|에너로빅|언에어로빅|anaerobic"), ("카보닉 매서레이션", r"카보닉|carbonic"), ("코퍼먼트", r"코퍼먼트|코퍼멘|co-?ferment|인퓨즈드|인퓨전|infused"), ("펄프드 내추럴", r"펄프드\s?내추럴|pulped natural"), ("허니", r"(?<!코케)(?<!코케 )허니|(?<!koke )honey"), ("웻 헐링", r"웻\s?-?\s?[헐훌]|길링|wet[ -]?hull"), ("세미 워시드", r"세미\s?-?\s?워시드|semi[ -]?washed"), ("내추럴", r"내추럴|네추럴|내츄럴|네츄럴|natural"), ("워시드", r"워시드|수세식|washed")]


def bean(title): return not NOT.search(title)

def origin(*texts):
    for t in texts:
        f = [o for o in ORI if re.search(rf"{o}(?!네시아)", t)] or [v for k, v in EN.items() if re.search(rf"(?i)\b{k}", t)] or [v for k, v in HINT.items() if k in t]
        f = list(dict.fromkeys(f))
        if len(f) == 1: return f[0]
        if f: return None
    return None

def process(t): return next((k for k, p in PROC if re.search(p, t, re.I)), None)

def tidy(t, roaster=""):
    """'[Bean] 콜롬비아 루비 200g (로스팅 12월19일)' → '콜롬비아 루비'"""
    t = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", t))); t = re.sub(r"[​﻿ ]", " ", t)
    t = re.sub(r"\s*(?:[│|]|–| - |:\s)\s*(?=[^│|]*(?:커피|로스터|coffee|roaster|LEESAR|로우키|WERK|HYTTE|주식회사|구매|원두 -)).*$", "", t, flags=re.I)
    t = re.sub(r"\[[^\]]{0,24}\]|【[^】]*】|\((?:[^)]*(?:로스팅|배송|할인|중지|품절|단종|g\b|kg|중배전|강배전|약배전|대용량|\d+월|디개싱)[^)]*)\)", " ", t, flags=re.I)
    t = re.sub(r"\d[\d,]*\s*-?>\s*[\d,]+|[★☆♥❤✨🎄☕]+", " ", t)
    t = re.sub(r"(?i)(?:\s*[/,xX×+]?\s*\d+(?:\.\d+)?\s*(?:kg|g|그램)\b(?:\s*[xX×]\s*\d+)?)+\s*(?:대용량|한정|소용량)?", " ", t)
    t = re.sub(r"(?:스페셜티\s*)?(?:원두\s?커피|커피\s?원두|커피콩|홀빈)\s*$|\s원두\s*$|^원두\s|\s*(?:무료배송|당일로스팅|예약판매)\s*", " ", t.strip())
    return re.sub(r"\s+", " ", t).strip(" -_/,·|:")


# ---- 여러 사이트의 이름을 한 가지 모양으로 -------------------------------------------------
GOODS = re.compile(r"KING콩|보틀|드립체어|오간자|종이백|집게|저널|펜\b|클립펜|셔츠|한눈에|\d종|세트|샘플러|샘플|구독|모음|수질|컬렉션 ?\d*PKG|선물|패키지|증정|증점|기프트|바우처|클래스|원두 ?선택|골라")
HAN, LAT = re.compile("[가-힣]"), re.compile("[A-Za-z]")
FRONT = r"갓볶은 ?커피|갓볶은|스페셜티 커피|스페셜티|실속형\.|Single Origin|THE 시리즈 - |Blend / |싱글 ?오리진|커피 원두|원두|추희|시즌 블렌드 (?=드 )|대용량|사업자용|\d{4}(?:-\d{4})?(?= (?!holiday))"
def core(r): return re.sub(r"커피컴퍼니|커피로스터스|로스터스|로스터리|팩토리|커피|코리아|컴퍼니|주식회사|\s|coffee|roasters?", "", r.lower())

def names(title, roaster, roaster_en=None):
    """상품명 → (한글 이름, 영문 이름). 'Lot 7'은 영문 이름이 아니라 같은 농장의 다른 원두를 가르는 말이므로 한글 이름에 남긴다."""
    ko, en = split(title, roaster, roaster_en)
    if ko and en and re.fullmatch(r"(?i)lot\.? ?#?\w+", en): ko, en = f"{ko} {en}", None
    if en and en.isupper() and len(en) > 6: en = " ".join(w.title() if w.isalpha() and len(w) > 3 else w for w in en.split())
    return ko, en

def split(title, roaster, roaster_en=None):
    """상품명 → (한글 이름 | None, 영문 이름 | None). 한 이름 안에 두 언어가 같이 있으면 나눈다."""
    t = tidy(title); t = re.sub(r"\((?:중지|품절|단종|리뉴얼[^)]*|NEW|new|신상품?|한정)\)|\*\s*(?=\d{4})|(?<=\s)200$", " ", t); t = re.sub(r"\s+", " ", t.replace(", ", " ")).strip()
    for r in sorted({roaster, roaster.replace(" ", ""), roaster_en or roaster, re.sub(r"\s*(커피)?\s*로스터스$|\s*커피$", "", roaster)}, key=len, reverse=True):
        if len(r) > 1 and len(t) > len(r) + 1: t = re.sub(rf"(?i)^{re.escape(r)}(?=[\s\]:|-])[\s\]:|-]*", "", t)
    for _ in range(3): t = re.sub(rf"(?i)^(?:{FRONT})\s*", "", t).strip(" -_/,·|:.") or t
    t = re.sub(r"\s*(?:스페셜티|커피|Whole)$", "", t) if len(t) > 8 else t
    if "|" in t:
        ps = [x.strip() for x in t.split("|")]; return next((x for x in ps if HAN.search(x)), None), next((x for x in ps if LAT.search(x) and not HAN.search(x)), None)
    if " / " in t:
        a, b = (x.strip() for x in t.split(" / ", 1))
        if HAN.search(b) and not HAN.search(a) and len(a) > 5: return b, a
    m = re.match(r"^([^A-Za-z]*[가-힣](?:[^A-Za-z]|(?<=[\s\-#])[A-Z0-9.\-]{1,7}(?=\s))*?)[\s(]+([A-Z][A-Za-zÀ-ÿ'’.\-]*[a-z][^가-힣]*|[A-Z][A-Z .'\-]{6,})\)?$", t)
    if m: return m[1].strip(" (-/"), m[2].strip(" )")
    m = re.match(r"^([A-Z][A-Za-zÀ-ÿ'’.\-\s]{5,}?)[\s(]+([가-힣][^A-Za-z]*)\)?$", t)
    if m: return m[2].strip(" )"), m[1].strip()
    m = re.match(r"^([A-Za-z][^가-힣]{5,}?)\((.*[가-힣].*)\)$", t)
    if m: return m[2].strip(), m[1].strip()
    return (t, None) if HAN.search(t) else (None, t)
