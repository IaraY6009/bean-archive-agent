"""에이전트 시험. 실제 AI 대신 같은 주소 형식과 응답 형식을 쓰는 가짜 서버로 요청과 방어를 확인한다."""
import asyncio, io, json, os, threading, time
import pytest, uvicorn
from PIL import Image
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from server import agent, llm
from server.llm import connect
from server.tools import index, names, store

SEEN, SCRIPT = [], []

async def chat(req):
    b = await req.json(); SEEN.append({"path": req.url.path, "key": req.headers.get("api-key") or req.headers.get("authorization"), "body": b}); x = SCRIPT.pop(0) if SCRIPT else 500
    if isinstance(x, int): return JSONResponse({"error": {"message": "fail"}}, x)
    if "slow" in x: await asyncio.sleep(x["slow"]); x = x.get("then", {})   # then이 없으면 기다리던 쪽은 이미 끊었다
    m = {"role": "assistant", "content": None}
    if x.get("tool") == "search_bean": x = x | {"args": {"roaster": ""} | x["args"]}   # strict 형식의 모델은 빈칸도 빠짐없이 보낸다
    if "tool" in x: m["tool_calls"] = [{"id": f"c{len(SEEN)}", "type": "function", **({"extra_content": {"google": {"thought_signature": "sig"}}} if "gemini" in b["model"] else {}), "function": {"name": x["tool"], "arguments": json.dumps(x["args"])}}]
    else: m["content"] = json.dumps(x, ensure_ascii=False)
    return JSONResponse({"id": "1", "object": "chat.completion", "created": 1, "model": "gpt-4o", "choices": [{"index": 0, "finish_reason": "tool_calls" if "tool" in x else "stop", "message": m}], "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}})

def serve(app, port):
    s = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error")); t = threading.Thread(target=s.run, daemon=True); t.start()
    while not s.started:
        assert t.is_alive(), f"{port} 포트를 열지 못했습니다"
        time.sleep(0.05)

@pytest.fixture(scope="module", autouse=True)
def servers():
    serve(Starlette(routes=[Route("/openai/deployments/{d}/chat/completions", chat, methods=["POST"]), Route("/gemini/chat/completions", chat, methods=["POST"]), Route("/gpt/chat/completions", chat, methods=["POST"])]), int(os.environ["FAKE_AZURE_PORT"])); index()

@pytest.fixture
def model(monkeypatch):
    for k, v in {"ENDPOINT": f"http://127.0.0.1:{os.environ['FAKE_AZURE_PORT']}", "API_KEY": "test-key", "DEPLOYMENT": "gpt-4o"}.items(): monkeypatch.setenv(f"AZURE_OPENAI_{k}", v)
    SEEN.clear(); SCRIPT.clear(); return connect()

@pytest.fixture
def both(model, monkeypatch):
    """Gemini와 Azure 키가 모두 있을 때."""
    monkeypatch.setenv("GEMINI_API_KEY", "g-key"); monkeypatch.setattr(llm, "GEMINI_URL", f"http://127.0.0.1:{os.environ['FAKE_AZURE_PORT']}/gemini/"); return connect()

def used(): return [s["body"]["model"] for s in SEEN]

def go(model=None, **k):
    code = store().new_shelf()
    async def run(): return [e async for e in agent.find(code, model=model, **k)]
    e = asyncio.run(run()); return e[-1], [x.get("tool") for x in e[:-1]], code

def pid(name): return next(p["id"] for p in index().items if p["name_ko"] == name)

def done(action, product_id=None): return {"action": action, "product_id": product_id, "reason": "이유"}
def photo(): b = io.BytesIO(); Image.new("RGB", (80, 80), "white").save(b, "JPEG"); return b.getvalue()

def test_no_key_means_rules(): assert connect() is None

def test_rules_save(): r, t, c = go(text="필로코페아 스모"); assert r["type"] == "saved" and t == ["search_bean", "get_recipe", "check_recipe", "save_to_shelf"] and len(store().list(c)) == 1
def test_rules_none_has_references(): r, _, c = go(text="스타벅스 에티오피아 시다모 워시드"); assert r["type"] == "none" and r["refs"] and not store().list(c)
def test_choice_is_saved(): r, _, _ = go(chosen=pid("파나마 아부 게이샤 필터")); assert r["type"] == "saved"
def test_blank_photo_asks_back(): r, _, _ = go(image=photo()); assert r["type"] == "back"

# 그대로는 못 찾는 이름과, AI가 고쳐 쓴 검색어
Q, FIX = "클랫 커피 미스틀토 에스프레소", {"tool": "search_bean", "args": {"query": "미슬토 에스프레소", "roaster": "클래치 커피"}}
READ = {"roaster": "CENTER COFFEE", "roaster_ko": "센터 커피", "product": "Ecuador Hacienda Pillcocaja Ethiope Washed", "product_ko": "에콰도르 하시엔다 필코카하 에티오페 워시드", "process": "Washed", "recipe_on_bag": None, "several_bags": False, "raw": "CENTER COFFEE"}
found = lambda r: r["type"] == "choose" and r["candidates"][0]["id"] == pid("미슬토 에스프레소")

def test_no_ai_call_when_the_name_is_found(model):
    """대부분의 이름은 코드가 바로 찾으므로 AI 사용량을 쓰지 않는다. 추출법을 모으지 못한 브랜드도 묻지 않는다."""
    for q, kind in (("필로코페아 스모", "saved"), ("파나마 게이샤", "choose"), ("스타벅스 에티오피아 시다모 워시드", "none")): r, _, _ = go(connect(), text=q); assert r["type"] == kind and r["brain"] == "rules" and not SEEN

def test_ai_fixes_the_name(model):
    SCRIPT[:] = [FIX, done("choose")]; r, t, _ = go(model, text=Q); b = SEEN[0]
    assert found(r) and r["brain"] == "azure", (r, t)
    assert b["key"] == "test-key" and b["path"].endswith("/gpt-4o/chat/completions") and {x["function"]["name"] for x in b["body"]["tools"]} == {"search_bean"}
    assert b["body"]["response_format"]["json_schema"]["strict"] is True and store().db.execute("select tokens_in from run order by id desc").fetchone()["tokens_in"] == 200
    assert '"default"' not in json.dumps([b["body"]["response_format"], b["body"]["tools"]]) and b["body"]["tools"][0]["function"]["strict"]   # strict 형식은 기본값을 허용하지 않는다
    a, g = SEEN[1]["body"]["messages"][-2:]; assert a["tool_calls"][0]["id"] == g["tool_call_id"] and json.loads(g["content"])["candidates"]   # 도구 결과가 다음 질문에 실린다

def test_ai_cannot_offer_beans_it_did_not_find(model): SCRIPT[:] = [done("choose")]; r, _, _ = go(model, text=Q); assert r["type"] == "none"

def test_found_beans_survive_a_later_empty_search(model):
    """맞는 후보를 찾은 뒤 한 번 더 찾아 빈손이어도, 고르게 하겠다고 하면 앞에서 찾은 후보를 보여 준다."""
    miss = {"tool": "search_bean", "args": {"query": "쿠옵 지직스"}}
    for end in (done("choose"), done("save", pid("미슬토 에스프레소"))): SCRIPT[:] = [FIX, miss, end]; r, _, c = go(connect(), text=Q); assert found(r) and not store().list(c)

def test_recipe_on_a_bag_keeps_a_clean_name(model):
    bag = READ | {"roaster": "Zzyzx", "roaster_ko": "지직스", "product": "Qwopp Blend", "product_ko": "쿠옵 블렌드", "process": None, "recipe_on_bag": {"method": "filter", "dose_g": 20, "water_g": 300, "yield_g": None, "temp_c": [93, 93], "time_s": [150, 150]}}
    SCRIPT[:] = [bag, done("none")]; r, _, _ = go(model, image=photo()); assert r["type"] == "saved" and r["card"]["bean"]["name_ko"] == "지직스 쿠옵 블렌드"

def test_model_cannot_save_by_itself(model):
    """AI가 이름을 바꿔 찾은 원두, 후보 중 마음대로 고른 원두, 지어낸 id는 저장하지 않고 사용자가 고르게 한다."""
    for bad in (pid("미슬토 에스프레소"), pid("파나마 아부 게이샤 필터"), "made-up"):
        SCRIPT[:] = [FIX, done("save", bad)]; r, t, c = go(connect(), text=Q); assert found(r) and "guard" in t and not store().list(c)

def test_model_failure_keeps_the_answer(model): SCRIPT[:] = [500]; r, t, _ = go(model, text=Q); assert r["type"] == "none" and r["brain"] == "rules" and "fallback" in t

def test_model_failure_after_finding_offers_what_was_found(model): SCRIPT[:] = [FIX, 500]; r, t, _ = go(model, text=Q); assert found(r) and "fallback" in t

def test_tool_limit(model):
    SCRIPT[:] = [{"tool": "search_bean", "args": {"query": f"없는 원두 {i}"}} for i in range(30)]; r, t, _ = go(model, text="없는 원두"); assert r["tools"] <= 8 and r["type"] == "none" and len(SEEN) == agent.MAX_SEARCHES + 1 and SEEN[-1]["body"]["tool_choice"] == "none"

def test_photo_reading_schema(model):
    SCRIPT[:] = [READ]; r, _, _ = go(model, image=photo()); f = SEEN[0]["body"]
    assert r["type"] == "saved" and r["card"]["id"] == pid("에콰도르 하시엔다 필코카하 에티오페 워시드") and r["brain"] == "azure" and len(SEEN) == 1
    assert f["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,") and f["response_format"]["json_schema"]["strict"]
    s = json.dumps(f["response_format"]); assert '"default"' not in s   # strict 형식은 기본값을 허용하지 않는다

def test_photo_without_a_name_asks_for_the_other_side(model):
    none = READ | {"roaster": None, "roaster_ko": None, "product": None, "product_ko": None, "process": None, "raw": "SINGLE ORIGIN"}
    SCRIPT[:] = [none]; r, _, _ = go(model, image=photo()); assert r["type"] == "back" and len(SEEN) == 1
    SCRIPT[:] = [none]; r, _, _ = go(connect(), image=photo(), asked_back=True); assert r["type"] == "none" and len(SEEN) == 2

def test_photo_of_an_unknown_bean(model):
    """이름을 읽었는데 목록에 없으면 '이름이 없다'고 말하지 않는다."""
    SCRIPT[:] = [READ | {"roaster": "Zzyzx", "roaster_ko": "지직스", "product": "Qwopp", "product_ko": "쿠옵"}, done("none")]; r, _, _ = go(model, image=photo()); assert r["type"] == "none" and len(SEEN) == 2

FIRST = llm.GEMINI_MODELS.split(",")

def test_gemini_first(both):
    SCRIPT[:] = [FIX, done("choose")]; r, _, _ = go(both, text=Q); assert found(r) and r["brain"] == "gemini" and used() == [FIRST[0]] * 2 and SEEN[0]["key"] == "Bearer g-key"
    assert SEEN[1]["body"]["messages"][2]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "sig"   # 서명을 돌려주지 않으면 Gemini가 거절한다

def test_azure_takes_over_when_gemini_runs_out(both):
    """도중에 Gemini 무료 사용량이 끝나면 Azure가 이어받고, 그 요청에서는 Gemini를 다시 부르지 않는다."""
    SCRIPT[:] = [{"tool": "search_bean", "args": {"query": "미스틀토"}}, 429, 503, FIX, done("choose")]
    r, t, _ = go(both, text=Q); assert found(r) and r["brain"] == "azure" and "fallback" not in t
    assert used() == [FIRST[0], *FIRST, "gpt-4o", "gpt-4o"] and "extra_content" not in json.dumps(SEEN[3]["body"])

def test_all_ai_down_reads_the_photo_on_this_pc(both, monkeypatch):
    """바빠서 실패한 모델에만 한 번 더 묻고(429는 다시 묻지 않는다), 그래도 안 되면 PC에서 읽는다."""
    monkeypatch.setattr(llm, "AGAIN", 0); SCRIPT[:] = [429, 503, 500]; r, _, _ = go(both, image=photo()); assert r["type"] == "back" and r["brain"] == "rules" and len(SEEN) == 5 and used().count(used()[0]) == 1

def test_busy_ai_is_asked_once_more(both, monkeypatch): monkeypatch.setattr(llm, "AGAIN", 0); SCRIPT[:] = [503, 503, 503, READ]; r, _, _ = go(both, image=photo()); assert r["type"] == "saved" and len(SEEN) == 4

def test_late_answer_is_still_used(both, monkeypatch):
    """늦는다고 끊지 않는다. 먼저 물은 모델이 늦게라도 읽어 내면 그 답을 쓴다."""
    monkeypatch.setattr(llm, "ONE", 0.2); SCRIPT[:] = [{"slow": 0.7, "then": READ}, {"slow": 5}, {"slow": 5}]; r, _, _ = go(connect(), image=photo()); assert r["type"] == "saved" and r["brain"] == "gemini" and r["ms"] < 3000

BARE = READ | {"roaster": "FRITZ COFFEE COMPANY", "roaster_ko": "프릳츠", "product": "Old Dog", "product_ko": "올드독", "process": None, "raw": "FRITZ OLD DOG 올드독"}
def nid(ro, n): return next(p["id"] for p in names().items if (p["roaster_ko"], p["name_ko"]) == (ro, n))

def test_photo_of_a_bean_without_a_recipe(model):
    """추출법을 공개하지 않은 국내 원두도 무엇인지 알려 준다. 추출법이 있는 것처럼 저장하지 않는다."""
    SCRIPT[:] = [BARE]; r, _, c = go(model, image=photo()); assert r["type"] == "none" and r["bean"]["id"] == nid("프릳츠", "올드독") and r["bean"]["bare"] and not store().list(c)

def test_name_of_a_bean_without_a_recipe():
    r, _, _ = go(text="프릳츠 올드독"); assert r["type"] == "none" and r["bean"]["name_ko"] == "올드독"
    r, _, _ = go(chosen=nid("1kg커피", "케냐 AA TOP")); assert r["type"] == "none" and r["bean"]["origin"] == "케냐" and r["refs"]

def test_recipe_on_the_bag_wins_for_a_bare_bean(model):
    SCRIPT[:] = [BARE | {"recipe_on_bag": {"method": "filter", "dose_g": 20, "water_g": 300}}]; r, _, _ = go(model, image=photo()); assert r["type"] == "saved" and r["card"]["bean"]["roaster_ko"] == "프릳츠" and r["card"]["bean"]["name_ko"] == "올드독"

def test_read_name_comes_back_when_not_found(model):
    """못 찾았을 때도 읽은 이름을 돌려주어 검색 칸을 채운다."""
    SCRIPT[:] = [READ | {"roaster": "별나라", "roaster_ko": "별나라", "product": "뷁쉙", "product_ko": "뷁쉙", "process": None, "raw": "뷁쉙"}, done("none")]; r, _, _ = go(model, image=photo()); assert r["type"] in ("none", "choose") and r["query"] == "별나라 뷁쉙"

def test_azure_gets_its_turn_when_gemini_hangs(both, monkeypatch):
    monkeypatch.setattr(llm, "ONE", 0.3); SCRIPT[:] = [{"slow": 5}, {"slow": 5}, READ]; r, _, _ = go(connect(), image=photo()); assert r["type"] == "saved" and r["brain"] == "azure" and r["ms"] < 3000

def test_slow_ai_gives_up_in_time(both, monkeypatch): monkeypatch.setattr(llm, "ALL", 1); r, t, _ = go(connect(), text=Q); assert r["type"] == "none" and "fallback" in t and not SEEN


@pytest.mark.parametrize("name", ["OPENAI_API_KEY", "GPT_API"])
def test_openai_first(both, monkeypatch, name):
    """OpenAI 키가 있으면 먼저 쓴다. 생각하는 단계를 끄고, 다른 회사가 붙인 서명은 보내지 않는다."""
    monkeypatch.setenv(name, " o-key\n"); monkeypatch.setattr(llm, "OPENAI_URL", f"http://127.0.0.1:{os.environ['FAKE_AZURE_PORT']}/gpt/"); SCRIPT[:] = [FIX, done("choose")]
    r, _, _ = go(connect(), text=Q); assert found(r) and r["brain"] == "openai" and used() == [llm.OPENAI_MODELS.split(",")[0]] * 2
    assert all(s["key"] == "Bearer o-key" and s["body"]["reasoning_effort"] == "none" and s["body"]["store"] is False for s in SEEN)
