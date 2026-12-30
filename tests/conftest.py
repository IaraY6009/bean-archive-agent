import os, socket, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); os.environ["BEAN_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
def free():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
# 앱을 켜 둔 채 시험해도 부딪히지 않게 빈 포트를 쓴다
os.environ["FAKE_AZURE_PORT"] = str(free())
for k in list(os.environ):
    if k.startswith(("AZURE_OPENAI", "GEMINI", "OPENAI", "GPT_API")): del os.environ[k]


def screen(lang="ko") -> str:
    """화면 코드(web/src)를 브라우저 없이 부를 때 앞에 붙이는 글. 창과 저장소를 흉내 내고 언어를 정한다."""
    return f"""globalThis.window = globalThis; globalThis.parent = globalThis; globalThis.location = {{ hash: "", search: "", pathname: "/", reload() {{}} }}; globalThis.document = {{ documentElement: {{}}, addEventListener() {{}} }}; globalThis.addEventListener = () => {{}}; globalThis.matchMedia = () => ({{ matches: false, addEventListener() {{}} }});
Object.defineProperty(globalThis, "localStorage", {{ value: {{ length: 0, key: () => null, getItem: (k) => (k === "bean.lang" ? "{lang}" : null), setItem() {{}}, removeItem() {{}} }}, configurable: true, writable: true }}); Object.defineProperty(globalThis.navigator, "languages", {{ value: ["{lang}"], configurable: true }});
"""
