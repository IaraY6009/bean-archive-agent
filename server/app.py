"""웹 서버: 화면과 API를 한 포트에서 제공한다."""
import datetime, hashlib, json, mimetypes, os, re, secrets, time, unicodedata
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from . import advise, agent, look, vision
from .check import check
from .llm import connect, models
from .sale import nightly
from .tools import fresh_sale, index, names, now_on_sale, save_to_shelf, store, suggest as tools_suggest

WEB = Path(__file__).resolve().parent.parent / "web" / "dist"


mimetypes.add_type("application/vnd.android.package-archive", ".apk"); mimetypes.add_type("application/manifest+json", ".webmanifest")


@asynccontextmanager
async def life(app):
    index(); names(); store()
    if not os.environ.get("VERCEL"):   # PC에는 밤마다 불러 주는 것이 없으므로 켤 때 정리한다
        try: store().tidy(index().items)
        except Exception as e: print("정리하지 못함:", type(e).__name__, flush=True)
    fresh_sale(); yield


app = FastAPI(title="Bean Archive", lifespan=life)
# 발표자료처럼 다른 곳에 넣은 화면에서도 열리게 한다. 원두함은 코드를 아는 쪽만 열 수 있어 출처를 가리지 않는다. 코드를 담은 쿠키(/api/keep)는 이 주소에서 연 화면에만 오간다
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"])
SAFE = {h["key"]: h["value"] for h in json.loads((Path(__file__).resolve().parent.parent / "vercel.json").read_text(encoding="utf-8"))["headers"][0]["headers"]}

@app.middleware("http")
async def safe(request: Request, call_next):
    """배포본의 화면 파일은 Vercel이 바로 내주므로 같은 값을 vercel.json에 적고, PC도 그것을 읽어 쓴다."""
    r = await call_next(request); [r.headers.setdefault(k, v) for k, v in SAFE.items()]; return r


def who_is(r: Request):
    """번호를 틀린 횟수를 셀 주소. Vercel은 앞에 선 서버가 실제 주소를 x-real-ip에 넣어 준다."""
    return (os.environ.get("VERCEL") and r.headers.get("x-real-ip")) or (r.client.host if r.client else "")

def ai():
    """AI_DAILY를 적어 두면 하루에 그만큼만 AI를 쓰고, 넘으면 규칙으로 찾는다. 공개한 서버에서 키의 사용량을 지킨다."""
    most = int(os.environ.get("AI_DAILY") or 0); return None if most and store().asked() >= most else connect()

def need(code):
    code = store().code(code)
    if not store().has(code): raise HTTPException(404, "원두함 코드를 찾을 수 없습니다. 코드를 다시 확인해 주세요.")
    return code


@app.get("/api/status")
def status():
    """화면이 켜질 때 묻는다. 목록의 크기는 밝히지 않는다. beans는 업데이트하지 않은 앱이 "원두 …종에서"에 쓰는 자리라 숫자 대신 글자를 준다."""
    return {"ai": list(dict.fromkeys(m[0] for m in models())), "beans": "여러 "}

@app.get("/api/app")
def newest():
    """지금 받을 수 있는 화면과 앱의 버전. 열어 둔 화면과 설치한 앱이 자기 버전과 견주어 업데이트를 권한다. files는 앱이 받아 바꿀 화면 파일과 그 값이고, apk는 app/build.sh release가 넣는다."""
    try: web = re.search(r"/assets/(index-[\w-]+\.js)", (WEB / "index.html").read_text(encoding="utf-8"))
    except OSError: web = None
    try: apk = json.loads((WEB / "app" / "latest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError): apk = None
    files = {f.relative_to(WEB).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in [WEB / "index.html", WEB / "icon.svg", *WEB.glob("assets/*")] if f.is_file() and f.suffix != ".woff"}
    return {"web": web and web[1], "files": files, "apk": apk}

@app.get("/api/suggest")
def suggest(q: str):
    if len(q.strip()) < 2: return []
    fresh_sale()
    return tools_suggest(q[:80])

def listed(code): fresh_sale(); return [i | {"card": now_on_sale(i["card"])} for i in store().list(code)]

@app.get("/api/sale")
def check_sale(request: Request):
    """Vercel이 밤마다 부른다(vercel.json의 schedules). 판매 페이지를 다시 확인해 품절 여부를 고친다. 비밀값이 맞을 때만 움직인다."""
    key = os.environ.get("CRON_SECRET")
    if not key or not secrets.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {key}".encode()): raise HTTPException(401, "허용되지 않은 요청입니다.")
    try: kept = store().tidy(index().items)
    except Exception as e: kept = {"error": type(e).__name__}   # 정리가 안 돼도 판매 확인은 한다
    r = {"tidy": kept} | nightly(store(), index().items); print("품절 확인", r, flush=True); return r

@app.post("/api/shelf")
def new_shelf(request: Request):
    who = f"new:{who_is(request)}"
    if store().missed(who, 86400) >= 300: raise HTTPException(429, "원두함을 너무 많이 만들었습니다. 내일 다시 해 주세요.")   # 누가 되풀이해 만들어 DB를 채우지 못하게 한다
    store().miss(who); return {"code": store().new_shelf()}

# 사파리는 이레 동안 안 연 사이트가 스스로 적은 것을 지울 수 있다. 서버가 주는 쿠키는 남으므로 원두함 코드를 한 벌 맡겨 둔다. 스크립트가 쿠키를 읽지는 못한다
KEEP = "bean_code"
def ours(r: Request):
    if r.headers.get("sec-fetch-site", "same-origin") != "same-origin": raise HTTPException(403, "허용되지 않은 요청입니다.")

@app.post("/api/keep")
def keep(request: Request, response: Response, shelf: str = Form()):
    ours(request); response.set_cookie(KEEP, need(shelf), max_age=400 * 86400, path="/api/keep", httponly=True, samesite="strict", secure=request.url.scheme == "https" or bool(os.environ.get("VERCEL"))); return {"ok": True}

@app.get("/api/keep")
def kept(request: Request, response: Response):
    ours(request); response.headers["Cache-Control"] = "no-store"; c = request.cookies.get(KEEP); c = c and store().code(c); return {"code": c if c and store().has(c) else None}

@app.delete("/api/keep")
def forget(request: Request, response: Response): ours(request); response.delete_cookie(KEEP, path="/api/keep"); return {"ok": True}

@app.get("/api/shelf/{code}")
def shelf(code: str): return listed(need(code))

@app.get("/api/shelf/{code}/linked")
def is_linked(code: str): return {"linked": store().linked(need(code))}

@app.delete("/api/shelf/{code}/{item}")
def remove(code: str, item: int, bean: str = ""): return {"removed": store().remove(need(code), item, bean)}

@app.post("/api/shelf/{code}/{item}/brewed")
def brewed(code: str, item: int, ago: float = 0, dose: float = 0): store().brewed(need(code), item, min(max(ago, 0), 90 * 86400), dose if 0 < dose <= 200 else 0); return {"ok": True}

# 원두마다 사용자가 남기는 것. 화면이 기기에 적어 두었다가 보내므로 같은 요청이 두 번 와도 결과가 같다
def day(s: str) -> str | None:
    """YYYY-MM-DD이고 앞날이 아니면 그대로, 아니면 None. 한국이 세계 표준시보다 앞서므로 하루를 봐 준다."""
    try: d = datetime.date.fromisoformat(s) if len(s) == 10 else None
    except ValueError: d = None
    return s if d and datetime.date(2015, 1, 1) <= d <= datetime.date.today() + datetime.timedelta(1) else None

def mine_of(code, bean):
    if not store().owns(code := need(code), bean): raise HTTPException(404, "원두함에 없는 원두입니다.")
    return code

@app.post("/api/shelf/{code}/roasted")
def roasted(code: str, bean: str = Form(), on: str = Form("")):
    if on and not day(on): raise HTTPException(422, "로스팅 날짜를 다시 확인해 주세요. 앞날은 적을 수 없습니다.")
    store().roast(mine_of(code, bean), bean, on or None); return {"ok": True}

@app.post("/api/shelf/{code}/left")
def left(code: str, bean: str = Form(), g: float | None = Form(None, ge=0, le=5000)): store().left(mine_of(code, bean), bean, g); return {"ok": True}

@app.post("/api/shelf/{code}/taste")
def taste(code: str, bean: str = Form(), at: int = Form(gt=0, lt=2**53), word: Literal["good", "sour", "bitter", ""] = Form(""), tool: str = Form("", max_length=120)):
    store().taste(mine_of(code, bean), bean, at, word, tool); return {"ok": True}

@app.post("/api/shelf/{code}/jot")
def jot(code: str, bean: str = Form(), recipe: str = Form(min_length=1, max_length=300), words: str = Form("", max_length=2000)):
    if not store().jot(mine_of(code, bean), bean, recipe, words.replace("\r\n", "\n").strip()): raise HTTPException(422, "이 원두에는 메모를 더 적을 수 없습니다.")
    return {"ok": True}

Num = Annotated[float, Field(gt=0, le=2000)]
class Seen(BaseModel):
    """사진에서 본 것(server/look.py). 사진은 남기지 않는다."""
    dust: Literal["many", "few"] | None = None; surface: Literal["mud", "grain"] | None = None; shape: Literal["flat", "crater", "slope"] | None = None; wall: Literal["much", "little"] | None = None; water: Literal["yes"] | None = None
class Log(BaseModel):
    """한 번 내린 기록. s는 사람이 끝낸 때까지 잰 시간이고, 재지 못했으면 없다. clicks는 그때 레시피의 코만단테 클릭이다."""
    tool: str = Field(max_length=120); s: int | None = Field(None, ge=1, le=3600); flow: Literal["fast", "ok", "slow"] | None = None; clicks: tuple[Num, Num] | None = None; grinder: str | None = Field(None, max_length=60); look: Seen | None = None

@app.post("/api/shelf/{code}/log")
def logged(code: str, bean: str = Form(), at: int = Form(gt=0, lt=2**53), data: str = Form(max_length=2000)):
    try: d = Log.model_validate_json(data).model_dump(exclude_none=True)
    except ValidationError: raise HTTPException(422, "추출 기록을 읽지 못했습니다.")
    store().logged(mine_of(code, bean), bean, at, d); return {"ok": True}

@app.post("/api/look")
async def looked(shelf: str = Form(), image: UploadFile = File()):
    """간 원두나 다 내린 뒤의 가루 사진에서 보이는 것을 읽는다. 무엇을 바꿀지는 화면(web/src/coach.ts)이 정한다. 사진은 저장하지 않는다."""
    code, t0 = need(shelf), time.time()
    try: data = vision.clean(await image.read(vision.MAX_BYTES + 1))
    except ValueError as e: raise HTTPException(400, str(e))
    model = ai()
    if not model: raise HTTPException(503, "지금은 사진을 볼 수 없습니다. 잠시 뒤 다시 해 주세요.")
    try: r, used = await look.look(model, data)
    except Exception as e: print("가루 사진:", type(e).__name__, flush=True); raise HTTPException(503, "지금은 사진을 볼 수 없습니다. 잠시 뒤 다시 해 주세요.")
    store().log(shelf=code, brain=model.brain, kind="가루", result=r["kind"], ms=int((time.time() - t0) * 1000), tools=1, tokens_in=used[0], tokens_out=used[1], steps=[]); return r

class Pour(BaseModel): t: int | None = Field(None, ge=0, le=3600); to_g: Num; label: str = Field(max_length=200)
class Source(BaseModel): label: str = Field(max_length=200); url: str = Field(max_length=400)
class Mine(BaseModel):
    """로스터의 추출법을 사용자가 고친 것. base는 어느 추출법을 고쳤는지, at은 고친 시각이다."""
    base: str = Field(min_length=1, max_length=200); at: int = Field(gt=0, lt=2**53); own: Literal[True] = True
    method: Literal["filter", "espresso"]; tool: str = Field(max_length=120); style: str | None = Field(None, max_length=60)
    dose_g: Num | None = None; water_g: Num | None = None; yield_g: tuple[Num, Num] | None = None; temp_c: tuple[Num, Num] | None = None; time_s: tuple[Num, Num] | None = None
    grind: str | None = Field(None, max_length=120); ratio: str | None = Field(None, max_length=40); note: str | None = Field(None, max_length=600); steps: list[Pour] = Field([], max_length=20)
    source: Source | None = None; why: str | None = Field(None, max_length=400)   # 추천받은 레시피의 출처와 고른 까닭. 사용자가 숫자를 고치면 why는 없다
    clicks: tuple[Num, Num] | None = None; did: list[Annotated[str, Field(max_length=30)]] | None = Field(None, max_length=12)   # 코만단테 클릭으로 본 분쇄도와, 지금까지 맞춰 온 것(data/tuning.json의 id). 다음 조절이 여기서 이어진다

@app.post("/api/shelf/{code}/mine")
def mine(code: str, bean: str = Form(), recipes: str = Form(max_length=60_000)):
    """이 원두의 나만의 레시피 전부. 로스터의 추출법과 같은 검산을 거친 것만 둔다."""
    code = mine_of(code, bean)
    try: rs = TypeAdapter(Annotated[list[Mine], Field(max_length=12)]).validate_json(recipes)
    except ValidationError: raise HTTPException(422, "레시피의 숫자를 읽지 못했습니다.")
    out, known = [], {m["url"] for m in advise.methods()}
    for r in (r.model_dump() for r in rs):
        if not r["source"] or r["source"]["url"] not in known: r["source"] = None   # 자료에 없는 주소는 남기지 않는다
        r = {k: v for k, v in r.items() if v is not None or k not in ("source", "why", "clicks", "did")}
        c = check(r)
        if not c["ok"]: raise HTTPException(422, c["problems"][0])
        out.append(r | {"mode": c["mode"], "scope": "bean", "shared_by": 1, "evidence": ""})
    store().own(code, bean, out); return {"recipes": out}

# 웹과 앱 연결: 한 기기에 나온 6자리 번호를 다른 기기에 넣으면 두 원두함이 하나가 된다
LIFE = 600   # 번호를 쓸 수 있는 시간(초)

@app.post("/api/advise")
async def advised(shelf: str = Form(), bean: str = Form("", max_length=60), name: str = Form("", max_length=80), gear: str = Form(max_length=2000), skip: str = Form("[]", max_length=4000), dose: float | None = Form(None, ge=5, le=60), before: str = Form("", max_length=8000), lang: str = Form("ko", max_length=5)):
    """내 장비로 이 원두를 내리는 레시피 하나를 추천한다. 목록에 없는 원두(name)는 추천한 레시피와 함께 원두함에 담는다."""
    code, t0 = need(shelf), time.time(); ids = TypeAdapter(Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=60)])
    try: tools, seen = ids.validate_json(gear), ids.validate_json(skip)
    except ValidationError: raise HTTPException(422, "장비를 읽지 못했습니다.")
    try: b = vision.BagReading.model_validate_json(before) if before else None
    except ValidationError: b = None
    item = next((i for i in listed(code) if i["card"]["id"] == bean), None) if bean else None
    new = names().by_id.get(bean) if not item else None   # 이름만 아는 원두. 로스터와 산지를 넣어 담는다
    if bean and not item and not new: raise HTTPException(404, "원두함에 없는 원두입니다.")
    title = " ".join((name or b and " ".join(filter(None, (b.roaster_ko or b.roaster, b.product_ko or b.product))) or "이름을 모르는 원두").split())[:60]
    card = item["card"] if item else {"id": "my-" + hashlib.sha1(title.encode()).hexdigest()[:10], "tier": "bag", "bean": {"roaster": "", "roaster_ko": "", "country": None, "name": title, "name_ko": title, "kind": None, "origin": None, "process": (b.process or "")[:40] or None if b else None, "notes": None, "ended": False}, "source": {"url": None, "label": "직접 넣은 원두", "checked": datetime.date.today().isoformat()}, "recipes": [], "refs": []}
    if new: card |= {"id": new["id"], "bean": {k: new[k] for k in ("roaster", "roaster_ko", "country", "name", "name_ko", "kind", "origin", "process", "notes")} | {"ended": False}, "source": {"url": None if new["ended"] else new["url"], "label": "판매 페이지", "checked": new["checked"]}}
    model = ai(); r = await advise.advise(model, card, tools, item["tastes"] if item else [], seen, dose, item and item["roasted"], en=lang == "en")
    if not r: raise HTTPException(404, "이 장비로 더 추천할 레시피가 없습니다.")
    used = r.pop("tokens"); store().log(shelf=code, brain=model.brain if used[0] else "rules", kind="추천", result=r["recipe"]["id"], ms=int((time.time() - t0) * 1000), tools=1, tokens_in=used[0], tokens_out=used[1], steps=[])
    if item: return r
    s = save_to_shelf(code, card | {"recipes": [r["recipe"] | {"scope": "roaster", "shared_by": 1, "evidence": "", "why": r["why"]}]})
    if not s.get("saved"): raise HTTPException(400, s.get("error") or "저장하지 못했습니다.")
    return r | {"item": s["item"], "existing": s["existing"]}

@app.post("/api/tune")
async def tuned(shelf: str = Form(), bean: str = Form(max_length=60), recipe: str = Form(max_length=8000), can: str = Form("[]", max_length=1000), tool: str = Form("", max_length=40), grinder: str = Form("", max_length=60), dose: float | None = Form(None, ge=5, le=60)):
    """보고 있는 레시피를 내 장비와 지난 맛에 맞춰 어떻게 바꿀지 고른다. 숫자는 화면이 자료대로 바꾸고, 저장은 사용자가 보고 나서 한다."""
    code, t0 = need(shelf), time.time()
    try: r, ids = Mine.model_validate_json(recipe).model_dump(), TypeAdapter(Annotated[list[Annotated[str, Field(max_length=30)]], Field(max_length=20)]).validate_json(can)
    except ValidationError: raise HTTPException(422, "레시피의 숫자를 읽지 못했습니다.")
    if tool and tool not in advise.gear(): raise HTTPException(422, "장비를 읽지 못했습니다.")
    item = next((i for i in listed(code) if i["card"]["id"] == bean), None)
    if not item: raise HTTPException(404, "원두함에 없는 원두입니다.")
    model = ai(); x = await advise.tune(model, item["card"], r, ids, tool or None, item["tastes"], dose, item["roasted"], grinder or None, r["did"] or [])
    used = x.pop("tokens"); store().log(shelf=code, brain=model.brain if used[0] else "rules", kind="조절", result=",".join([*([x["way"]["id"]] if x["way"] else []), *x["moves"]])[:200], ms=int((time.time() - t0) * 1000), tools=1, tokens_in=used[0], tokens_out=used[1], steps=[])
    return x

@app.post("/api/link")
def link(shelf: str = Form()): pin, left = store().new_pin(need(shelf), LIFE); return {"pin": pin, "seconds": left}

class Kit(BaseModel):
    """새 폰으로 원두함과 함께 옮기는 것. 기기에만 적어 두던 장비와 설정이다."""
    grinder: str | None = Field(None, max_length=100)
    tools: list[Annotated[str, Field(max_length=40)]] = Field([], max_length=100)
    last: dict[Annotated[str, Field(max_length=40)], Annotated[str, Field(max_length=120)]] = Field({}, max_length=2000)
    voice: Literal["on", "off"] | None = None
    dose: float | None = Field(None, ge=5, le=60)
    basket: float | None = Field(None, ge=5, le=60)
    paper: str | None = Field(None, max_length=20)

def packed(kit):
    try: return Kit.model_validate_json(kit).model_dump_json()
    except ValidationError: raise HTTPException(422, "장비와 설정을 읽지 못했습니다.")

@app.post("/api/move")
def move(shelf: str = Form(), kit: str = Form(max_length=100_000)):
    """기기 연결과 같은 번호를 주되, 번호를 넣은 새 폰이 장비와 설정도 받아 간다."""
    pin, left = store().new_pin(need(shelf), LIFE, packed(kit)); return {"pin": pin, "seconds": left}

@app.post("/api/moved")
def moved(pin: str = Form(), shelf: str = Form()):
    """옛 폰이 원두함을 지우고 떠난다. 원두는 그대로이고, 새 폰에 '연결됨'이 남지 않게만 한다."""
    p, k = store().pin(pin), store().kit(pin)
    if not p or not k or not p["used"] or store().code(p["code"]) != need(shelf): raise HTTPException(404, "맞는 번호가 없습니다.")
    if k["old"]: store().moved(k["old"])
    return {"ok": True}

@app.get("/api/link/{pin}")
def linked(pin: str): p = store().pin(pin); return {"used": bool(p and p["used"])}

# 폰을 잃어버렸을 때: 미리 정해 둔 아이디와 비밀번호로 되찾는다. 이메일이나 전화번호는 받지 않는다
def tidy(who): return " ".join(unicodedata.normalize("NFKC", who).split()).casefold()

def got(to, mine=None):
    """되찾은 원두함. 아이디나 보안 코드로 되찾으면(mine) 장비와 설정도 주고, 옛 기기는 없는 것으로 보아 '연결됨'에서 뺀다."""
    out = {"code": to, "items": listed(to)}
    if mine:
        if mine != to: store().moved(mine)
        if k := store().gear(to): out["kit"] = k
    return out

@app.post("/api/shelf/{code}/kit")
def keep_kit(code: str, kit: str = Form(max_length=100_000)): store().keep_gear(need(code), packed(kit)); return {"ok": True}

@app.get("/api/shelf/{code}/guard")
def guarded(code: str): return {"who": store().guarded(need(code))}

@app.post("/api/guard")
def guard(shelf: str = Form(), who: str = Form(max_length=200), word: str = Form(max_length=200)):
    code, who = need(shelf), tidy(who)
    if not 2 <= len(who) <= 30: raise HTTPException(422, "아이디는 2자에서 30자 사이로 정해 주세요.")
    if len(word) < 4: raise HTTPException(422, "비밀번호는 4자 이상으로 정해 주세요.")
    if tidy(word) == who: raise HTTPException(422, "비밀번호를 아이디와 다르게 정해 주세요.")
    if not store().guard(code, who, word): raise HTTPException(409, "이미 쓰고 있는 아이디입니다. 다른 아이디로 정해 주세요.")
    return {"who": who}

@app.post("/api/recover")
def recover(request: Request, shelf: str = Form(), who: str = Form(max_length=200), word: str = Form(max_length=200)):
    mine, who, at = need(shelf), tidy(who), who_is(request)
    if store().missed(at, LIFE) >= 10: raise HTTPException(429, "여러 번 틀렸습니다. 10분 뒤에 다시 해 주세요.")
    if store().missed(f"id:{who}", 86400) >= 20: raise HTTPException(429, "이 아이디로 너무 많이 틀렸습니다. 내일 다시 하거나 보안 코드로 되찾아 주세요.")
    to = store().recover(who, word)
    if not to: store().miss(at); store().miss(f"id:{who}"); raise HTTPException(404, "아이디나 비밀번호가 맞지 않습니다.")
    return got(store().join(to, mine), mine)

@app.post("/api/report")
def report(request: Request, shelf: str = Form(), bean: str = Form(max_length=80), kind: Literal["recipe", "bean", "sale", "link", "etc"] = Form(), recipe: str = Form("", max_length=300), words: str = Form("", max_length=500)):
    """틀린 정보 알리기. 원두와 알린 내용만 적고, 누가 보냈는지는 적지 않는다. 읽는 법은 docs/release.md에 있다."""
    need(shelf); who = f"report:{who_is(request)}"
    if bean not in index().by_id and bean not in names().by_id: raise HTTPException(404, "목록에 없는 원두입니다.")
    if store().missed(who, LIFE) >= 10: raise HTTPException(429, "잠시 뒤에 다시 보내 주세요.")
    store().miss(who); store().report(bean, recipe, kind, words.replace("\r\n", "\n").strip()); return {"ok": True}

@app.post("/api/join")
def join(request: Request, key: str = Form(), shelf: str = Form()):
    mine, who = need(shelf), who_is(request)
    if store().missed(who, LIFE) >= 10: raise HTTPException(429, "번호를 여러 번 틀렸습니다. 10분 뒤에 다시 해 주세요.")
    k = re.sub(r"[^A-Z0-9]", "", key.upper()); six = len(k) == 6
    if six: p = store().pin(k); to = p["code"] if p and p["ends"] > time.time() and not p["used"] else None
    else: to = store().code("-".join(k[i:i + 4] for i in range(0, len(k), 4)))
    if to and store().has(store().code(to)):
        kit, same = store().kit(k) if six else None, store().code(to) == mine
        if same and not kit: raise HTTPException(400, "이미 같은 원두함을 쓰고 있습니다. 번호는 다른 기기에 넣어 주세요.")
        if not six or store().use_pin(k):
            if kit and not same and not store().linked(mine): store().moving(k, mine)
            if not same: store().drop_pins(mine)   # 합쳐지면 이쪽 기기에 떠 있던 번호는 더 쓰지 못한다
            to = store().join(to, mine); return got(to, None if six else mine) | ({"kit": json.loads(kit["data"])} if kit else {})
    store().miss(who); raise HTTPException(404, "맞는 번호가 없습니다. 다른 기기에 지금 나온 번호를 넣어 주세요." if six else "맞는 보안 코드가 없습니다. 코드를 다시 확인해 주세요.")

@app.post("/api/find")
async def find(shelf: str = Form(), text: str = Form(""), asked_back: bool = Form(False), chosen: str = Form(""), roasted: str = Form(""), before: str = Form("", max_length=8000), image: UploadFile | None = File(None)):
    shelf, data = need(shelf), None
    if image:
        try: data = vision.clean(await image.read(vision.MAX_BYTES + 1))
        except ValueError as e: raise HTTPException(400, str(e))
    if not (data or text.strip() or chosen): raise HTTPException(400, "원두 이름을 입력하거나 봉투 사진을 올려 주세요.")
    try: other = vision.BagReading.model_validate_json(before) if before else None   # 앞서 찍은 사진에서 읽은 것
    except ValidationError: other = None
    fresh_sale()
    async def stream():
        async for e in agent.find(shelf, text.strip()[:120], data, asked_back, chosen or None, ai(), day(roasted), other): yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


if WEB.exists():
    app.frontend("/", directory=WEB)   # Vercel은 빌드할 때 이 폴더를 CDN에 올려, 서버가 잠들어 있어도 화면이 바로 뜬다
