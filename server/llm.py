"""AI 연결. Gemini를 먼저 쓰고, 안 되면 Azure OpenAI로 넘어간다. 키는 서버 환경 변수에만 둔다."""
import asyncio, os, time

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"   # 앞의 것이 바쁘면 다음 것을 쓴다
ONE, ALL = 4, 12   # 답이 없으면 다음 모델로 넘어가는 시간과 한 요청에서 AI가 쓰는 시간(초). Azure까지 차례가 오고, 남은 시간에 규칙으로 끝낼 수 있어야 한다
env = os.environ.get


def models():
    """쓸 수 있는 AI를 쓰는 순서대로. (이름, 모델, 연결을 만드는 함수, 더 보낼 값)"""
    from openai import AsyncAzureOpenAI, AsyncOpenAI
    out = []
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
    """한 요청 동안 쓰는 AI. 실패한 모델은 그 요청이 끝날 때까지 다시 부르지 않는다."""
    def __init__(self, models): self.models, self.until, self.brain = models, time.monotonic() + ALL, models[0][0]

    async def ask(self, messages, form, **more):
        """한 번 묻는다. 답은 form(pydantic) 형식으로 강제한다. (메시지, (입력 토큰, 출력 토큰))을 돌려준다."""
        why = "시간이 다 됐습니다"
        while self.models and (left := self.until - time.monotonic()) > 1:
            self.brain, model, make, extra = self.models[0]
            try:
                async with make() as c:
                    r = await asyncio.wait_for(c.chat.completions.parse(model=model, messages=messages if self.brain == "gemini" else plain(messages), response_format=form, **extra, **more), min(ONE, left) if self.models[1:] else left)
                return r.choices[0].message, (r.usage.prompt_tokens, r.usage.completion_tokens) if r.usage else (0, 0)
            except Exception as e: why = f"{type(e).__name__} {getattr(e, 'status_code', '')}"; print(f"AI {model}: {why}", flush=True); self.models = self.models[1:]
        raise RuntimeError(f"AI를 쓸 수 없습니다: {why}")


def plain(messages):
    """Gemini가 도구 호출에 붙이는 서명(extra_content)은 다른 회사 모델이 모르는 칸이라 뺀다."""
    return [m | {"tool_calls": [{k: v for k, v in t.items() if k != "extra_content"} for t in m["tool_calls"]]} if m.get("tool_calls") else m for m in messages]
