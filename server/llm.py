"""AI 연결. OpenAI, Gemini, Azure OpenAI 가운데 키가 있는 것을 이 순서로 쓴다. 키는 서버 환경 변수에만 둔다."""
import asyncio, os, time

OPENAI_URL = "https://api.openai.com/v1/"
OPENAI_MODELS = "gpt-6-luna,gpt-5.6-luna"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"   # 앞의 것이 바쁘면 다음 것을 쓴다
ONE, ALL = 3.5, 15   # 답이 늦으면 다음 모델에도 함께 묻는 때와 한 요청에서 AI가 쓰는 시간(초). 봉투 사진은 보통 3~5초 걸리므로, 늦는다고 끊지 않고 먼저 온 답을 쓴다
AGAIN = 0.8   # 모두 '지금은 바쁘다'(5xx)로 끝났을 때 한 번 더 묻기 전에 쉬는 시간(초)
env = os.environ.get


def models():
    """쓸 수 있는 AI를 쓰는 순서대로. (이름, 모델, 연결을 만드는 함수, 더 보낼 값)"""
    from openai import AsyncAzureOpenAI, AsyncOpenAI
    out = []
    if key := (env("OPENAI_API_KEY") or env("GPT_API") or "").strip():   # GPT_API: 배포한 서버에 넣어 둔 이름
        openai = lambda: AsyncOpenAI(base_url=OPENAI_URL, api_key=key, max_retries=0)
        out += [("openai", m.strip(), openai, {"reasoning_effort": "none", "store": False}) for m in (env("OPENAI_MODEL") or OPENAI_MODELS).split(",")]   # 생각하는 단계를 끄지 않으면 도구를 부를 수 없다. 보낸 것은 저장하지 않게 한다
    if env("GEMINI_API_KEY"):
        gemini = lambda: AsyncOpenAI(base_url=GEMINI_URL, api_key=env("GEMINI_API_KEY"), max_retries=0)
        out += [("gemini", m.strip(), gemini, {"reasoning_effort": "low"}) for m in (env("GEMINI_MODEL") or GEMINI_MODELS).split(",")]
    if all(env(k) for k in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT")):
        azure = lambda: AsyncAzureOpenAI(azure_endpoint=env("AZURE_OPENAI_ENDPOINT"), api_key=env("AZURE_OPENAI_API_KEY"), api_version=env("AZURE_OPENAI_API_VERSION") or "2024-10-21", max_retries=0)
        out.append(("azure", env("AZURE_OPENAI_DEPLOYMENT"), azure, {}))
    return out


def connect():
    """키가 하나도 없으면 None이고, 앱은 규칙으로 움직인다."""
    m = models(); return AI(m) if m else None


class AI:
    """한 요청 동안 쓰는 AI. 실패한 모델은 그 요청이 끝날 때까지 다시 부르지 않는다. 모두 바빠서 실패했을 때만 한 번 더 묻는다."""
    def __init__(self, models): self.models, self.until, self.brain = models, time.monotonic() + ALL, models[0][0]

    async def ask(self, messages, form, **more):
        """한 번 묻는다. 답은 form(pydantic) 형식으로 강제한다. (메시지, (입력 토큰, 출력 토큰))을 돌려준다."""
        why, wait, busy, runs, again = "시간이 다 됐습니다", list(self.models), [], {}, True
        async def one(m):
            brain, model, make, extra = m
            async with make() as c: return await c.chat.completions.parse(model=model, messages=messages if brain == "gemini" else plain(messages), response_format=form, **extra, **more)
        try:
            while (wait or runs) and (left := self.until - time.monotonic()) > 0:
                if wait and left > 1: m = wait.pop(0); runs[asyncio.create_task(one(m))] = m
                elif not runs: break
                done, _ = await asyncio.wait(runs, timeout=min(ONE, left) if wait else left, return_when=asyncio.FIRST_COMPLETED)
                for t in done:
                    m = runs.pop(t)
                    if not (e := t.exception()):
                        self.brain, self.models, r = m[0], [m, *(x for x in self.models if x is not m)], t.result()   # 다음 물음도 방금 답한 쪽에 먼저 묻는다
                        return r.choices[0].message, (r.usage.prompt_tokens, r.usage.completion_tokens) if r.usage else (0, 0)
                    why = f"{type(e).__name__} {getattr(e, 'status_code', '')}"; print(f"AI {m[1]}: {why}", flush=True); self.models = [x for x in self.models if x is not m]
                    if getattr(e, "status_code", 0) >= 500: busy.append(m)
                if not wait and not runs and busy and again and self.until - time.monotonic() > 3: again = False; await asyncio.sleep(AGAIN); wait, busy = busy, []; self.models = list(wait)
            raise RuntimeError(f"AI를 쓸 수 없습니다: {why}")
        finally: [t.cancel() for t in runs]


def plain(messages):
    """Gemini가 도구 호출에 붙이는 서명(extra_content)은 다른 회사 모델이 모르는 칸이라 뺀다."""
    return [m | {"tool_calls": [{k: v for k, v in t.items() if k != "extra_content"} for t in m["tool_calls"]]} if m.get("tool_calls") else m for m in messages]
