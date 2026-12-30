"""프랜차이즈 커피 브랜드 가운데 핸드드립으로 내리는 방법을 공식으로 알린 곳의 원두. 실행: python ingest/korea_chains.py  → ingest/korea_chains.json(맛과 원두).
추출법은 모두 그 브랜드의 모든 원두에 쓰는 공통 안내다. 커피명가·전광수커피·유동커피는 상품 쪽에 붙은 그림을 눈으로 읽어 옮겼고, 스타벅스는 한국어 브루잉 가이드의 글이다.
원두 이름·원산지·맛은 상품 쪽에서 옮겼고, 적혀 있지 않은 것은 비워 둔다. 방법을 알리지 않은 프랜차이즈는 넣지 않는다(korea_names.py의 CHAIN)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from korea import B, F, ICE_NOTE, P, S, V, evidence_ok
from korea_new import tasted
from unspecialty import same

DAY, D = "2026-12-30", "드리퍼"

# 커피명가: 상품 쪽에 붙은 'Brewing Guide' 그림
MG_EV = "핸드드립 / 드리퍼 별 1인 1잔 기준 / 커피 양 : 하리오 15g, 칼리타 14g, 멜리타 14g / 총 물 양 : 뜨거운(92~94℃) 물 150g / 뜨거운 물을 30g을 골고루 적셔준다. / 30~35초간 뜸을 들인다. / 남은 120g의 물을 취향에 맞게 한 번 또는 여러 번 나누어 붓는다. / 2분15초 이내로 추출"
mg = lambda tool, d: (F(tool, d, 150, [92, 94], [135, 135], [(0, 30, B), (30, 150, P)], True, note="1인 1잔 기준. 남은 물은 한 번에 붓거나 여러 번 나누어 붓고, 2분 15초 안에 끝낸다"), MG_EV)
MYUNGGA = [mg("하리오 드리퍼", 15), mg("칼리타", 14), mg("멜리타", 14),
    (F("프렌치프레스", 14, 150, [94, 96], [240, 240], [], conflict="물의 양은 150g인데 나눠 붓는 양을 더하면 160g입니다."), "프렌치프레스 / 1인 1잔 기준 / 핸드드립용 보다 약간 굵은 입자의 원두를 준비한다. / 커피 양 : 14g / 총 물 양 : 뜨거운 (94~96℃)의 물 150g / 뜨거운 물을 40g을 넣고 막대나 긴 스푼으로 저어준다. / 처음 투입한 시점으로 부터 1분간 뜸을 들인다. / 남은 120g의 물을 한 번에 빠르게 부어준다. / 1분 후 막대나 긴 스푼으로 한 번 더 저어준다. / 1분 후 망으로 거른 뒤 잔에 따라 마신다. / 추출 소요 시간 약 4분"),
    (F("모카포트", 16, 80, None, None, [], note="원두는 16~18g 범위"), "모카포트 / 원두 16g~18g을 모카포트용으로 준비해 바스켓에 담고 스푼을 이용해 가볍게 눌러준다. / 모카포트 하단 용기에 80g 물을 담되 안전벨브를 넘지 않는다."),
    (S(18, [35, 40], [20, 30], None, "원두는 18~20g 범위"), "에스프레소 / 원두 18~20g을 커피를 에스프레소용으로 준비해 바스켓 안쪽 라인에 맞춰 커피를 담는다. / 탬핑 후 취향에 맞춰 20~30초 동안 35~40g의 에스프레소를 추출한다.")]

# 전광수커피: 상품 쪽에 붙은 '로스터의 추출 가이드' 그림. 볶음 정도마다 드리퍼와 온도가 다르고, 볶음 정도는 상품 이름에 적혀 있다
JK = "https://redbrown.img4.kr/MS_product/3395192/1780538117_913020.jpg"
def jeon(roast, tool, word, c, bloom, t, shot, dose, sec):
    lo = min(dose)
    return [(F(tool, 20, None, [c, c], [t, t], [], note=f"{bloom}초 뜸을 들이고 200ml를 추출한다"), f"핸드드립 DRIP BREWER GUIDE / {roast} / 드리퍼 {word} / 커피 20g / 온도 {c}℃ / 뜸 {bloom}초 / 추출 200ml {t}초"),
            (S(lo, [35, 40], sec, [88, 92], f"원두는 {dose[0]:g}~{dose[1]:g}g 범위"), f"에스프레소 ESPRESSO GUIDE / {roast} / 온도 88~92℃ / 도징(IN) {dose[0]:g}~{dose[1]:g}g / 추출량(OUT) 35~40g / 시간 {sec[0]}~{sec[1]}초 / 특징 {shot}")]
JEON = {"약배전": jeon("약배전", "하리오 드리퍼", "하리오", 92, 15, 85, "산미,향미 강조", (18, 19), [22, 25]), "중배전": jeon("중배전", "칼리타", "칼리타", 88, 25, 100, "밸런스 중심", (17.5, 18.5), [25, 28]),
        "강배전": jeon("강배전", "고노", "고노", 84, 35, 120, "다크초콜릿, 무거운바디감", (17, 18), [29, 33])}

# 유동커피: 상품 쪽에 붙은 '바리스타가 추천하는 추출 가이드' 그림. 하우스 블렌드와 브루잉 블렌드가 다르다
POURS = "뜸 40g / 1차 추출 : 30초간 뜸을 들인 후 100g의 물을 부어줍니다 / 2차 추출 : 1분 10초가 되었을 때 140g의 물을 부어줍니다 / "
YD_HOUSE = [(F(D, 18, 240, [93, 94], [120, 135], [(0, 40, B), (30, 140, P), (70, 280, P)], True, conflict="물의 양은 240g인데 나눠 붓는 양을 더하면 280g입니다.", note="원두는 18~20g 범위"), "핸드 드립용 추출 가이드 / 물 온도/양 93-94도, 240g / 도징량 18-20g / 추출시간 2분-2분15초 / " + POURS + "2분에서 2분15초 (물이 다 빠질 때) 드리퍼를 제거해 줍니다"),
            (S(20, [40, 40], [18, 21], [94, 94]), "에스프레소용 추출 가이드 / 물 온도 94도 / 도징량 20g / 추출량 40g / 추출시간 18-21초")]
YD_BREW = [(F(D, 19, 280, [88, 88], [150, 150], [(0, 40, B), (30, 140, P), (70, 280, P)], True, note="2분~2분 30초에 물이 다 빠지면 드리퍼를 치운다"), "추출 가이드 / 물 온도 88도 / 도징량 19g / 추출시간 2분 30초 / " + POURS + "2분에서 2분 30초 (물이 다 빠질 때) 후에 드리퍼를 제거해 줍니다")]

# 스타벅스: 스타벅스 앳홈 한국어 브루잉 가이드. 물 온도와 추출 시간은 적혀 있지 않다
SB = "https://www.starbucksathome.com/kr/brewing-guides/brewing-at-home/"
SLOW = "적은 물로 원두를 적시고 15~30초 기다린 뒤, 남은 물을 가늘게 나선형으로 붓는다"
STARBUCKS = [(F(D, 10, 180, None, None, [], grind="고운 분쇄", note=SLOW), "푸어오버 커피 만들기 / 물과 커피의 비율 10 g 고운 입자의 분쇄 원두 180 ml 물 1 인분 / 적은 양의 물을 원두에 부으세요. 원두가 다 젖으면 멈춰주세요. / 15~30초 정도 기다립니다. / 중앙에서 시작하여 연필처럼 얇은 물줄기를 바깥쪽으로 나선형으로 부어주세요. 남은 물을 전부 부어줍니다.", SB + "hot-pour-over"),
    (F(D + " (아이스)", 20, 180, None, None, [], grind="고운 분쇄", note=f"{ICE_NOTE}. {SLOW}"), "아이스 푸어오버 커피 만들기 / 물과 커피의 비율 20 g 고운 입자의 분쇄 원두 180 ml 물 1 인분 / 서버에 얼음을 넣어주세요. / 적은 양의 물을 원두에 부으세요. 원두가 다 젖으면 멈춰주세요. / 15~30초 정도 기다립니다. / 남은 물을 전부 부어줍니다.", SB + "iced-pour-over"),
    (F("케멕스", 45, 720, None, None, [], grind="중간 분쇄", note="적은 물로 원두를 적시고 30초 기다린다. 물의 3분의 2를 붓고 20초 쉰 뒤 나머지를 붓는다"), "케멕스로 커피 추출하기 / 물과 커피의 비율 45 g 중간 굵기의 분쇄 원두 720 ml 물 1 인분 / 원두가 부풀어 오르도록 30초간 기다려주세요. / ⅔ 의 물을 부으면 멈춰주세요. / 20초 동안 기다린 후에 나머지 물을 부어주세요.", SB + "chemex"),
    (F("프렌치프레스", 10, 180, [90, 96], [240, 240], [], grind="굵은 분쇄"), "커피 프레스로 추출하기 / 물과 커피의 비율 10 g 굵은 입자의 분쇄 원두 180 ml 물 1 인분 / 이상적인 온도는 90-96°C 사이입니다. / 커피를 4분 정도 우려내세요.", SB + "coffe-press")]

# 원두: (한글 이름, 영문 이름, 블렌드인가, 원산지, 가공, 맛). 원산지 뒤의 ' 외'는 일부만 적혀 있다는 뜻이다
MG_BEANS = {
    "과테말라-엘-인헤르또-버번-내추럴/255/": ("과테말라 엘 인헤르또 버번 내추럴", "Guatemala El Injerto Bourbon Natural", 0, "과테말라", "내추럴", "바닐라, 리치, 라임"),
    "코스타리카-산-이시드로-라브라도르-게이샤-워시드/252/": ("코스타리카 산 이시드로 라브라도르 게이샤 워시드", "Costa Rica San Isidro Labrador Geisha Washed", 0, "코스타리카", "워시드", "라벤더, 베리, 시트러스"),
    "과테말라-엘-인헤르또-게이샤-t2722-워시드/158/": ("과테말라 엘 인헤르또 게이샤 T2722 워시드", "Guatemala El Injerto Geisha T2722 Washed", 0, "과테말라", "워시드", "자스민, 무화과, 체리"),
    "과테말라-엘-인헤르또-에티에어룸-내추럴/157/": ("과테말라 엘 인헤르또 에티에어룸 내추럴", "Guatemala El Injerto Heirloom Natural", 0, "과테말라", "내추럴", "셰리 캐스크, 벌꿀, 허브"),
    "과테말라-엘-인헤르또-sl28-워시드/156/": ("과테말라 엘 인헤르또 SL28 워시드", "Guatemala El Injerto SL28 Washed", 0, "과테말라", "워시드", "블랙베리, 그린애플, 살구"),
    "154": ("과테말라 엘 인헤르또 파카마라 워시드", "Guatemala El Injerto Pacamara Washed", 0, "과테말라", "워시드", "망고, 초콜릿, 레드와인"), "153": ("과테말라 엘 인헤르또 파카마라 내추럴", "Guatemala El Injerto Pacamara Natural", 0, "과테말라", "내추럴", "플로럴, 푸룬, 스트로베리, 그레이프"),
    "코스타리카-코라손-데-헤수스-티피카-지오내추럴/244/": ("코스타리카 코라손 데 헤수스 티피카 지오내추럴", "Costa Rica Corazon de Jesus Typica GeoNatural", 0, "코스타리카", "내추럴", "레드와인, 베리, 초콜릿"),
    "160": ("엘살바도르 베르나르디나 내추럴", "El Salvador Bernardina Natural", 0, "엘살바도르", "내추럴", "람 치즈, 레드커런트, 바닐라, 장미"), "159": ("엘살바도르 베르나르디나 워시드", "El Salvador Bernardina Washed", 0, "엘살바도르", "워시드", "파인애플, 애플망고, 석류, 올리브"),
    "164": ("케냐 무랑가 티티 AA 워시드", "Kenya Muranga Thithi AA Washed", 0, "케냐", "워시드", "자몽, 체리, 시러피"), "165": ("에티오피아 구지 함벨라 벤티넨카 내추럴", "Ethiopia Guji Hambela Benti Nenka Natural", 0, "에티오피아", "내추럴", "라즈베리, 자두, 흑설탕, 밀크 초콜릿"),
    "163": ("디카페인 콜롬비아 수프리모 슈가케인 E.A.", None, 0, "콜롬비아", "디카페인", "만다린, 호박, 달고나"), "162": ("과테말라 엘 인헤르또 네이티보 블렌드", None, 1, "과테말라", "워시드", "다크 초콜릿, 아몬드, 오렌지"),
    "285": ("청라언덕, 꽃 필적에", "Flowers Bloom on Cheongna Hill", 1, "에티오피아", None, "복숭아, 자두, 감귤"), "282": ("모던 보이 다크", "Modern Boy Dark", 1, "과테말라", None, "흑설탕, 블루베리 잼, 카카오"),
    "261": ("에스프레소 프리미엄 블렌드", None, 1, "브라질, 코스타리카", None, "아몬드, 다크 초콜릿"), "262": ("에스프레소 블렌드 M", None, 1, "브라질, 온두라스", None, "카카오, 블랙베리, 카라멜"), "263": ("에스프레소 디카페인", None, 0, "콜롬비아", "디카페인", "만다린, 호박, 달고나"),
    "에스프레소-스페셜/167/": ("에스프레소 스페셜", "Espresso Special", 1, "과테말라, 엘살바도르, 브라질", None, "잘 익은 과일"), "272": ("데일리프라임", "Daily Prime", 1, "과테말라, 엘살바도르, 코스타리카", None, "브라운슈가, 밀크초콜릿")}
JK_BEANS = {  # 상품 번호: (볶음 정도, 안내 그림이 그 상품 쪽에도 붙어 있는가, …원두, 같은 원두를 파는 다른 상품)
    3392976: ("약배전", 1, "클래식커피 1996", "Classic Coffee 1996", 1, "에티오피아, 콜롬비아, 과테말라 외", None, "자스민, 시트러스, 땅콩, 캐러멜"), 3392978: ("중배전", 0, "클래식커피 실버", None, 1, "콜롬비아, 온두라스, 과테말라, 브라질", None, "캐러멜, 마시멜로우, 견과류"),
    3392977: ("강배전", 0, "클래식커피 골드", None, 1, "온두라스, 콜롬비아, 과테말라, 브라질", None, "다크초콜릿, 바닐라, 블랙페퍼, 토스트"), 3392960: ("중배전", 0, "데일리커피 콜롬비아 수프리모", None, 0, "콜롬비아", "워시드", "코코아, 크랜베리, 허브, 토스트"),
    3392957: ("중배전", 0, "데일리커피 과테말라 SHB", None, 0, "과테말라", "워시드", "밀크초콜릿, 캐러멜, 스모키"), 3392959: ("중배전", 0, "데일리커피 케냐", None, 0, "케냐", "워시드", "블랙커런트, 자몽, 브라운슈가, 밀크초콜릿"),
    3394976: ("중배전", 0, "데일리커피 코스타리카 따라주", None, 0, "코스타리카", "내추럴", "바닐라, 구운 견과류, 밀크 초콜릿"), 3394503: ("약배전", 0, "데일리커피 에티오피아 이가체프", None, 0, "에티오피아", "워시드", "자스민, 얼그레이, 시트러스"),
    3395233: ("중배전", 1, "딥너티", "Deep Nutty", 1, "브라질, 베트남 외", None, "구운 견과류, 다크 초콜릿, 캐러멜, 몰트"), 3394511: ("중배전", 1, "언더독", "Underdog", 1, "브라질, 인도 외", None, "토스트, 땅콩, 옥수수, 달고나"),
    3395199: ("중배전", 1, "올데이", "All Day", 1, "베트남, 브라질 외", None, "구운 곡물, 땅콩, 브라운 슈가, 밀크 초콜릿"), 3394518: ("강배전", 1, "장인의 숨결", "Master Artisan Blend", 1, "콜롬비아, 브라질, 과테말라, 에티오피아", None, "다크초콜릿, 흑설탕, 토스트, 스모키"),
    3395273: ("중배전", 1, "겨울잔애", None, 1, "콜롬비아, 브라질 외", None, "코코아, 마시멜로우, 아몬드"), 3395272: ("중배전", 1, "명동본색", "Myeongdong Blend", 1, "에티오피아, 브라질 외", None, "베리, 자두, 초콜릿, 견과류"),
    3395192: ("중배전", 1, "남산 262", "Namsan 262", 1, "콜롬비아, 코스타리카 외", None, "과일 젤리, 구운 견과류, 캐러멜, 토스트"), 3394560: ("중배전", 0, "오즈의 마술사", None, 1, "브라질, 케냐, 인도", None, "구운 곡물, 캐러멜, 브라운 슈가"),
    3394559: ("강배전", 0, "에스프레소 A", None, 1, "콜롬비아, 케냐, 과테말라, 브라질", None, "다크초콜릿, 흑설탕, 토스트, 스모키"), 3394521: ("강배전", 0, "케냐 키암부 AA", None, 0, "케냐", "워시드", "다크초콜릿, 흑설탕, 마멀레이드"),
    3394508: ("약배전", 0, "콜롬비아 디카페인", None, 0, "콜롬비아", "디카페인", "구운 사과, 건포도, 캔디, 단호박"), 3395302: ("약배전", 1, "케냐 키 AA", "Kenya Kirinyaga Kii AA", 0, "케냐", "워시드", "파인애플, 살구, 자몽, 무화과", 3395332),
    3395335: ("약배전", 1, "에티오피아 디카페인 타데 GG 내추럴", None, 0, "에티오피아", "내추럴, 디카페인", "오렌지, 레몬, 살구, 홍차"), 3394499: ("약배전", 1, "에티오피아 아리차 내추럴 G1", "Ethiopia Aricha Natural G1", 0, "에티오피아", "내추럴", "커피체리, 솜사탕, 살구, 자두", 3395333),
    3395309: ("약배전", 1, "에티오피아 첼첼레", None, 0, "에티오피아", "워시드", "자스민, 오렌지, 포도, 자두", 3395331), 3395255: ("약배전", 1, "우간다 마운트 엘곤 블랙허니 A", "Uganda Mt. Elgon Black Honey", 0, "우간다", "허니", "커피꽃, 레몬, 베리, 밀크 초콜릿", 3395289)}
YD_BEANS = {  # 꽃길 오름·노을 윤슬·남쪽 섬에는 숨비소리의 구성표가 그대로 붙어 있어 원산지를 옮기지 않는다
    1216: (YD_BREW, "브루잉 블렌드 남쪽 섬", None, 1, None, None, "열대 과일"), 1217: (YD_BREW, "브루잉 블렌드 꽃길 오름", None, 1, None, None, "아카시아, 꽃차"), 1215: (YD_BREW, "브루잉 블렌드 노을 윤슬", None, 1, None, None, "딸기"),
    1218: (YD_BREW, "브루잉 블렌드 숨비소리 디카페인", None, 1, "콜롬비아, 과테말라", "디카페인", "카카오, 견과류, 브라우니"),
    1204: (YD_HOUSE, "하우스 블렌드 총각맛", None, 1, "에티오피아", "내추럴, 워시드", "감귤, 오렌지", 1203, 1205), 1206: (YD_HOUSE, "하우스 블렌드 하르방맛", None, 1, "과테말라, 브라질, 인도", None, "", 1209, 1210), 1212: (YD_HOUSE, "하우스 블렌드 아저씨맛", None, 1, "인도, 브라질", None, "견과류", 1211, 1213)}
SITE, SHOP = "https://www.starbucksathome.com/kr/our-coffees/", "https://prod.danawa.com/info/?pcode="
SB_BEANS = {  # 산지가 '라틴 아메리카'로만 적힌 것은 비워 둔다
    SITE + "starbucks-house-blend-ground": ("하우스 블렌드", "House Blend", 1, None, None, "토피넛, 코코아"), SITE + "sbux-pike-place-roast-wholebean": ("파이크 플레이스 로스트", "Pike Place Roast", 1, None, None, "초콜릿, 구운 견과"),
    SITE + "sbux-breakfast-blend-wholebean": ("브렉퍼스트 블렌드", "Breakfast Blend", 1, None, None, "시트러스"), SITE + "starbucks-cafe-verona-ground": ("카페 베로나", "Caffè Verona", 1, None, None, "다크 코코아"),
    SITE + "sbux-espresso-roast-wholebean": ("에스프레소 로스트", "Espresso Roast", 1, None, None, "캐러멜"), SITE + "sbux-blonde-espresso-wholebean": ("블론드 에스프레소", "Blonde Espresso Roast", 1, None, None, ""),
    SITE + "starbucks-veranda-blend-ground": ("베란다 블렌드", "Veranda Blend", 1, None, None, "코코아"), SITE + "sbux-ice-coffee-blend-wholebean": ("아이스 커피 블렌드", "Iced Coffee Blend", 1, None, None, "캐러멜, 시트러스"),
    SITE + "starbucks-holiday-blend-ground": ("홀리데이 블렌드", "Holiday Blend", 1, "인도네시아 외", None, "허브, 메이플"), SITE + "sbux-single-org-col-ground": ("싱글 오리진 콜롬비아", "Single-Origin Colombia", 0, "콜롬비아", None, "견과류"),
    SHOP + "121729816": ("디카페인 하우스 블렌드", "Decaf House Blend", 1, None, "디카페인", ""), SHOP + "32587331": ("케냐", "Kenya", 0, "케냐", None, ""), SHOP + "74049365": ("프렌치 로스트", "French Roast", 1, None, None, ""), SHOP + "32617481": ("별다방 블렌드", None, 1, None, None, "")}


def main():
    out, taste = [], {}
    def add(ko_shop, en_shop, url, row, rs, also=(), channel="로스터 공식 사이트(상세 이미지)", source=None):
        ko, en, blend, origin, process, notes = row; got = []
        for r, ev, *at in rs:
            if not evidence_ok(r, ev): sys.exit(f"원문에 없는 숫자가 있습니다: {ko} {r} {ev}")
            at = at[0] if at else source; got.append(r | {"_common": True, "_ev": "[로스터 공통 안내] " + ev} | ({"source": {"label": "스타벅스 앳홈 브루잉 가이드" if at.startswith(SB) else f"{ko_shop} 공식 사이트(상세 이미지)", "url": at}} if at else {}))
        part = bool(origin and origin.endswith(" 외")); k = dict(roaster=ko_shop, roaster_ko=ko_shop, roaster_en=en_shop, name=ko, name_ko=ko, name_en=en, kind="블렌드" if blend else "싱글오리진", origin=origin.removesuffix(" 외") if origin else None, process=process, ended=False, url=url, also=list(also), channel=channel, recipes=got, checked=DAY)
        out.append(k | ({"unstated": u} if (u := [f for f in ("origin", "process") if not k[f]]) else {}) | ({"partial": ["origin"]} if part else {}))
        if notes: taste[f"{ko_shop}|{same(ko)}"] = tasted(notes.split(", "))
    for at, row in MG_BEANS.items(): add("커피명가", "Coffee Myungga", "https://myungga.com/product/" + (at if "/" in at else f"detail.html?product_no={at}"), row, MYUNGGA)
    for n, (roast, own, *row) in JK_BEANS.items(): at = "https://jeonscoffee.co.kr/shop/shopdetail.html?branduid={}".format; add("전광수커피", "Jeon's Coffee", at(n), row[:6], JEON[roast], map(at, row[6:]), source=None if own else JK)
    for n, (rs, *row) in YD_BEANS.items(): at = "https://youdongcoffeeshop.com/product/detail.html?product_no={}".format; add("유동커피", "Youdong Coffee", at(n), row[:6], rs, map(at, row[6:]))
    for u, row in SB_BEANS.items(): add("스타벅스", "Starbucks", u, row, STARBUCKS, channel="로스터 공식 사이트(공통 추출 안내)" if u.startswith(SITE) else "판매 페이지")
    (HERE / "korea_chains.json").write_text(json.dumps({"taste": taste, "new": out}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); return out, taste


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); P_, T_ = main()
    for p in P_: print(p["roaster"], p["name"], p["origin"], p["process"], T_.get(f"{p['roaster']}|{same(p['name'])}"), len(p["recipes"]))
