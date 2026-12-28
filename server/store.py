"""원두함 저장소. 서버의 DB가 원본이고 브라우저는 사본을 갖는다. PC에서는 SQLite, 배포한 서버에서는 Postgres(DATABASE_URL)를 쓴다."""
import functools, hashlib, json, os, secrets, sqlite3, threading, time
from pathlib import Path

PATH = Path(os.environ.get("BEAN_DB") or Path(__file__).resolve().parent.parent / "data" / "shelf.db")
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
create table if not exists miss(who text, at double precision)"""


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
            if self.db.execute("select 1 from gear where shelf=?", (to,)).fetchone(): self.db.execute("delete from gear where shelf=?", (mine,))
            for t in ("item", "run", "gear", "guard"): self.db.execute(f"update {t} set shelf=? where shelf=?", (to, mine))
            self.db.execute("update alias set code=? where code=?", (to, mine)); self.db.execute("insert into alias values(?,?)", (mine, to)); self.db.execute("delete from shelf where code=?", (mine,))
            self.db.execute("commit")
        except BaseException: self.db.execute("rollback"); raise
        return to

    @alone
    def linked(self, code): return bool(self.db.execute("select 1 from alias where code=? and old not in (select old from moved)", (code,)).fetchone())   # 다른 기기와 함께 쓰는 원두함인가. 새 폰으로 옮기고 지운 것은 세지 않는다
    @alone
    def has(self, code): return bool(self.db.execute("select 1 from shelf where code=?", (code,)).fetchone())

    @alone
    def save(self, code, card):
        """같은 원두와 같은 추출법이면 새로 만들지 않는다. 추출법이 바뀌었으면 새 판으로 남긴다."""
        code = self.code(code)   # 찾는 사이에 다른 기기와 합쳐졌을 수 있다
        if not self.has(code): raise KeyError("원두함 코드를 찾을 수 없습니다.")
        old = self.db.execute("select * from item where shelf=? and bean=? order by version desc limit 1", (code, card["id"])).fetchone()
        if old and json.loads(old["card"])["recipes"] == card["recipes"]: return self._row(old) | {"existing": True}
        v = old["version"] + 1 if old else 1
        new = self.db.execute("insert into item(shelf,bean,version,card,saved) values(?,?,?,?,?) returning id", (code, card["id"], v, json.dumps(card, ensure_ascii=False), time.time())).fetchone()["id"]
        return self._row(self.db.execute("select * from item where id=?", (new,)).fetchone()) | {"existing": False}

    @alone
    def list(self, code):
        rows = self.db.execute("select * from item where shelf=? order by coalesce(brewed, saved) desc", (code,)).fetchall(); seen, out = set(), []
        for r in sorted(rows, key=lambda r: -r["version"]):
            if r["bean"] not in seen: seen.add(r["bean"]); out.append(self._row(r))
        return sorted(out, key=lambda x: -(x["brewed"] or x["saved"]))

    @alone
    def find(self, code, bean):
        r = self.db.execute("select * from item where shelf=? and bean=? order by version desc limit 1", (code, bean)).fetchone(); return self._row(r) if r else None

    @alone
    def brewed(self, code, item, ago=0): at = time.time() - ago; self.db.execute("update item set brewed=case when coalesce(brewed,0)>? then brewed else ? end, brews=brews+1 where id=? and shelf=?", (at, at, item, code))
    @alone
    def remove(self, code, item, bean=None):
        """지운 번호는 새 원두에 다시 쓰일 수 있어, 늦게 온 지우기는 원두까지 같을 때만 지운다."""
        r = self.db.execute("select bean from item where id=? and shelf=?", (item, code)).fetchone()
        if r and bean and r["bean"] != bean: return False
        if r: self.db.execute("delete from item where shelf=? and bean=?", (code, r["bean"]))
        return bool(r)

    @alone
    def log(self, **k): self.db.execute("insert into run(shelf,at,brain,kind,result,ms,tools,tokens_in,tokens_out,steps) values(?,?,?,?,?,?,?,?,?,?)", (self.code(k.get("shelf")), time.time(), k["brain"], k["kind"], k["result"], k["ms"], k["tools"], k.get("tokens_in", 0), k.get("tokens_out", 0), json.dumps(k["steps"], ensure_ascii=False)))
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
    def miss(self, who): self.db.execute("insert into miss values(?,?)", (who, time.time()))
    @alone
    def asked(self): return self.db.execute("select count(*) n from run where at>? and tokens_in>0", (time.time() - 86400,)).fetchone()["n"]   # 하루 동안 AI를 쓴 횟수

    @staticmethod
    def _row(r): return {"item": r["id"], "version": r["version"], "saved": r["saved"], "brewed": r["brewed"], "brews": r["brews"], "card": json.loads(r["card"])}
