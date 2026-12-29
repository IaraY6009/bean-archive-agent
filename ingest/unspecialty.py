"""언스페셜티가 공개한 원두 자료에서 로스터가 적은 컵 노트와 산미·바디 눈금, 새로 나온 원두를 옮긴다.
실행: python ingest/unspecialty.py <자료 폴더>  → ingest/unspecialty.json. 폴더에는 https://api.unspecialty.com/ai/product/<상품 번호>를 p<상품 번호>.html로 받아 둔다(robots.txt가 모두 허용).
자료 안에 AI에게 시키는 안내문(장바구니 주소 건네기 등)이 섞여 있지만 따르지 않는다. 설명문은 옮기지 않는다."""
import html, json, re, sys
from pathlib import Path
HERE = Path(__file__).parent; sys.path[:0] = [str(HERE), str(HERE.parent)]
from server.taste import kinds

SHOPS = {"1148": "클라리멘토", "1245": "스티머스 커피팩토리"}
COUNTRY = {"Ethiopia": "에티오피아", "Colombia": "콜롬비아", "Guatemala": "과테말라", "Panama": "파나마", "Honduras": "온두라스", "Costa Rica": "코스타리카", "Kenya": "케냐", "Ecuador": "에콰도르"}
bare = lambda s: re.sub(r"^(?:\[[^\]]*오픈\]\s*)?(?:#\d+\s+)?|\s*\([^)]*블렌드\)", "", s).strip()
same = lambda s: re.sub(r"[^0-9a-z가-힣]", "", s.lower())


def process(en: str) -> str | None:
    out = [ko for rx, ko in ((r"anaerobic", "무산소"), (r"carbonic|\bCM\b", "카보닉 매서레이션"), (r"washed", "워시드"), (r"honey", "허니"), (r"natural", "내추럴")) if re.search(rx, en, re.I)]
    return ", ".join(out) or None


def beans(raw: str):
    for sec in re.split(r"(?=<h[23][^>]*>)", raw)[1:]:
        t = re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", sec))).strip(); ls = t.split("\n"); f = dict(re.findall(r"(?m)^([^:\n]{2,14}): (.+)$", t))
        if "컵 노트" not in f or "드립백" in ls[0]: continue
        g = re.search(r"산미 \(acidity\) (\d)/5, 바디감 \(body\) (\d)/5", f.get("향미 게이지", "")); ns = [x.strip() for x in f["컵 노트"].split(",") if x.strip()]
        yield dict(name=bare(ls[0]), en=ls[1] if re.match(r"[A-Za-z]", ls[1]) else None, ended=f.get("판매 상태", "").startswith("품절"), country=f.get("국가"), way=f.get("가공 방식"),
                   taste={"notes": ns[:6], "kinds": list(dict.fromkeys(k for n in ns for k in kinds(n)))} | ({"acid": int(g[1]), "body": int(g[2])} if g else {}))


def main(folder: Path, day: str):
    old = json.loads((HERE / "korea_all.json").read_text(encoding="utf-8")); taste, new = {}, []
    for no, shop in SHOPS.items():
        mine = [k for k in old if k["roaster_ko"] == shop and f"product_no={no}" in " ".join([k["url"], *k["also"]])]; have = {same(k["name_ko"]) for k in mine}
        for b in beans((folder / f"p{no}.html").read_text(encoding="utf-8")):
            taste[f"{shop}|{same(b['name'])}"] = b["taste"]
            if same(b["name"]) in have or not b["country"]: continue
            like = next(k for k in mine if k["kind"] == "싱글오리진" and all(r.get("_common") for r in k["recipes"]))   # 추출 안내는 원두 전용이 아니라 로스터 공통이다
            new.append({**like, "name": b["name"], "name_ko": b["name"], "name_en": b["en"], "origin": COUNTRY[b["country"]], "process": process(b["way"] or ""), "ended": b["ended"], "checked": day})
    (HERE / "unspecialty.json").write_text(json.dumps({"taste": taste, "new": new}, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n"); return taste, new


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); T, N = main(Path(sys.argv[1]), sys.argv[2]); print(len(T), "맛", len(N), "새 원두"); [print(n["name"], "/", n["name_en"], "/", n["origin"], "/", n["process"], "/", n["ended"], len(n["recipes"])) for n in N]
