import os, socket, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); os.environ["BEAN_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
def free():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
# 앱을 켜 둔 채 시험해도 부딪히지 않게 빈 포트를 쓴다
os.environ["FAKE_AZURE_PORT"] = str(free())
for k in list(os.environ):
    if k.startswith(("AZURE_OPENAI", "GEMINI", "OPENAI", "GPT_API")): del os.environ[k]
