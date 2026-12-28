"""판매 페이지를 받는 통로. 목록을 모을 때(ingest)와 배포한 서버가 품절을 다시 확인할 때 같은 규칙을 지킨다.
이름을 숨기지 않고, robots.txt와 agents.md가 막은 곳은 받지 않고, 한 사이트에 1초에 한 번만 부르고, 그만하라는 응답이 오면 멈춘다."""
import re, time, urllib.parse, urllib.robotparser as rp
import httpx

UA = "coffee-recipe-indexer/1.0 (automated crawler; non-commercial study; recipe facts only)"


class Robots:
    """robots.txt 한 벌(RFC 9309). 파이썬 기본 도구는 '*'와 '$'가 든 규칙을 글자 그대로 읽어 막힌 주소를 허용으로 본다. 그래서 직접 읽는다.
    가장 긴 규칙이 이기고, 길이가 같으면 허용이 이긴다."""
    def __init__(self, body: str, agent: str):
        groups, names, open_ = {}, [], False
        for line in body.lstrip("\ufeff").splitlines():
            k, _, v = line.split("#", 1)[0].partition(":"); k, v = k.strip().lower(), v.strip()
            if k == "user-agent":
                names = [*names, v.lower()] if open_ else [v.lower()]; open_ = True; groups.setdefault(v.lower(), [])
            elif k in ("allow", "disallow"):
                open_ = False
                if v: [groups[n].append((len(v), k == "allow", re.compile(".*".join(map(re.escape, v.removesuffix("$").split("*"))) + ("$" if v.endswith("$") else "")))) for n in names]
        name = agent.split("/")[0].lower(); self.rules = groups.get(name, groups.get("*", []))

    def allows(self, url) -> bool:
        path = httpx.URL(url).raw_path.decode("ascii"); hit = [(n, ok) for n, ok, rx in self.rules if rx.match(path) or rx.match(urllib.parse.unquote(path))]
        return max(hit)[1] if hit else True


class Polite:
    """한 사이트에 요청하는 유일한 통로. 허용 여부 확인과 속도 제한을 여기서만 한다."""
    def __init__(self, client, gap=1.1): self.c, self.gap, self.rules, self.last, self.stopped = client, gap, {}, 0.0, None

    def _get(self, url):
        time.sleep(max(0, self.last + self.gap - time.time())); r = self.c.get(url); self.last = time.time()
        return r

    def allowed(self, url) -> bool:
        x = httpx.URL(url); base = f"{x.scheme}://{x.host}"
        if base not in self.rules:
            text = lambda r: r.text if r.status_code == 200 and "html" not in r.headers.get("content-type", "") else ""
            r = self._get(base + "/robots.txt"); p = rp.RobotFileParser(); p.parse(text(r).splitlines()); agents = text(self._get(base + "/agents.md"))
            self.gap = max(self.gap, float(p.crawl_delay(UA) or 0)); self.maps = p.site_maps() or [base + "/sitemap.xml"]
            self.rules[base] = None if r.status_code in (401, 403, 429) or r.status_code >= 500 or "web bot auth" in agents.lower() else Robots(text(r), UA)
        p = self.rules[base]; return p is not None and p.allows(url)

    def get(self, url):
        """허용된 주소만 받는다. 다른 곳으로 옮겨 가면 옮겨 간 주소도 다시 확인한다."""
        if self.stopped or not self.allowed(url): return None
        r = self._get(url)
        if r.status_code in (401, 403, 429): self.stopped = r.status_code; return None
        return r if r.status_code == 200 and (str(r.url) == url or self.allowed(str(r.url))) else None
