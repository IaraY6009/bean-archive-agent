"""영어로 볼 때의 말. 사전(data/en.json)과 옮기는 순서는 화면(web/src/i18n.ts)과 같다. 서버는 AI 없이 까닭을 적을 때와 자동 시험에서만 쓴다."""
import json, re
from functools import lru_cache
from pathlib import Path

HANGUL, NUM = re.compile("[가-힣]"), re.compile(r"\d+(?:[.,:]\d+)*(?:~\d+(?:[.,:]\d+)*)?")
CUTS = re.compile(r"(\. )"), re.compile(r"(, | \(|\(|\)|·| \+ |: )")


@lru_cache(1)
def words() -> dict: return json.loads((Path(__file__).resolve().parent.parent / "data" / "en.json").read_text(encoding="utf-8"))["data"]


def key(s: str) -> tuple[str, list[str]]:
    """숫자를 {0}, {1}로 바꾼 사전의 열쇠와 그 숫자들."""
    v: list[str] = []; return NUM.sub(lambda m: f"{{{v.append(m[0]) or len(v) - 1}}}", s), v


def look(s: str) -> str | None:
    k, v = key(s); hit = words().get(k)
    return hit and re.sub(r"\{(\d+)(?::([^|}]*)\|([^}]*))?\}", lambda m: v[int(m[1])] if m[3] is None else f"{v[int(m[1])]} {m[2] if v[int(m[1])] == '1' else m[3]}", hit)


def join(s: str) -> str | None:
    w, out, i = s.split(" "), [], 0
    while i < len(w):
        for n in range(len(w) - i, 0, -1):
            p = " ".join(w[i:i + n]); hit = look(p) if HANGUL.search(p) else p if n == 1 else None
            if hit is not None: break
        else: return None
        out.append(hit); i += n
    return " ".join(out)


def part(s: str, k=0) -> str:
    if not HANGUL.search(s): return s
    a, x, z = re.fullmatch(r"(\s*)(.*?)(\.?\s*)", s, re.S).groups(); hit = look(x)
    if hit is None: hit = "".join(part(p, k + 1) for p in CUTS[k].split(x)) if k < 2 else join(x) or x
    return a + hit + z


def english(s: str) -> str: return re.sub(r"(\d)~(?=\d)", r"\1–", part(s))
def sentence(s: str) -> str: return re.sub(r"(^|\. )([a-z])", lambda m: m[0].upper(), english(s))
