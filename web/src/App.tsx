import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import * as api from "./api";
import { Brew } from "./Brew";
import { onBack, onGiven, ready, tint } from "./device";
import { Back, Camera, Check, Close, Device, Out, Photo, Play, Search, Trash } from "./icons";
import { differs, extra, Plan, Pours, SumChart } from "./Pour";
import { best, fit, gear, setGear, TOOLS, type Gear } from "./gear";
import { convertible, GRINDERS, inMine } from "./grind";
import { videosFor } from "./videos";
import { iphone, useInstall, useUpdate } from "./update";
import { canBrew, country, date, day, facts, methods, polite, sale, toolName, trust } from "./format";
import type { Brief, Item, Recipe, Result, RunLog, Status, StepEvent } from "./types";

/** 0 휴대폰, 1 태블릿(원두함과 추출법을 나란히), 2 PC(여백과 글자를 넓게). style.css의 폭과 같다. */
const SIZE = [matchMedia("(min-width: 700px) and (min-height: 500px)"), matchMedia("(min-width: 1100px) and (min-height: 500px)")];
const useSize = () => useSyncExternalStore((f) => { SIZE.forEach((m) => m.addEventListener("change", f)); return () => SIZE.forEach((m) => m.removeEventListener("change", f)); }, () => (SIZE[1].matches ? 2 : SIZE[0].matches ? 1 : 0));
const wideNow = () => SIZE[0].matches;
/** 서버와 같은 순서: 마지막에 내렸거나 저장한 것부터. */
const order = (x: Item[]) => [...x].sort((a, b) => (b.brewed ?? b.saved) - (a.brewed ?? a.saved));
const AI: Record<string, string> = { gemini: "Google Gemini", azure: "Azure OpenAI" };

export function App() {
  const [items, setItems] = useState<Item[]>(api.copy()), [sel, setSel] = useState<number | null>(null), [ri, setRi] = useState(0);
  const [text, setText] = useState(""), [sug, setSug] = useState<Brief[]>([]), [steps, setSteps] = useState<StepEvent[]>([]), [busy, setBusy] = useState(false), [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState(""), [brew, setBrew] = useState(false), [sheet, setSheet] = useState<"link" | "log" | "gear" | null>(null), [own, setOwn] = useState(gear), [undo, setUndo] = useState<Item | null>(null), [note, setNote] = useState(""), [st, setSt] = useState<Status | null>(null), [shot, setShot] = useState(""), [fresh, setFresh] = useState<number[]>([]), [gone, setGone] = useState(false), [paired, setPaired] = useState(false), [seek, setSeek] = useState(false);
  const ctl = useRef<AbortController | null>(null), cam = useRef<HTMLInputElement>(null), askedBack = useRef(false), stop = useRef(() => {}), undoTimer = useRef(0), detail = useRef<HTMLElement>(null), asked = useRef("");
  // 지난번에 내린 원두가 맨 앞이다. 넓은 화면에서는 고르지 않아도 그 원두의 추출법을 펼쳐 둔다
  const last = items.reduce<Item | null>((m, i) => (i.brewed && i.brewed > (m?.brewed ?? 0) ? i : m), null), shelf = last ? [last, ...items.filter((i) => i !== last)] : items;
  const up = useUpdate(), install = useInstall();
  const size = useSize(), open_ = items.find((i) => i.item === sel) ?? null, item = open_ ?? (size && !res && !busy ? shelf[0] ?? null : null), at = open_ ? ri : item ? api.pick(item.card) : 0, recipe = item?.card.recipes[Math.min(at, item.card.recipes.length - 1)];

  const checkPair = () => api.isLinked().then(setPaired).catch(() => {});
  useEffect(() => { api.loadShelf().then((i) => { setItems(i); checkPair(); }).catch((e) => (api.lost(e) ? setGone(true) : setErr(e.message))); api.status().then(setSt).catch(() => {}); }, []);
  useEffect(() => { if (text.trim().length < 2 || busy || text === asked.current) {   // 방금 찾은 글자로는 추천을 다시 열지 않는다
     setSug([]); return; } const c = new AbortController(), id = setTimeout(() => api.suggest(text, c.signal).then(setSug).catch(() => {}), 160); return () => { clearTimeout(id); c.abort(); }; }, [text, busy]);

  useEffect(() => { if (!note) return; const id = setTimeout(() => { setNote(""); setFresh([]); }, fresh.length ? 6000 : 3000); return () => clearTimeout(id); }, [note]);

  useEffect(() => { tint(); ready(); }, []);
  useEffect(() => () => URL.revokeObjectURL(shot), [shot]);

  // 웹과 앱이 같은 원두함을 쓴다. 3초마다, 그리고 화면으로 돌아올 때 다른 기기에서 바뀐 것을 가져온다. 찾거나 내리는 동안은 건드리지 않는다
  const hold = useRef(false), turn = useRef(0), quiet = useRef(false); hold.current = busy || brew;
  quiet.current = wideNow() && !sel && !res && !err && !sheet && !undo && !busy && !brew && !text.trim();   // PC에서 아무것도 하지 않는 중인가
  useEffect(() => { turn.current++; }, [busy, brew, undo]);
  useEffect(() => {
    const pull = async () => {
      if (document.hidden || hold.current) return; const t = turn.current;
      try {
        const now = await api.peek(), old = api.copy(); setGone(false); if (hold.current || t !== turn.current || JSON.stringify(now) === JSON.stringify(old)) return;
        api.keep(now); setItems(now); checkPair(); const add = now.filter((i) => !old.some((o) => o.item === i.item));
        if (add.length === 1 && quiet.current) { setSel(add[0].item); setRi(api.pick(add[0].card)); if (detail.current) detail.current.scrollTop = 0; setNote(`다른 기기에서 찾은 ‘${add[0].card.bean.name_ko}’ 원두를 열었습니다`); }   // 폰에서 찍으면 PC에 바로 펼쳐진다
        else if (add.length) { setFresh(add.map((i) => i.item)); setNote(add.length === 1 ? `다른 기기에서 ‘${add[0].card.bean.name_ko}’ 원두가 들어왔습니다` : `다른 기기에서 원두 ${add.length}개가 들어왔습니다`); }
      } catch (e) { if (api.lost(e)) setGone(true); /* 끊겨 있으면 다음에 다시 */ }
    };
    const id = setInterval(pull, 3000); document.addEventListener("visibilitychange", pull); return () => { clearInterval(id); document.removeEventListener("visibilitychange", pull); };
  }, []);

  async function go(p: { text?: string; image?: File; chosen?: string }) {
    ctl.current?.abort(); const c = (ctl.current = new AbortController());
    asked.current = p.text ?? ""; setBusy(true); setErr(""); setRes(null); setSteps([]); setSug([]); setSel(null); setSeek(false); (document.activeElement as HTMLElement | null)?.blur?.(); setShot(p.image ? URL.createObjectURL(p.image) : "");
    try {
      await settle(); const r = await api.find({ ...p, askedBack: askedBack.current }, (s) => setSteps((x) => [...x, s]), c.signal);
      askedBack.current = r.type === "back";
      if (r.type === "saved") {
        setItems(await api.loadShelf()); setText(""); if (c.signal.aborted) return;
        setNote(r.existing ? "이미 원두함에 있는 원두입니다" : "원두함에 저장했습니다");
        open(r.item, r.card);
      } else setRes(r);
    } catch (e) { if (!c.signal.aborted) setErr((e as Error).message); }
    finally { if (ctl.current === c) setBusy(false); }
  }
  function open(id: number, card = items.find((i) => i.item === id)?.card) { setSel(id); setRi(card ? api.pick(card) : 0); setRes(null); setErr(""); requestAnimationFrame(() => { detail.current?.focus({ preventScroll: true }); if (detail.current) detail.current.scrollTop = 0; if (!wideNow()) scrollTo({ top: 0 }); }); }
  const submit = (e: FormEvent) => { e.preventDefault(); if (text.trim()) go({ text }); };
  const back = () => { setSel(null); setRes(null); setErr(""); setSteps([]); askedBack.current = false; };

  const shut = () => { setSeek(false); setText(""); (document.activeElement as HTMLElement | null)?.blur?.(); };
  const leave = () => { ctl.current?.abort(); setBusy(false); back(); };
  onGiven((p) => { setBrew(false); setSheet(null); go(p); });
  onBack(() => { if (brew) stop.current(); else if (sheet) setSheet(null); else if (seek) shut(); else if (open_ || res || busy) leave(); else return false; return true; });

  // 지우기는 묻지 않고 바로 하되 6초 동안 되돌릴 수 있다. 화면을 벗어나거나 다른 일을 시작하면 그때 확정한다
  function remove(i: Item) { settle(); api.drop(i); put(items.filter((y) => y.item !== i.item)); setSel(null); setUndo(i); undoTimer.current = window.setTimeout(settle, 6000); }
  const put = (x: Item[]) => { api.keep(x); setItems(x); };
  function settle() { clearTimeout(undoTimer.current); setUndo(null); return api.dropNow().catch(() => {}); }
  function restore() { clearTimeout(undoTimer.current); const u = undo; setUndo(null); if (!u) return; api.undrop(u); put(order([u, ...items.filter((y) => y.item !== u.item)])); }
  useEffect(() => { const f = () => { if (document.hidden) settle(); }; document.addEventListener("visibilitychange", f); return () => document.removeEventListener("visibilitychange", f); }, []);

  const tap = (i: Item, brewNow = false) => { ctl.current?.abort(); setBusy(false); open(i.item); if (brewNow) setBrew(true); };
  const startBrew = () => { if (!item || !recipe) return; api.remember(item.card, recipe); setSel(item.item); setRi(at); setBrew(true); };
  const none = !items.length, snap = () => cam.current?.click(), many = st ? `원두 ${st.beans.toLocaleString()}종에서 이름으로 찾기` : "원두 이름으로 찾기";

  return (
    <div className={`app ${none ? "first" : "home"} ${open_ || res || busy ? "with-detail" : ""}`}>
      <section className="left">
        <header className="top">{none || size ? <strong>Bean Archive</strong> : <h1>내 원두함</h1>}<button className="pill" onClick={() => { settle(); setSheet("link"); }}><Device />{paired ? "연결됨" : "기기 연결"}</button></header>
        {none && <><button className="find" type="button" onClick={snap} aria-label="원두 봉투 찍기" tabIndex={-1}><Frame /><Camera /></button>
          <div className="say"><h1>원두 봉투를 찍어 주세요</h1><p>로스터가 공개한 추출법을 찾아 드립니다</p></div></>}
        <div className="acts">
          <form className={`ask ${seek ? "open" : ""}`} onSubmit={submit} role="search" onKeyDown={(e) => e.key === "Escape" && shut()}>
            <div className="row"><button className="ic shut" type="button" onClick={shut} aria-label="찾기 닫기"><Back /></button>
              <label className="field"><Search /><span className="sr">원두 이름으로 찾기</span><input id="q" value={text} onFocus={() => setSeek(true)} onChange={(e) => setText(e.target.value)} placeholder={none || size || seek ? many : "이름으로 찾기"} autoComplete="off" enterKeyHint="search" maxLength={120} /></label>
              {text.trim() && <button className="main" type="submit">찾기</button>}</div>
            {sug.length > 0 && <ul className="sug">{sug.map((s) => <li key={s.id}><Tile name={s.name_ko} who={s.roaster_ko} how={`${sale(s)}, ${methods(s)}`} onClick={() => go({ chosen: s.id })} /></li>)}</ul>}
            {seek && !sug.length && <p className="tip">로스터나 원두 이름을 두 글자 이상 적어 주세요</p>}
          </form>
          <button className={none ? "main big" : "main line"} type="button" onClick={snap}>{size === 2 ? <><Photo />봉투 사진 올리기</> : <><Camera />봉투 찍기</>}</button>
          <input ref={cam} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) go({ image: f }); }} />
        </div>
        {err && !open_ && <p className="err" role="alert">{err}</p>}
        {gone && <div className="err" role="alert">이 기기의 원두함을 서버에서 찾을 수 없습니다.<button className="quiet" onClick={() => api.renew().then((i) => { setItems(i); setGone(false); setErr(""); }).catch((e) => setErr(e.message))}>새 원두함으로 시작</button></div>}
        {!none && <>{!!size && <h2 className="mine">내 원두함 <span>{items.length}</span></h2>}<ul className="shelf">{shelf.map((i) => { const b = i.card.bean, r = i.card.recipes[api.pick(i.card)], me = { name: b.name_ko, who: b.roaster_ko, how: brief(r), fresh: fresh.includes(i.item), onClick: () => tap(i) };
            if (size || i !== last) return <li key={i.item}><Tile {...me} on={!!size && i === item} /></li>;
            const now = canBrew(r); return (
            <li key={i.item} className="last"><Tile {...me} who={`${b.roaster_ko}, ${day(i.brewed!)} 내림`} /><button className="main now" onClick={() => tap(i, now)} aria-label={now ? `${b.name_ko} 바로 내리기` : undefined}>{now ? "바로 내리기" : "추출법 보기"}</button></li>); })}</ul></>}
        <footer className="foot">{!none && <button className="ag" onClick={() => setSheet("gear")}>내 장비</button>}{install && <button className="ag" onClick={install}>앱으로 설치</button>}{up.apk && <a className="ag" href="/app/bean-archive.apk" download>APK 받기</a>}{!none && !size && <button className="ag" onClick={() => setSheet("log")}>에이전트가 찾은 과정</button>}
          {st && <p>로스터 {st.roasters}곳의 원두 {st.beans.toLocaleString()}종에서 찾습니다. 이 중 {st.kr_beans}종은 한국 로스터의 원두입니다.</p>}
          {st && st.ai.length > 0 && <p>봉투 사진은 {st.ai.map((a) => AI[a]).join("나 ")}로 보내 글자를 읽고, 이 서버에는 저장하지 않습니다.{st.ai.includes("gemini") && " 구글이 서비스 개선에 쓸 수 있으니 봉투만 나오게 찍어 주세요."}</p>}
          {iphone && <p>사파리의 공유 단추에서 ‘홈 화면에 추가’를 누르면 앱처럼 쓸 수 있습니다.</p>}
        </footer>
      </section>

      <section className="right" ref={detail} tabIndex={-1} aria-live="polite">
        {(res || busy) && <button className="ic back" onClick={leave} aria-label={busy ? "그만 찾기" : "원두함으로"}>{busy ? <Close /> : <Back />}</button>}
        {busy && <Finding steps={steps} shot={shot} />}
        {res && res.type !== "saved" && <Answer res={res} onLog={() => setSheet("log")} onChoose={(id) => go({ chosen: id })} onPhoto={snap} onType={() => { back(); setTimeout(() => document.getElementById("q")?.focus()); }} />}
        {item && recipe && !busy && <Detail key={item.item} item={item} r={recipe} ri={at} setRi={(n) => { setSel(item.item); setRi(n); }} onBack={leave} onBrew={startBrew} onRemove={() => remove(item)} onLog={() => setSheet("log")} own={own} onGear={() => setSheet("gear")} />}
      </section>

      {brew && item && recipe && <Brew item={item} recipe={recipe} stop={stop} onClose={() => setBrew(false)} onHome={() => { setBrew(false); back(); scrollTo(0, 0); }} onDone={() => { const t = Date.now() / 1000; setItems((x) => { const n = order(x.map((y) => (y.item === item.item ? { ...y, brewed: t, brews: y.brews + 1 } : y))); api.keep(n); return n; }); api.brewed(item).catch(() => {}); }} />}
      {sheet === "link" && <LinkSheet count={paired ? items.length : null} onClose={() => setSheet(null)} onLinked={(i) => { if (i) setItems(i); else api.loadShelf().then(setItems).catch(() => {}); back(); setSheet(null); checkPair(); setNote("기기를 연결했습니다"); }} />}
      {sheet === "gear" && <GearSheet own={own} set={(g) => { setGear(g); setOwn(g); }} onClose={() => { setSheet(null); if (open_) setRi(api.pick(open_.card)); }} />}
      {sheet === "log" && <LogSheet onClose={() => setSheet(null)} />}
      {note && !undo && <div className="toast note" role="status">{note}</div>}
      {up.state && !undo && !note && !brew && !busy && !seek && <div className="toast" role="status"><span>{up.text}</span>{up.state !== "doing" && <><button onClick={up.go}>{up.state === "ready" ? "업데이트" : "다시 하기"}</button><button onClick={up.later}>나중에</button></>}</div>}
      {undo && <div className="toast" role="status"><span>‘{undo.card.bean.name_ko}’ 원두를 지웠습니다</span><button onClick={restore}>되돌리기</button></div>}
    </div>
  );
}

// 에이전트가 거치는 단계. 어떤 도구의 소식인지로 지금 어디인지 안다
const AT: Record<string, number> = { read_bag: 0, search_bean: 0, ask_ai: 0, guard: 0, fallback: 0, get_recipe: 1, check_recipe: 1, save_to_shelf: 2 };

/** 원두 한 칸: 이름, 로스터, 추출법 한 줄. 원두함, 예시, 추천, 고르기에 모두 쓴다. */
function Tile({ name, who, how, on, fresh, onClick }: { name: string; who: string; how: string; on?: boolean; fresh?: boolean; onClick: () => void }) {
  return <button type="button" className={`t ${on ? "on" : ""} ${fresh ? "fresh" : ""}`} aria-current={on || undefined} onClick={onClick}><b className="n">{name}</b><span className="p">{who}</span><span className="h">{how}</span></button>;
}
/** 추출법 한 줄: 하리오 V60, 원두 18g, 물 280g */
const brief = (r: Recipe) => [toolName(r), ...facts(r).slice(0, 2).map((f) => `${f.k} ${f.v}${f.u}`)].join(", ");
const Frame = () => <><i className="c a" /><i className="c b" /><i className="c d" /><i className="c e" /></>;

/** 찾는 동안: 찍은 사진과 에이전트가 하는 일. */
function Finding({ steps, shot }: { steps: StepEvent[]; shot: string }) {
  const said: Record<number, string> = {}; let at = 0; for (const s of steps) { const k = AT[s.tool ?? ""] ?? at; said[k] = s.text; at = Math.max(at, k); }
  const plan = [shot ? ["봉투를 읽는 중", "봉투를 읽었습니다"] : ["원두를 찾는 중", "원두를 찾았습니다"], ["공식 추출법을 찾는 중", "공식 추출법을 찾았습니다", "공식 추출법 찾기"], ["원두함에 저장하는 중", "원두함에 저장했습니다", "원두함에 저장"]];
  return <div className={`finding ${shot ? "photo" : ""}`}>{shot && <div className="find" aria-hidden="true"><Frame /><img src={shot} alt="" /></div>}
    <ol>{plan.map(([doing, did, todo], i) => <li key={i} className={i < at ? "ok" : i === at ? "now" : ""}>{i < at ? <Check /> : <i className={i === at ? "spin" : "dot"} />}<div><b>{i < at ? did : i === at ? doing : todo}</b>{said[i] && i < 2 && <small>{said[i].replace(/^숫자를 검산했습니다\. /, "")}</small>}</div></li>)}</ol></div>;
}

function Answer({ res, onLog, onChoose, onPhoto, onType }: { res: Exclude<Result, { type: "saved" }>; onLog: () => void; onChoose: (id: string) => void; onPhoto: () => void; onType: () => void }) {
  const how = <button className="ag" onClick={onLog}>에이전트가 찾은 과정</button>;
  if (res.type === "choose") return <div className="answer"><h2>{res.candidates.length === 1 ? "이 원두가 맞나요?" : "어떤 원두인가요?"}</h2><ul className="pick">{res.candidates.map((c) => <li key={c.id}><Tile name={c.name_ko} who={c.roaster_ko} how={[c.process, sale(c)].filter(Boolean).join(", ")} onClick={() => onChoose(c.id)} /></li>)}</ul><button className="quiet" onClick={onType}>다른 이름으로 찾기</button><br />{how}</div>;
  if (res.type === "back") return <div className="answer"><h2>{res.text}</h2><div className="do"><button className="main" onClick={onPhoto}>이름 있는 면 찍기</button><button className="quiet" onClick={onType}>이름으로 찾기</button></div>{how}</div>;
  if (res.type === "none") {
    const q = res.query.length > 24 ? res.query.slice(0, 24) + "…" : res.query, refs = res.refs ?? [], same = new Set(refs.map((c) => c.why?.join(", "))).size === 1 && refs[0].why?.join(", ");
    return <div className="answer"><h2>{!refs.length ? res.text : q ? `‘${q}’ 원두의 공식 추출법을 찾지 못했습니다` : "이 원두의 공식 추출법을 찾지 못했습니다"}</h2><p>봉투 뒷면에 추출법이 적혀 있으면 그 면을 찍어 주세요.</p>
      <div className="do"><button className="main" onClick={onPhoto}>봉투 뒷면 찍기</button><button className="quiet" onClick={onType}>다른 이름으로 찾기</button></div>
      {refs.length > 0 && <><h3>비슷한 원두는 이렇게 내립니다</h3><p>이 원두의 공식 추출법은 아닙니다.{same && ` 모두 ${same} 원두입니다.`}</p>
        <ul className="refs">{refs.map((c) => <li key={c.id}><div><b>{c.name_ko}</b><span>{c.roaster_ko}{!same && c.why?.length ? `. 같은 점: ${c.why.join(", ")}` : ""}</span>{c.recipe && <><strong>{toolName(c.recipe)}</strong><span className="nums">{facts(c.recipe).map((f) => `${f.k} ${f.v}${f.u}`).join(", ")}</span>{c.recipe.note && <span>{polite(c.recipe.note)}</span>}</>}</div></li>)}</ul></>}{how}</div>;
  }
  return <div className="answer"><h2>{res.text}</h2><div className="do"><button className="main" onClick={onType}>이름으로 찾기</button></div></div>;
}

/** 산지나 가공방식. 판매 페이지를 확인했는데 없으면 빈칸 대신 없다고 적는다. */
function about(b: Item["card"]["bean"], k: "origin" | "process") {
  if (b[k]) return b.partial?.includes(k) ? `${b[k]} (일부만 공개)` : "";   // 머리에 이미 나온 것은 되풀이하지 않는다
  return b.unstated?.includes(k) ? "판매 페이지에 적혀 있지 않음" : "";
}

/** 도구 단추 위의 한 줄. 왜 이 추출법이 펼쳐졌는지 말한다. */
const WHY = ["내 도구에 맞는 추출법입니다", "로스터가 드리퍼 종류를 밝히지 않은 추출법입니다", "내 도구와 모양이 비슷한 도구의 추출법입니다"];

function Detail({ item, r, ri, setRi, onBack, onBrew, onRemove, onLog, own, onGear }: { item: Item; r: Recipe; ri: number; setRi: (n: number) => void; onBack: () => void; onBrew: () => void; onRemove: () => void; onLog: () => void; own: Gear; onGear: () => void }) {
  const { bean: b, source: s, recipes } = item.card, go = canBrew(r), first = useRef(ri), [all, setAll] = useState(false), from = r.source?.url ?? s.url, buy = b.country === "KR" && !b.ended, sum = differs(r), bloom = sum && r.steps[0].label.includes("뜸") && Math.abs(r.steps[r.steps.length - 1].to_g - r.steps[0].to_g - r.water_g!) < 0.5 ? r.steps[0].to_g : 0, esp = r.method === "espresso", drawn = !!r.evidence?.startsWith("[상세 이미지]"), kept = (ri > 0 || own.tools.length > 0) && ri === first.current && ri === api.used(item.card);
  const right = best(item.card, own), why = kept ? "지난번에 쓴 도구로 열었습니다" : !own.tools.length ? "가진 도구를 고르세요" : right < 0 ? "내 도구의 추출법은 없습니다" : ri === right ? WHY[fit(r, own)] : "다른 도구의 추출법을 보고 있습니다";
  const mine = inMine(r, own.grinder), films = videosFor(item.card, r);
  const src = r.mode === "source", table = !src && r.steps.length > 0, plain = !src && !table, note = extra(r), few = recipes.length > 6 && !all && ri < 5, len = b.name_ko.length;
  return (
    <article className={`detail ${plain ? "plain" : ""}`}>
      <div className="bar"><button className="ic" onClick={onBack} aria-label="원두함으로"><Back /></button><button className="ic remove" onClick={onRemove} aria-label="원두함에서 지우기" title="원두함에서 지우기"><Trash /></button></div>
      <header className="id"><p className="who">{b.roaster_ko}{b.country && b.country !== "KR" ? `, ${country[b.country]}` : ""}</p><h1 className={len > 16 ? "long" : len > 8 ? "mid" : ""}>{b.name_ko}</h1>{b.origin && <p>{b.origin}</p>}<button className="ag" onClick={onLog}>에이전트가 찾은 과정</button></header>
      <div className="info">
        {recipes.length > 1 && <><div className="hd"><h2 className="ask-tool">{why}</h2><button className="quiet" onClick={onGear}>내 장비</button></div>
          <div className="tabs" role="group" aria-label="추출 도구">{recipes.map((x, i) => (few && i > 4 ? null : <button key={i} aria-pressed={i === ri} onClick={() => setRi(i)}><span>{toolName(x, recipes)}</span></button>))}{few && <button onClick={() => setAll(true)}><span>도구 {recipes.length - 5}개 더</span></button>}</div></>}
        <div className="hd"><h2>{trust(item.card, r)}</h2>{from && <a href={from} target="_blank" rel="noreferrer noopener">원문 보기<Out /></a>}</div>
        {src && <div className="conflict"><h3>{bloom ? `총량에 뜸 ${bloom}g이 들어가는지 적혀 있지 않습니다` : sum ? "로스터가 적은 물의 양이 서로 다릅니다" : r.problems?.[0]?.includes("범위") ? "로스터 원문에 보통과 다른 숫자가 있습니다" : "로스터 원문의 숫자가 서로 다릅니다"}</h3><p>{bloom ? `뜸을 빼고 더하면 ${r.water_g}g, 넣으면 ${r.steps[r.steps.length - 1].to_g}g입니다. 그래서 물 붓기는 안내하지 않습니다.` : sum ? "어느 쪽이 맞는지 알 수 없어 물 붓기는 안내하지 않습니다." : `${r.problems?.[0]} 그래서 ${esp ? "시간은 재 드리지" : "물 붓기는 안내하지"} 않습니다.`} {drawn ? "‘원문 보기’에서 로스터의 그림을 확인해 주세요." : "아래 원문을 보고 내려 주세요."}</p></div>}
        <dl className={`facts ${facts(r).length > 3 ? "four" : ""}`}>{facts(r).map((f) => <div key={f.k}><dt>{sum && f.k === "물" ? "물(적힌 총량)" : f.k}</dt><dd>{f.v}<u>{f.u}</u></dd></div>)}</dl>
        {recipes.length === 1 && r.tool && <p className="grind"><span>도구</span>{toolName(r)}</p>}
        {recipes.length === 1 && own.tools.length > 0 && right < 0 && <p className="hint in">내 도구의 추출법은 없습니다</p>}
        {r.grind && <p className="grind"><span>분쇄</span>{r.grind}</p>}
        {mine && <><p className="grind"><span>내 그라인더</span>{mine.name}: {mine.set}</p>{mine.note && <p className="hint in">{mine.note}</p>}</>}
        {!own.grinder && convertible(r) && <button className="quiet in" onClick={onGear}>내 그라인더 눈금으로 보기</button>}
        {src && <>{sum && <SumChart r={r} bloom={!!bloom} />}<figure className="said"><figcaption>{drawn ? "로스터 그림에서 옮긴 글" : "로스터 원문"}</figcaption><blockquote>{r.evidence?.replace("[상세 이미지] ", "").split(" / ").filter((l, i, x) => l !== x[i - 1]).join("\n")}</blockquote></figure></>}
        {table && <><Plan r={r} /><Pours r={r} /></>}
        {note && <p className={plain ? "txt" : "how"}>{note}</p>}
        {r.mode === "steps" && <p className="hint">로스터가 시각을 다 적지 않아, 물이 빠지면 직접 다음으로 넘깁니다</p>}{plain && !esp && !note && <p className="hint">로스터가 나눠 붓는 방법은 적지 않았습니다</p>}
        {go && <div className="go"><button className="main big" onClick={onBrew}>{plain && !esp ? "시간 재기" : "추출 시작"}</button></div>}
        {films.length > 0 && <section className="films"><h2>공식 추출 영상</h2><ul>{films.map((f) => <li key={f.id}><a href={`https://www.youtube.com/watch?v=${f.id}`} target="_blank" rel="noreferrer noopener"><Play /><span><b>{f.title}</b><small>{f.by}</small></span><Out /></a></li>)}</ul></section>}
        <dl className="more">
          {b.name !== b.name_ko && <div><dt>원래 이름</dt><dd lang="en">{b.name}</dd></div>}{b.kind && <div><dt>종류</dt><dd>{b.kind}</dd></div>}{b.process && !about(b, "process") && <div><dt>가공</dt><dd>{b.process}</dd></div>}{(["origin", "process"] as const).map((k) => about(b, k) && <div key={k}><dt>{k === "origin" ? "산지" : "가공"}</dt><dd>{about(b, k)}</dd></div>)}{b.notes && <div><dt>맛</dt><dd>{b.notes}</dd></div>}
        </dl>
        <div className="trust"><p>{r.source && <>추출법은 {r.source.label}에서 확인했습니다. </>}{r.source ? `원두 정보는 ${s.label}에서 ` : `${s.label}에서 `}{date(s.checked)}에 확인했습니다.{b.ended ? " 지금은 품절이거나 판매가 끝난 원두입니다." : b.country === "KR" && s.url ? " 한국에서 살 수 있는 원두입니다." : ""}</p>
          {s.url && (buy || s.url !== from) && <p><a className="main line" href={s.url} target="_blank" rel="noreferrer noopener">{buy ? "파는 곳에서 보기" : "원두 정보 보기"}<Out /></a></p>}</div>
      </div>
    </article>
  );
}

function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const d = useRef<HTMLDialogElement>(null); useEffect(() => { d.current?.showModal(); }, []);
  return <dialog ref={d} className="sheet" onClose={onClose} onClick={(e) => e.target === d.current && d.current?.close()}><div><header><h2>{title}</h2><button className="ic" onClick={() => d.current?.close()} aria-label="닫기"><Close /></button></header>{children}</div></dialog>;
}

/** 내 장비. 누르는 대로 저장한다. 그라인더는 하나, 도구는 여러 개. */
function GearSheet({ own, set, onClose }: { own: Gear; set: (g: Gear) => void; onClose: () => void }) {
  const flip = (id: string) => set({ ...own, tools: own.tools.includes(id) ? own.tools.filter((t) => t !== id) : [...own.tools, id] });
  return <Sheet title="내 장비" onClose={onClose}><p>가진 도구의 추출법을 먼저 펼치고, 분쇄도를 내 그라인더 눈금으로도 보여 줍니다.</p>
    <h3>추출 도구(여러 개)</h3><div className="tabs" role="group" aria-label="추출 도구">{TOOLS.map((t) => <button key={t.id} aria-pressed={own.tools.includes(t.id)} onClick={() => flip(t.id)}><span>{t.name}</span></button>)}</div>
    <h3>그라인더(하나)</h3><div className="tabs" role="group" aria-label="그라인더">{GRINDERS.map((g) => <button key={g.id} aria-pressed={own.grinder === g.id} onClick={() => set({ ...own, grinder: own.grinder === g.id ? null : g.id })}><span>{g.name}</span></button>)}</div>
    <p className="hint">누르면 바로 이 기기에 저장됩니다. 로스터가 적은 숫자는 바꾸지 않습니다.</p></Sheet>;
}

/** 웹과 앱 연결. 번호를 보여 주는 쪽과 넣는 쪽 가운데 어느 쪽이어도 된다. 둘의 원두가 합쳐지고, 그 뒤로는 저절로 맞춰진다. */
function LinkSheet({ count, onClose, onLinked }: { count: number | null; onClose: () => void; onLinked: (i?: Item[]) => void }) {
  const [pin, setPin] = useState(""), [e, setE] = useState(""), [n, setN] = useState(0), [m, setM] = useState("");
  useEffect(() => { let on = true, end = 0; setE("");
    api.link().then((r) => { if (on) { setPin(r.pin); end = window.setTimeout(() => setN((x) => x + 1), r.seconds * 1000); } }).catch((x) => on && setE(x.message));
    return () => { on = false; clearTimeout(end); }; }, [n]);
  useEffect(() => { if (!pin) return; const id = setInterval(() => api.linked(pin).then((r) => r.used && onLinked()).catch(() => {}), 1500); return () => clearInterval(id); }, [pin]);
  return <Sheet title="기기 연결" onClose={onClose}>{count != null ? <p>다른 기기와 원두 {count}개를 함께 보고 있습니다. 기기를 더 연결하려면 번호를 넣어 주세요.</p> : <p>웹과 앱에서 같은 원두함을 봅니다. <b>둘 중 한 기기에서만</b> 번호를 넣으면 두 기기의 원두가 하나로 합쳐집니다.</p>}
    <h3>이 기기의 번호</h3>
    {e ? <p role="alert">{e}</p> : <p className="code" aria-label={`연결 번호 ${pin}`}>{pin ? `${pin.slice(0, 3)} ${pin.slice(3)}` : "··· ···"}</p>}
    <p className="hint">10분 안에 한 번만 쓸 수 있는 번호입니다.</p>
    <Join id="pin" label="또는 다른 기기에 나온 번호 넣기" size={6} go="연결하기" onDone={onLinked} />
    <p className="hint">연결한 뒤에는 한쪽에서 저장하거나 지우면 다른 쪽도 10초 안에 바뀝니다.</p>
    <details><summary>기기를 바꾸거나 잃어버릴 때</summary><p>이 보관 코드를 적어 두면 새 기기에서 원두함을 다시 열 수 있습니다. 누구나 이 코드로 원두함을 열 수 있으니 남에게 보여 주지 마세요.</p><p className="code small">{api.code()}</p><button className="quiet" onClick={() => navigator.clipboard?.writeText(api.code() ?? "").then(() => setM("보관 코드를 복사했습니다"))}>코드 복사</button>{m && <p role="status">{m}</p>}
      <Join id="key" label="적어 둔 보관 코드 넣기" size={12} go="원두함 열기" onDone={onLinked} /></details></Sheet>;
}
function Join({ id, label, size, go, onDone }: { id: string; label: string; size: 6 | 12; go: string; onDone: (i: Item[]) => void }) {
  const [v, setV] = useState(""), [e, setE] = useState(""), [busy, setBusy] = useState(false), k = v.replace(size === 6 ? /\D/g : /[^A-Za-z0-9]/g, "");
  async function send(key: string) { setBusy(true); setE(""); try { onDone(await api.join(key)); } catch (y) { setE((y as Error).message); setBusy(false); } }
  return <form onSubmit={(x) => { x.preventDefault(); if (k.length === size && !busy) send(k); }}><label htmlFor={id}>{label}</label><div className="row"><input id={id} value={v} onChange={(x) => { const t = x.target.value, d = t.replace(/\D/g, ""); setV(t); setE(""); if (size === 6 && d.length === 6 && d !== k && !busy) send(d); }} inputMode={size === 6 ? "numeric" : "text"} placeholder={size === 6 ? "000 000" : "ABCD-EFGH-JKLM"} autoComplete="off" autoCapitalize="characters" maxLength={size + 3} aria-describedby={e ? `${id}-e` : undefined} /><button className="main" type="submit" disabled={k.length !== size || busy}>{busy ? "연결하는 중" : go}</button></div>{e && <p id={`${id}-e`} role="alert" className="err">{e}</p>}</form>;
}

const RESULT: Record<string, string> = { saved: "저장", choose: "고르기", back: "뒷면 요청", none: "공식 추출법 없음", error: "중단" };
const TOOL: Record<string, string> = { search_bean: "찾기", get_recipe: "추출법", check_recipe: "검산", find_similar: "비슷한 원두", save_to_shelf: "저장", ask_ai: "AI", read_bag: "사진", guard: "확인", fallback: "전환" };
/** 기록의 제목은 원두 이름이다. 가져오거나 찾은 이름, 없으면 봉투에서 읽은 이름. */
const named = (r: RunLog) => { for (const t of ["get_recipe", "search_bean", "read_bag"]) { const m = r.steps.findLast((s) => s.tool === t && /‘.+’/.test(s.text))?.text.match(/‘(.+)’/)?.[1]; if (m && m !== "제품 이름 없음") return m; } return ""; };
function LogSheet({ onClose }: { onClose: () => void }) {
  const [l, setL] = useState<RunLog[] | null>(null), [e, setE] = useState(""); useEffect(() => { api.runs().then(setL).catch((x) => setE(x.message)); }, []);
  const how = (r: RunLog) => `${r.kind}${r.kind === "고르기" ? "" : "으로 찾기"}, ${RESULT[r.result] ?? r.result}`;
  return <Sheet title="에이전트가 찾은 과정" onClose={onClose}>{e && <p role="alert">{e}</p>}{l && !l.length && <p>아직 찾은 원두가 없습니다.</p>}<ul className="log">{l?.map((r) => <li key={r.id}><h3>{named(r) || how(r)}<span>{named(r) && `${how(r)}, `}{r.ms < 100 ? "0.1초 미만" : `${(r.ms / 1000).toFixed(1)}초`}, 도구 {r.tools}번, {AI[r.brain] ? `${AI[r.brain]} 토큰 ${r.tokens_in + r.tokens_out}` : "AI 없이 목록에서 처리"}</span></h3><ol>{r.steps.map((s, i) => <li key={i}>{s.tool && <code>{TOOL[s.tool] ?? s.tool} <small>{s.tool}</small></code>}{s.text}</li>)}</ol></li>)}</ul></Sheet>;
}
