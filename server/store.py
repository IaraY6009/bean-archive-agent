"""원두함 저장소. 서버의 DB가 원본이고 브라우저는 사본을 갖는다. PC에서는 SQLite, 배포한 서버에서는 Postgres(DATABASE_URL)를 쓴다."""
import functools, hashlib, json, os, secrets, sqlite3, threading, time
from pathlib import Path

PATH = Path(os.environ.get("BEAN_DB") or Path(__file__).resolve().parent.parent / "data" / "shelf.db")
TASTES = 5   # 화면에 보내는 최근 맛과 추출 기록의 수
# 쌓이는 자료의 한도. tidy()가 밤마다 이만큼만 남긴다. 사용자가 저장한 원두, 레시피, 날짜는 지우지 않는다
RUN_DAYS, RUNS, WANTS, TASTED, SEEN = 30, 20_000, 2_000, 30, 3   # 실행 기록(일, 줄), 못 찾은 이름, 원두마다 맛과 추출 기록, 원두마다 봉투 글
REPORTS = 1_000   # 알려 준 틀린 정보
EMPTY_DAYS, ITEMS, JOTS, JOT = 90, 2_000, 40, 2_000   # 아무것도 저장하지 않은 원두함을 두는 날, 원두함 하나에 담는 원두, 원두 하나에 적는 메모, 메모 하나의 글자
FULL = int(os.environ.get("DB_MB") or 400) << 20   # DB가 이 크기를 넘으면 없어도 되는 기록을 멈춘다(무료 Neon은 512MB)
ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 헷갈리는 0·O·1·I는 뺐다


def alone(f):
    """여러 요청이 DB 연결 하나를 함께 쓰므로 한 번에 하나씩만 들어가게 한다."""
    @functools.wraps(f)
    def g(self, *a, **k):
        with self.lock: return f(self, *a, **k)
    return g


TABLES = """create table if not exists shelf(code text primary key, made double precision);
create table if not exists item(id {id}, shelf text, bean text, version integer, card text, saved double precision, brewed double precision, brews integer default 0, unique(shelf, bean, version));
create table if not exists run(id {id}, at double precision, brain text, kind text, result text, ms integer, tools integer, tokens_in integer, tokens_out integer, steps text, shelf text);
create table if not exists alias(old text primary key, code text);
create table if not exists pin(pin text primary key, code text, ends double precision, used integer default 0);
create table if not exists kit(pin text primary key, data text, old text);
create table if not exists moved(old text primary key);
create table if not exists gear(shelf text primary key, data text);
create table if not exists guard(who text primary key, shelf text, word text);
create table if not exists miss(who text, at double precision);
create table if not exists memo(shelf text, bean text, roasted text, mine text, primary key(shelf, bean));
create table if not exists bag(shelf text, bean text, g double precision, at double precision, primary key(shelf, bean));
create table if not exists taste(shelf text, bean text, at bigint, word text, tool text, primary key(shelf, bean, at));
create table if not exists brew(shelf text, bean text, at bigint, data text, primary key(shelf, bean, at));
create table if not exists jot(shelf text, bean text, recipe text, words text, primary key(shelf, bean, recipe));
create table if not exists report(id {id}, bean text, recipe text, kind text, words text, at double precision);
create table if not exists wanted(name text primary key, n integer, at double precision);
create table if not exists seen(bean text, words text, at double precision, primary key(bean, words));
create table if not exists sale(url text primary key, ended integer, opts text, at double precision, tried double precision)"""


def scrypt(word, salt): return hashlib.scrypt(word.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


class Postgres:
    """sqlite3 연결처럼 쓰는 Postgres 연결. 서버리스 DB는 쉬는 동안 연결을 끊으므로, 한동안 안 썼으면 살아 있는지 먼저 본다."""
    def __init__(self, url): self.url, self.c, self.at = url, None, 0.0

    def execute(self, sql, args=()):
        import psycopg
        from psycopg.rows import dict_row
        if self.c and time.time() - self.at > 30 and sql != "commit":
            try: self.c.execute("select 1")
            except psycopg.Error: self.c = None
        if not self.c or self.c.closed: self.c = psycopg.connect(self.url, autocommit=True, row_factory=dict_row, connect_timeout=10, prepare_threshold=None)
        self.at = time.time()
        return self.c.execute(sql.replace("?", "%s"), [a.replace("\0", "") if isinstance(a, str) else a for a in args])


class Store:
    def __init__(self, path=PATH, url=None):
        self.lock, url = threading.RLock(), url or os.environ.get("DATABASE_URL")
        if url: self.db, self.begin = Postgres(url), "begin"; self.db.execute(TABLES.format(id="bigint generated always as identity primary key")); return
        self.db, self.begin = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None), "begin immediate"; self.db.row_factory = sqlite3.Row
        self.db.executescript("pragma journal_mode=wal;" + TABLES.format(id="integer primary key"))
        if "shelf" not in [r["name"] for r in self.db.execute("pragma table_info(run)")]: self.db.execute("alter table run add column shelf text")

    @alone
    def new_shelf(self):
        code = "-".join("".join(secrets.choice(ABC) for _ in range(4)) for _ in range(3)); self.db.execute("insert into shelf values(?,?)", (code, time.time())); return code

    @alone
    def code(self, code):
        """다른 원두함과 합쳐진 코드는 합쳐진 원두함으로 이어 준다. 그래서 옛 코드를 가진 기기도 그대로 쓴다."""
        r = self.db.execute("select code from alias where old=?", (code,)).fetchone(); return r["code"] if r else code

    @alone
    def join(self, to, mine):
        """mine의 원두를 모두 to로 옮긴다. 양쪽에 다 있는 원두는 내린 횟수를 더하고, 나중에 저장한 추출법을 남긴다."""
        to, mine = self.code(to), self.code(mine)
        if to == mine: return to
        self.db.execute(self.begin)
        try:
            theirs = {i["card"]["id"]: i for i in self.list(to)}
            for a in self.list(mine):
                b = theirs.get(a["card"]["id"])
                if not b: continue
                new = a if a["saved"] > b["saved"] else b
                self.db.execute("update item set brews=?, brewed=?, saved=?, card=? where id=?", (a["brews"] + b["brews"], max(a["brewed"] or 0, b["brewed"] or 0) or None, new["saved"], json.dumps(new["card"], ensure_ascii=False), b["item"]))
                self.db.execute("delete from item where shelf=? and bean=?", (mine, a["card"]["id"]))
            self._blend(to, mine)
            if self.db.execute("select 1 from gear where shelf=?", (to,)).fetchone(): self.db.execute("delete from gear where shelf=?", (mine,))
            for t in ("item", "run", "gear", "guard", "memo", "bag", "taste", "brew", "jot"): self.db.execute(f"update {t} set shelf=? where shelf=?", (to, mine))
            self.db.execute("update alias set code=? where code=?", (to, mine)); self.db.execute("insert into alias values(?,?)", (mine, to)); self.db.execute("delete from shelf where code=?", (mine,))
            self.db.execute("commit")
        except BaseException: self.db.execute("rollback"); raise
        return to

    def _blend(self, to, mine):
        """두 원두함에 모두 있는 원두의 기록을 합친다. 로스팅 날짜는 나중 것, 나만의 레시피는 도구마다 나중에 고친 것, 남은 양은 나중에 적은 것을 남긴다. 같은 레시피에 다르게 적은 메모는 이어 붙인다."""
        for a in self.db.execute("select a.bean, a.recipe, a.words, b.words bwords from jot a join jot b on a.bean=b.bean and a.recipe=b.recipe where a.shelf=? and b.shelf=?", (mine, to)).fetchall():
            x, y = a["bwords"], a["words"]; both = x if y in x else y if x in y else f"{x}\n{y}"[:JOT]
            self.db.execute("update jot set words=? where shelf=? and bean=? and recipe=?", (both, to, a["bean"], a["recipe"])); self.db.execute("delete from jot where shelf=? and bean=? and recipe=?", (mine, a["bean"], a["recipe"]))
        for a in self.db.execute("select a.bean, a.at, b.at bat from bag a join bag b on a.bean=b.bean where a.shelf=? and b.shelf=?", (mine, to)).fetchall(): self.db.execute("delete from bag where shelf=? and bean=?", (to if a["at"] > a["bat"] else mine, a["bean"]))
        for t in ("taste", "brew"): self.db.execute(f"delete from {t} where shelf=? and exists(select 1 from {t} b where b.shelf=? and b.bean={t}.bean and b.at={t}.at)", (mine, to))
        for a in self.db.execute("select a.bean, a.roasted, a.mine, b.roasted broasted, b.mine bmine from memo a join memo b on a.bean=b.bean where a.shelf=? and b.shelf=?", (mine, to)).fetchall():
            own = {}
            for r in sorted(json.loads(a["mine"] or "[]") + json.loads(a["bmine"] or "[]"), key=lambda r: r["at"]): own[r["base"]] = r
            self.db.execute("update memo set roasted=?, mine=? where shelf=? and bean=?", (max(a["roasted"] or "", a["broasted"] or "") or None, json.dumps(list(own.values()), ensure_ascii=False) if own else None, to, a["bean"]))
            self.db.execute("delete from memo where shelf=? and bean=?", (mine, a["bean"]))

    @alone
    def linked(self, code): return bool(self.db.execute("select 1 from alias where code=? and old not in (select old from moved)", (code,)).fetchone())   # 다른 기기와 함께 쓰는 원두함인가. 새 폰으로 옮기고 지운 것은 세지 않는다
    @alone
    def has(self, code): return bool(self.db.execute("select 1 from shelf where code=?", (code,)).fetchone())

    @alone
    def save(self, code, card):
        """같은 원두면 줄을 늘리지 않는다. 추출법이 바뀌었으면 그 줄을 새 판으로 고친다. 내린 횟수와 날짜는 그대로다."""
        code = self.code(code)   # 찾는 사이에 다른 기기와 합쳐졌을 수 있다
        if not self.has(code): raise KeyError("원두함 코드를 찾을 수 없습니다.")
        old = self.db.execute("select * from item where shelf=? and bean=? order by version desc limit 1", (code, card["id"])).fetchone()
        if old and json.loads(old["card"])["recipes"] == card["recipes"]: return self._row(old) | {"existing": True}
        text = json.dumps(card, ensure_ascii=False)
        if old: self.db.execute("update item set version=version+1, card=?, saved=? where id=?", (text, time.time(), old["id"])); new = old["id"]
        elif self.db.execute("select count(*) n from item where shelf=?", (code,)).fetchone()["n"] >= ITEMS: raise KeyError(f"원두함에는 원두를 {ITEMS:,}개까지 담을 수 있습니다.")
        else: new = self.db.execute("insert into item(shelf,bean,version,card,saved) values(?,?,1,?,?) returning id", (code, card["id"], text, time.time())).fetchone()["id"]
        return self._row(self.db.execute("select * from item where id=?", (new,)).fetchone()) | {"existing": False}

    @alone
    def list(self, code):
        rows = self.db.execute("select * from item where shelf=? order by coalesce(brewed, saved) desc", (code,)).fetchall(); seen, out = set(), []
        for r in sorted(rows, key=lambda r: -r["version"]):
            if r["bean"] not in seen: seen.add(r["bean"]); out.append(self._row(r))
        memo = {m["bean"]: m for m in self.db.execute("select * from memo where shelf=?", (code,)).fetchall()}; said = {}; bag = {b["bean"]: b["g"] for b in self.db.execute("select bean, g from bag where shelf=?", (code,)).fetchall()}
        for t in self.db.execute("select * from taste where shelf=? order by at desc", (code,)).fetchall(): said.setdefault(t["bean"], []).append({"at": t["at"], "word": t["word"], "tool": t["tool"]})
        logs = {}
        for t in self.db.execute("select * from brew where shelf=? order by at desc", (code,)).fetchall(): logs.setdefault(t["bean"], []).append(json.loads(t["data"]) | {"at": t["at"]})
        jots = {}
        for t in self.db.execute("select * from jot where shelf=?", (code,)).fetchall(): jots.setdefault(t["bean"], {})[t["recipe"]] = t["words"]
        for x in out: m = memo.get(x["card"]["id"]); x |= {"roasted": m and m["roasted"], "mine": json.loads(m["mine"] or "[]") if m else [], "left": bag.get(x["card"]["id"]), "tastes": said.get(x["card"]["id"], [])[:TASTES], "logs": logs.get(x["card"]["id"], [])[:TASTES], "jots": jots.get(x["card"]["id"], {})}
        return sorted(out, key=lambda x: -(x["brewed"] or x["saved"]))

    @alone
    def find(self, code, bean):
        r = self.db.execute("select * from item where shelf=? and bean=? order by version desc limit 1", (code, bean)).fetchone(); return self._row(r) if r else None

    @alone
    def brewed(self, code, item, ago=0, dose=0):
        """dose: 이번에 쓴 원두(g). 남은 양을 적어 둔 원두면 그만큼 줄인다."""
        at = time.time() - ago; self.db.execute("update item set brewed=case when coalesce(brewed,0)>? then brewed else ? end, brews=brews+1 where id=? and shelf=?", (at, at, item, code))
        if dose: self.db.execute("update bag set g=case when g>? then g-? else 0 end where shelf=? and bean=(select bean from item where id=? and shelf=?)", (dose, dose, code, item, code))
    @alone
    def remove(self, code, item, bean=None):
        """지운 번호는 새 원두에 다시 쓰일 수 있어, 늦게 온 지우기는 원두까지 같을 때만 지운다."""
        r = self.db.execute("select bean from item where id=? and shelf=?", (item, code)).fetchone()
        if r and bean and r["bean"] != bean: return False
        if r:
            for t in ("item", "memo", "bag", "taste", "brew", "jot"): self.db.execute(f"delete from {t} where shelf=? and bean=?", (code, r["bean"]))
        return bool(r)

    # 원두마다 사용자가 남긴 것: 로스팅 날짜, 나만의 레시피, 내린 뒤의 맛
    @alone
    def owns(self, code, bean): return bool(self.db.execute("select 1 from item where shelf=? and bean=?", (code, bean)).fetchone())
    @alone
    def roast(self, code, bean, day): code = self.code(code); self.db.execute("insert into memo values(?,?,?,null) on conflict(shelf, bean) do update set roasted=excluded.roasted", (code, bean, day))
    @alone
    def left(self, code, bean, g):
        """남은 원두(g). None이면 지운다."""
        if g is None: self.db.execute("delete from bag where shelf=? and bean=?", (code, bean))
        else: self.db.execute("insert into bag values(?,?,?,?) on conflict(shelf, bean) do update set g=excluded.g, at=excluded.at", (code, bean, g, time.time()))
    @alone
    def filled(self, code, bean, g, roasted):
        """봉투 사진에서 읽은 무게. 같은 봉투를 다시 찍은 것일 수 있어, 처음이거나 더 나중에 볶은 봉투거나 앞의 봉투를 다 마셨을 때만 새로 적는다. 로스팅 날짜를 고치기 전에 부른다."""
        code = self.code(code); old = self.db.execute("select g from bag where shelf=? and bean=?", (code, bean)).fetchone(); m = self.db.execute("select roasted from memo where shelf=? and bean=?", (code, bean)).fetchone(); was = m and m["roasted"]
        if not old or (roasted and was and roasted > was) or (old["g"] < 10 and not (roasted and roasted == was)): self.left(code, bean, g)
    @alone
    def own(self, code, bean, recipes): self.db.execute("insert into memo values(?,?,null,?) on conflict(shelf, bean) do update set mine=excluded.mine", (code, bean, json.dumps(recipes, ensure_ascii=False) if recipes else None))
    @alone
    def taste(self, code, bean, at, word, tool):
        """at은 내린 시각이라, 같은 기록이 두 번 오거나 마음을 바꿔 다시 눌러도 하나만 남는다. word가 비면 지운다."""
        if word: self.db.execute("insert into taste values(?,?,?,?,?) on conflict(shelf, bean, at) do update set word=excluded.word", (code, bean, at, word, tool))
        else: self.db.execute("delete from taste where shelf=? and bean=? and at=?", (code, bean, at))

    @alone
    def logged(self, code, bean, at, data):
        """한 번 내린 기록: 걸린 시간, 물 빠짐, 분쇄도, 사진에서 본 것. at은 맛 기록과 같은 내린 시각이다."""
        self.db.execute("insert into brew values(?,?,?,?) on conflict(shelf, bean, at) do update set data=excluded.data", (code, bean, at, json.dumps(data, ensure_ascii=False)))

    @alone
    def jot(self, code, bean, recipe, words):
        """레시피마다 적는 메모. recipe는 화면이 레시피를 가리키는 이름이다(web/src/mine.ts의 spotOf). 비면 지운다. 새로 적을 자리가 없으면 False."""
        if not words: self.db.execute("delete from jot where shelf=? and bean=? and recipe=?", (code, bean, recipe)); return True
        if self.db.execute("select count(*) n from jot where shelf=? and bean=? and recipe<>?", (code, bean, recipe)).fetchone()["n"] >= JOTS: return False
        self.db.execute("insert into jot values(?,?,?,?) on conflict(shelf, bean, recipe) do update set words=excluded.words", (code, bean, recipe, words)); return True

    # 찾지 못한 원두 이름. 누가 찾았는지는 적지 않고 이름마다 횟수만 센다
    @alone
    def want(self, name): self.full() or self.db.execute("insert into wanted values(?,1,?) on conflict(name) do update set n=wanted.n+1, at=excluded.at", (name, time.time()))
    @alone
    def wants(self, n=50): return [dict(r) for r in self.db.execute("select * from wanted order by n desc, at desc limit ?", (n,)).fetchall()]

    # 사진을 찍고 사용자가 직접 고른 원두의 봉투 글(낱말만). 다음에 같은 봉투를 찍으면 후보로 먼저 보여 준다. 누구의 사진인지는 적지 않는다
    @alone
    def saw(self, bean, words):
        if self.full(): return
        self.db.execute("insert into seen values(?,?,?) on conflict(bean, words) do update set at=excluded.at", (bean, json.dumps(words, ensure_ascii=False), time.time()))
        self.db.execute("delete from seen where bean=? and words not in (select words from seen where bean=? order by at desc limit ?)", (bean, bean, SEEN))
    @alone
    def seen(self): return [{"id": r["bean"], "words": json.loads(r["words"])} for r in self.db.execute("select bean, words from seen order by bean, at").fetchall()]

    # 용량 지키기
    def size(self):
        """DB가 쓰는 크기(바이트)."""
        if isinstance(self.db, Postgres): return self.db.execute("select pg_database_size(current_database()) n").fetchone()["n"]
        n, free, page = (self.db.execute(f"pragma {k}").fetchone()[0] for k in ("page_count", "freelist_count", "page_size")); return (n - free) * page
    def full(self):
        """꽉 차 가는가. 10분에 한 번만 잰다."""
        if time.time() - getattr(self, "_at", 0) > 600: self._full, self._at = self.size() > FULL, time.time()
        return self._full
    @alone
    def tidy(self, items):
        """쌓이기만 하는 자료를 한도까지만 남긴다. 판매 확인(server/sale.py)과 함께 밤마다 돈다. 지운 줄의 수를 돌려준다."""
        now, day, out, full = time.time(), 86400, {}, self.size() > FULL
        def cut(name, sql, *a): out[name] = out.get(name, 0) + max(0, self.db.execute(sql, a).rowcount)
        urls = [u for p in items for u in (p["url"], *p.get("also", []))]; beans = [p["id"] for p in items]
        gone = [r["url"] for r in self.db.execute("select url from sale").fetchall()]; [cut("sale", "delete from sale where url=?", u) for u in set(gone) - set(urls)]   # 목록에서 빠진 상품
        kept = {r["bean"] for r in self.db.execute("select distinct bean from seen").fetchall()}; [cut("seen", "delete from seen where bean=?", b) for b in kept - set(beans)]
        cut("run", "delete from run where at<?", now - (3 if full else RUN_DAYS) * day); cut("run", "delete from run where at<? and id<=(select coalesce(max(id),0) from run)-?", now - day, RUNS // 10 if full else RUNS)   # 하루치는 AI 사용량을 세는 데 쓴다
        cut("wanted", "delete from wanted where n=1 and at<?", now - 180 * day); cut("wanted", "delete from wanted where name not in (select name from wanted order by n desc, at desc limit ?)", WANTS)
        cut("report", "delete from report where at<? or id<=(select coalesce(max(id),0) from report)-?", now - 365 * day, REPORTS)
        for t in ("taste", "brew"): cut(t, f"delete from {t} where exists(select 1 from (select shelf, bean, at, row_number() over (partition by shelf, bean order by at desc) k from {t}) x where x.k>? and x.shelf={t}.shelf and x.bean={t}.bean and x.at={t}.at)", TASTED)
        cut("miss", "delete from miss where at<?", now - day); cut("pin", "delete from pin where ends<?", now - day); cut("kit", "delete from kit where pin not in (select pin from pin)")
        for r in self.db.execute("select shelf, bean, max(version) v, sum(brews) n, max(brewed) at from item group by shelf, bean having count(*)>1").fetchall():   # 예전에 새 줄로 쌓인 판. 내린 기록은 남는 줄에 모은다
            self.db.execute("update item set brews=?, brewed=? where shelf=? and bean=? and version=?", (r["n"], r["at"], r["shelf"], r["bean"], r["v"])); cut("item", "delete from item where shelf=? and bean=? and version<?", r["shelf"], r["bean"], r["v"])
        cut("shelf", "delete from shelf where made<? and " + " and ".join(f"not exists(select 1 from {t} where {t}.{k}=shelf.code)" for t, k in (("item", "shelf"), ("gear", "shelf"), ("guard", "shelf"), ("alias", "code"), ("pin", "code"))), now - EMPTY_DAYS * day)
        self._at = 0; return {k: v for k, v in out.items() if v} | {"mb": round(self.size() / 1048576, 1)}

    # 판매 페이지를 다시 확인한 결과(server/sale.py). 이번에 알 수 없었으면 전에 안 것과 그 시각은 그대로 두고 본 시각만 고친다
    @alone
    def sold(self, url, ended, opts):
        now = time.time()
        if ended is None: self.db.execute("insert into sale values(?,null,null,0,?) on conflict(url) do update set tried=excluded.tried", (url, now))
        else: self.db.execute("insert into sale values(?,?,?,?,?) on conflict(url) do update set ended=excluded.ended, opts=excluded.opts, at=excluded.at, tried=excluded.tried", (url, int(ended), json.dumps(opts, ensure_ascii=False) if opts else None, now, now))
    @alone
    def sales(self): return {r["url"]: dict(r) for r in self.db.execute("select * from sale").fetchall()}

    @alone
    def log(self, **k): self.full() and not k.get("tokens_in") or self.db.execute("insert into run(shelf,at,brain,kind,result,ms,tools,tokens_in,tokens_out,steps) values(?,?,?,?,?,?,?,?,?,?)", (self.code(k.get("shelf")), time.time(), k["brain"], k["kind"], k["result"], k["ms"], k["tools"], k.get("tokens_in", 0), k.get("tokens_out", 0), json.dumps(k["steps"], ensure_ascii=False)))
    @alone
    def runs(self, code, n=30): return [dict(r) | {"steps": json.loads(r["steps"])} for r in self.db.execute("select * from run where shelf=? order by id desc limit ?", (code, n))]

    # 기기 연결 번호. 서버가 여러 대로 늘어도 같은 번호를 보도록 DB에 둔다
    @alone
    def new_pin(self, code, life, kit=None):
        """연결된 두 기기가 함께 열어도 먼저 나온 번호가 죽지 않게, 아직 쓰지 않은 번호가 있으면 같은 번호를 준다. kit(장비와 설정)이 있으면 새 폰으로 옮기는 번호라 늘 새로 만든다."""
        now = time.time(); self.db.execute("delete from pin where ends<?", (now,)); self.db.execute("delete from kit where pin not in (select pin from pin)")
        r = self.db.execute("select pin, ends from pin where used=0 and pin not in (select pin from kit) and coalesce((select a.code from alias a where a.old=pin.code), pin.code)=?", (code,)).fetchone()
        if r and kit is None: return r["pin"], int(r["ends"] - now)
        while True:
            pin = f"{secrets.randbelow(10**6):06}"
            if self.db.execute("insert into pin values(?,?,?,0) on conflict do nothing returning pin", (pin, code, now + life)).fetchone():
                if kit is not None: self.db.execute("insert into kit values(?,?,null)", (pin, kit))
                return pin, life

    # 폰을 잃어버렸을 때. 장비와 설정의 사본, 그리고 사용자가 정한 아이디와 비밀번호(소금 친 scrypt 값만)를 둔다
    @alone
    def keep_gear(self, code, kit): self.db.execute("insert into gear values(?,?) on conflict(shelf) do update set data=excluded.data", (code, kit))
    @alone
    def gear(self, code): r = self.db.execute("select data from gear where shelf=?", (code,)).fetchone(); return json.loads(r["data"]) if r else None
    @alone
    def guarded(self, code): r = self.db.execute("select who from guard where shelf=? limit 1", (code,)).fetchone(); return r["who"] if r else None
    @alone
    def guard(self, code, who, word):
        """원두함 하나에 아이디 하나. 다른 원두함이 쓰는 아이디면 False."""
        salt = secrets.token_bytes(16); h = f"{salt.hex()}:{scrypt(word, salt).hex()}"; self.db.execute(self.begin)
        try:
            self.db.execute("delete from guard where shelf=?", (code,)); ok = bool(self.db.execute("insert into guard values(?,?,?) on conflict do nothing returning who", (who, code, h)).fetchone())
            self.db.execute("commit" if ok else "rollback"); return ok
        except BaseException: self.db.execute("rollback"); raise

    def recover(self, who, word):
        """맞으면 원두함 코드. 없는 아이디도 같은 시간이 걸리게 한 번 계산한다."""
        with self.lock: r = self.db.execute("select shelf, word from guard where who=?", (who,)).fetchone()
        salt, h = r["word"].split(":") if r else ("00" * 16, ""); return r["shelf"] if secrets.compare_digest(scrypt(word, bytes.fromhex(salt)).hex(), h) and r else None

    @alone
    def kit(self, pin): r = self.db.execute("select * from kit where pin=?", (pin,)).fetchone(); return dict(r) if r else None
    @alone
    def moving(self, pin, old): self.db.execute("update kit set old=? where pin=?", (old, pin))   # 새 폰이 쓰던 원두함. 옛 폰이 지우면 '연결됨'에서 뺀다
    @alone
    def moved(self, old): self.db.execute("insert into moved values(?) on conflict do nothing", (old,))

    @alone
    def pin(self, pin): r = self.db.execute("select * from pin where pin=?", (pin,)).fetchone(); return dict(r) if r else None
    @alone
    def use_pin(self, pin): return bool(self.db.execute("update pin set used=1 where pin=? and used=0 and ends>? returning pin", (pin, time.time())).fetchone())   # 한 번만 쓸 수 있다
    @alone
    def drop_pins(self, code): self.db.execute("delete from pin where code=?", (code,))
    @alone
    def missed(self, who, life): now = time.time(); self.db.execute("delete from miss where at<?", (now - 86400,)); return self.db.execute("select count(*) n from miss where who=? and at>=?", (who, now - life)).fetchone()["n"]
    @alone
    def report(self, bean, recipe, kind, words): self.db.execute("insert into report(bean, recipe, kind, words, at) values(?,?,?,?,?)", (bean, recipe, kind, words, time.time()))   # 누가 보냈는지는 적지 않는다
    @alone
    def reports(self): return [dict(r) for r in self.db.execute("select * from report order by at desc").fetchall()]
    @alone
    def miss(self, who): self.db.execute("insert into miss values(?,?)", (who, time.time()))
    @alone
    def asked(self): return self.db.execute("select count(*) n from run where at>? and tokens_in>0", (time.time() - 86400,)).fetchone()["n"]   # 하루 동안 AI를 쓴 횟수

    @staticmethod
    def _row(r): return {"item": r["id"], "version": r["version"], "saved": r["saved"], "brewed": r["brewed"], "brews": r["brews"], "card": json.loads(r["card"])}
