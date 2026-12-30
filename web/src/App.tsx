import { bn, d, en, raw as typed, rn, swap, tr } from "./i18n";
import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import * as api from "./api";
import { Brew } from "./Brew";
import { onBack, onGiven, ready, tint } from "./device";
import { Back, Camera, Check, Close, Device, Out, Photo, Play, Search, Share, Trash } from "./icons";
import { differs, extra, Plan, Pours, SumChart } from "./Pour";
import { fits, follow, regrind, type Fitted } from "./adapt";
import { best, COMMON, COMMON_GRINDERS, fit, gear, setGear, TOOLS, type Gear, papered } from "./gear";
import { convertible, GRINDERS, inMine, usual } from "./grind";
import { videosFor } from "./videos";
import { inside, iphone, useInstall, useUpdate, useWebBack } from "./update";
import { called, moves, PAPERS, pending, plain, toGrind, tune } from "./tune";
import { best as bestGrind, ground, history, next as advice, plan, signs, telling } from "./coach";
import { dose, mineOf, mixed, modeOf, start, wrong, spotOf } from "./mine";
import { BackBar, Logs, Nav, Settings, WORD, type Tab } from "./Menu";
import { LastTaste, Left, LeftForm, MineSheet, MyGrind, ReportForm, Roasted, Jot } from "./Notes";
import { age, bare, canBrew, country, cups, date, day, facts, methods, polite, sale, toolName, trust } from "./format";
import type { Brief, Item, Log, Recipe, Result, StepEvent, Word } from "./types";

/** 0 휴대폰, 1 태블릿(원두함과 추출법을 나란히), 2 PC(여백과 글자를 넓게). style.css의 폭과 같다. */
const SIZE = [matchMedia("(min-width: 700px) and (min-height: 500px)"), matchMedia("(min-width: 1100px) and (min-height: 500px)")];
const useSize = () => useSyncExternalStore((f) => { SIZE.forEach((m) => m.addEventListener("change", f)); return () => SIZE.forEach((m) => m.removeEventListener("change", f)); }, () => (SIZE[1].matches ? 2 : SIZE[0].matches ? 1 : 0));
const wideNow = () => SIZE[0].matches;
/** 서버와 같은 순서: 마지막에 내렸거나 저장한 것부터. */
const order = (x: Item[]) => [...x].sort((a, b) => (b.brewed ?? b.saved) - (a.brewed ?? a.saved));

export function App() {
  const [saved, setItems] = useState<Item[]>(api.copy()), items = useMemo(() => saved.map(mixed), [saved]),   // saved: 서버와 같은 것, items: 나만의 레시피를 끼운 것
    [sel, setSel] = useState<number | null>(null), [ri, setRi] = useState(0);
  const [text, setText] = useState(""), [sug, setSug] = useState<Brief[]>([]), [steps, setSteps] = useState<StepEvent[]>([]), [busy, setBusy] = useState(false), [res, setRes] = useState<Result | null>(null);
  const [redo, setRedo] = useState<(() => void) | null>(null), [auto, setAuto] = useState(false), [err, setErr] = useState(""), [brew, setBrew] = useState(false), [sheet, setSheet] = useState<"link" | "gear" | "move" | "safe" | "find" | "mine" | "ios" | "left" | "logs" | "report" | null>(null), [own, setOwn] = useState(gear), [made, setMade] = useState<Fitted | null>(null), [undo, setUndo] = useState<Item | null>(null), [note, setNote] = useState(""), [shot, setShot] = useState(""), [fresh, setFresh] = useState<number[]>([]), [gone, setGone] = useState(false), [paired, setPaired] = useState(false), [seek, setSeek] = useState(false);
  const ctl = useRef<AbortController | null>(null), cam = useRef<HTMLInputElement>(null), askedBack = useRef(false), roast = useRef<string>(undefined), side = useRef<unknown>(undefined), stop = useRef(() => {}), undoTimer = useRef(0), detail = useRef<HTMLElement>(null), asked = useRef("");
  // 지난번에 내린 원두가 맨 앞이다. 넓은 화면에서는 고르지 않아도 그 원두의 추출법을 펼쳐 둔다
  // 다 마신 원두는 맨 아래로 내린다
  const empty = (i: Item) => cups(i.left, i.card.recipes[api.pick(i.card)]?.dose_g) === 0, last = items.reduce<Item | null>((m, i) => (i.brewed && !empty(i) && i.brewed > (m?.brewed ?? 0) ? i : m), null) ?? items.find((i) => !empty(i)), rest = items.filter((i) => i !== last), shelf = [...(last ? [last] : []), ...rest.filter((i) => !empty(i)), ...rest.filter(empty)];
  const up = useUpdate(), install = useInstall();
  const size = useSize(), open_ = items.find((i) => i.item === sel) ?? null, item = open_ ?? (size && !res && !busy ? shelf[0] ?? null : null), at = open_ ? ri : item ? api.pick(item.card) : 0, recipe = item?.card.recipes[Math.min(at, item.card.recipes.length - 1)];

  // 폰의 아래쪽 메뉴. 보던 자리를 기억해, 원두를 보고 돌아와도 목록의 그 자리로 온다. 키보드가 올라와 있는 동안은 숨긴다
  const [tab, setTab] = useState<Tab>("shelf"), spotY = useRef(0), [typing, setTyping] = useState(false), phone = !size && !!items.length, view = phone ? tab : "shelf";
  useEffect(() => { const v = window.visualViewport; if (!v) return; let w = 0, top = 0; const f = () => { if (v.width !== w) { w = v.width; top = 0; } top = Math.max(top, v.height); setTyping(v.height < top * 0.75); }; f(); v.addEventListener("resize", f); return () => v.removeEventListener("resize", f); }, []);
  const focus = () => requestAnimationFrame(() => { const q = document.getElementById("q"); q?.blur(); q?.focus(); });
  const goTab = (t: Tab) => { if (open_ || res || busy) leave(); if (t === tab && t !== "seek") return scrollTo({ top: 0, behavior: "smooth" }); setTab(t); setSeek(t === "seek"); if (t !== "seek") setText(""); scrollTo(0, 0); if (t === "seek") focus(); };

  const came = (r?: Joined) => { if (r) setItems(r.items); else api.loadShelf().then(setItems).catch(() => {}); setOwn(gear()); back(); setSheet(null); setGone(false); checkPair(); }, found = (r: Joined) => { came(r); setNote(tr`원두함을 되찾았습니다`); };
  const checkPair = () => api.isLinked().then(setPaired).catch(() => {});
  useEffect(() => { api.loadShelf().then((i) => { setItems(i); checkPair(); }).catch((e) => (!api.lost(e) ? setErr(e.message) : api.blank() ? api.renew().then(setItems).catch(() => setGone(true)) : setGone(true))); api.wake().catch(() => {}); }, []);
  useEffect(() => { if (text.trim().length < 2 || busy || text === asked.current) {   // 방금 찾은 글자로는 추천을 다시 열지 않는다
     setSug([]); return; } const c = new AbortController(), id = setTimeout(() => api.suggest(text, c.signal).then(setSug).catch(() => {}), 160); return () => { clearTimeout(id); c.abort(); }; }, [text, busy, seek]);

  useEffect(() => { if (!note) return; const id = setTimeout(() => { setNote(""); setFresh([]); setRedo(null); }, fresh.length || redo ? 6000 : 3000); return () => clearTimeout(id); }, [note]);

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
        if (add.length === 1 && quiet.current) { setSel(add[0].item); setRi(api.pick(add[0].card)); if (detail.current) detail.current.scrollTop = 0; setNote(tr`다른 기기에서 찾은 ‘${bn(add[0].card.bean)}’ 원두를 열었습니다`); }   // 폰에서 찍으면 PC에 바로 펼쳐진다
        else if (add.length) { setFresh(add.map((i) => i.item)); setNote(add.length === 1 ? tr`다른 기기에서 ‘${bn(add[0].card.bean)}’ 원두가 들어왔습니다` : tr`다른 기기에서 원두 ${add.length}개가 들어왔습니다`); }
      } catch (e) { if (api.lost(e)) setGone(true); /* 끊겨 있으면 다음에 다시 */ }
    };
    const id = setInterval(pull, 3000); document.addEventListener("visibilitychange", pull); return () => { clearInterval(id); document.removeEventListener("visibilitychange", pull); };
  }, []);

  async function go(p: { text?: string; image?: File; chosen?: string }) {
    spotY.current = 0; ctl.current?.abort(); const c = (ctl.current = new AbortController());
    asked.current = p.text ?? ""; setBusy(true); setErr(""); setRes(null); setSteps([]); setSug([]); setSel(null); setSeek(false); (document.activeElement as HTMLElement | null)?.blur?.(); setShot(p.image ? URL.createObjectURL(p.image) : "");
    try {
      await settle(); const r = await api.find({ ...p, askedBack: askedBack.current, roasted: roast.current, before: side.current }, (s) => setSteps((x) => [...x, s]), c.signal);
      askedBack.current = r.type === "back"; side.current = r.type === "saved" || r.type === "error" ? undefined : r.read ?? (p.image ? undefined : side.current);   // 사진을 찍고 직접 고르거나 이름을 적어 찾으면 그 봉투의 글을 함께 보낸다
      roast.current = r.type === "saved" ? undefined : r.roasted ?? roast.current;   // 고르거나 다른 면을 찍는 동안 앞에서 읽은 날짜를 잊지 않는다
      if (r.type === "saved") {
        const now = (await api.loadShelf()); setItems(now); setText(""); if (c.signal.aborted) return; setTab("shelf");
        if (!r.existing) setNote(tr`원두함에 저장했습니다`);
        const mine = now.find((i) => i.item === r.item); open(r.item, mine ? mixed(mine).card : r.card);
      } else setRes(r);
    } catch (e) { if (!c.signal.aborted) setErr((e as Error).message); }
    finally { if (ctl.current === c) setBusy(false); }
  }
  function open(id: number, card = items.find((i) => i.item === id)?.card) { side.current = undefined; setSel(id); setRi(card ? api.pick(card) : 0); setRes(null); setErr(""); requestAnimationFrame(() => { detail.current?.focus({ preventScroll: true }); if (detail.current) detail.current.scrollTop = 0; if (!wideNow()) scrollTo({ top: 0 }); }); }
  const submit = (e: FormEvent) => { e.preventDefault(); if (text.trim()) go({ text }); };
  const back = () => { setSel(null); setRes(null); setErr(""); setSteps([]); askedBack.current = false; side.current = roast.current = undefined; };

  const shut = () => { setSeek(false); setTab((t) => (t === "seek" ? "shelf" : t)); setText(""); (document.activeElement as HTMLElement | null)?.blur?.(); };
  const leave = () => { ctl.current?.abort(); setBusy(false); back(); if (!phone) return; if (tab === "seek") { asked.current = ""; setSeek(true); } else setText(""); const y = spotY.current; requestAnimationFrame(() => scrollTo(0, y)); };
  onGiven((p) => { setBrew(false); setSheet(null); go(p); });
  const free = !undo && !note && !brew && !busy && !seek && !sheet, news = !!up.state && free;   // 하던 일을 끊지 않는다
  const [risk, setRisk] = useState(false), warn = risk && free && !news && !open_ && !res && !gone, later = () => { api.asked(items.length); setRisk(false); };
  useEffect(() => { api.unsafe(items.length).then(setRisk).catch(() => {}); }, [items.length, paired, sheet]);
  onBack(() => { if (brew) stop.current(); else if (sheet) setSheet(null); else if (news) up.later(); else if (warn) later(); else if (seek) shut(); else if (open_ || res || busy) leave(); else if (view !== "shelf") goTab("shelf"); else return false; return true; });
  useWebBack(!!(brew || sheet || news || warn || seek || open_ || res || busy || view !== "shelf"));

  // 지우기는 묻지 않고 바로 하되 6초 동안 되돌릴 수 있다. 화면을 벗어나거나 다른 일을 시작하면 그때 확정한다
  function remove(i: Item) { settle(); api.drop(i); put(saved.filter((y) => y.item !== i.item)); setSel(null); setUndo(saved.find((y) => y.item === i.item) ?? null); undoTimer.current = window.setTimeout(settle, 6000); }
  const put = (x: Item[]) => { api.keep(x); setItems(x); };
  function settle() { clearTimeout(undoTimer.current); setUndo(null); return api.dropNow().catch(() => {}); }
  function restore() { clearTimeout(undoTimer.current); const u = undo; setUndo(null); if (!u) return; api.undrop(u); put(order([u, ...saved.filter((y) => y.item !== u.item)])); }
  useEffect(() => { const f = () => { if (document.hidden) settle(); }; document.addEventListener("visibilitychange", f); return () => document.removeEventListener("visibilitychange", f); }, []);

  // 원두마다 남기는 기록. 화면을 먼저 바꾸고, 보내는 일은 기기에 적어 둔 순서대로 한다
  const note_ = (id: number, v: Partial<Item>) => { turn.current++; setItems((x) => { const n = x.map((y) => (y.item === id ? { ...y, ...v } : y)); api.keep(n); return n; }); };
  const raw = (id: number) => live.current.find((y) => y.item === id)!;
  function setRoasted(i: Item, on: string) { note_(i.item, { roasted: on || null }); api.setRoasted(i, on).catch(() => {}); }
  function setLeft(i: Item, g: number | null) { note_(i.item, { left: g }); api.setLeft(i, g).catch(() => {}); setSheet(null); }
  function setTaste(i: Item, at: number, word: Word | "", tool: string) { note_(i.item, { tastes: [...(word ? [{ at, word, tool }] : []), ...(raw(i.item).tastes ?? []).filter((t) => t.at !== at)] }); api.setTaste(i, at, word, tool).catch(() => {}); }
  function setLog(i: Item, l: Log) { note_(i.item, { logs: [l, ...(raw(i.item).logs ?? []).filter((x) => x.at !== l.at)] }); api.setLog(i, l).catch(() => {}); }
  function setJot(i: Item, recipe: string, words: string) { const now = live.current.find((y) => y.item === i.item); if (!now) return; const { [recipe]: _, ...rest } = now.jots ?? {}; note_(i.item, { jots: words ? { ...rest, [recipe]: words } : rest }); api.setJot(i, recipe, words).catch(() => {}); }
  function setMine(i: Item, r: Recipe, drop = false) {
    const at_ = spotOf(r, i.card.recipes), memo = raw(i.item).jots?.[at_]; if (drop && memo) setJot(i, at_, "");
    setRedo(drop ? () => () => { setMine(i, r); if (memo) setJot(i, at_, memo); setNote(tr`되돌렸습니다`); } : null);   // 지운 것은 원두처럼 6초 동안 되돌릴 수 있다
    const old = raw(i.item).mine ?? [], one = { ...r, at: Date.now(), mode: modeOf(r) }, mine = drop ? old.filter((x) => x.base !== r.base) : old.some((x) => x.base === r.base) ? old.map((x) => (x.base === r.base ? one : x)) : [...old, one], card = mixed({ ...raw(i.item), mine }).card;
    note_(i.item, { mine }); api.setMine(i, mine).catch(() => {}); if (!drop) api.remember(card, one); setSel(i.item); setRi(drop ? Math.max(0, card.recipes.findIndex((x) => !x.own && mineOf(x, [...card.recipes, r]) === r)) : card.recipes.indexOf(one)); setSheet(null); setNote(drop ? tr`나만의 레시피를 지웠습니다` : tr`나만의 레시피를 저장했습니다`); requestAnimationFrame(() => document.activeElement === document.body && detail.current?.focus({ preventScroll: true }));   // 누른 단추가 사라져도 읽던 자리를 잃지 않게
  }

  // 보고 있는 추출법을 내 장비와 지난 맛에 맞춘다. 무엇을 바꿀지는 AI가 고르고, 닿지 못하면 규칙으로 고른다. 저장은 보고 나서 한다
  const [fitting, setFitting] = useState("");
  const live = useRef(saved), look = useRef<{ key: string; item?: number; recipe?: Recipe }>({ key: "" }), job = useRef(0), spot = `${item?.item ?? ""}|${at}|${brew}|${sheet ?? ""}|${busy}|${seek}|${!!res}`; live.current = saved; look.current = { key: spot, item: item?.item, recipe };
  useEffect(() => () => { job.current++; setFitting(""); }, [spot]);   // 기다리다 다른 화면으로 가면 늦게 온 답은 버린다. 다른 원두에 저장되거나 내리는 화면을 덮지 않게
  async function fix(i: Item, r: Recipe, f?: Fitted) {
    if (fitting) return;
    const all = i.card.recipes, x = f?.r ?? start(r, all), can = f?.way ? [] : moves(i, r, x, !f?.to), show = (m: Fitted | null) => { setSel(i.item); setRi(all.indexOf(r)); setMade(m); setSheet("mine"); };
    if (!f?.way && !can.length) return show(f ?? null);
    const mine = ++job.current; setFitting(f?.label ?? "taste");
    try {
      const got = await api.tune(i, f?.way ? start(r, all) : x, can, f?.way ? f.to : null, own).catch(() => null), led = f?.way && got?.way ? follow(r, all, own, f.to!, got.way) : null, b = led ?? f, from = b?.r ?? (f ? null : x);
      if (mine !== job.current) return;
      if (!from) return setNote(tr`지금은 맞추지 못했습니다. 잠시 뒤 다시 해 주세요`);
      const did = r.did ?? [], sent = got && tune(from, got.moves, own), y = sent ?? tune(from, plain(can, did), own);
      show({ to: f?.to ?? null, label: "", r: y?.r ?? from, said: [...(b?.said ?? []), ...(y?.said ?? [])], why: (f?.way ? led : sent) ? got!.why : null });   // 고른 대로 되지 않았으면 고른 까닭도 적지 않는다
    } finally { if (mine === job.current) setFitting(""); }
  }

  // 내 장비로 내리는 레시피를 추천받아 바로 저장하고 펼친다. 로스터의 추출법은 그대로 두고 그 옆에 붙는다
  const [asking, setAsking] = useState(false), [wish, setWish] = useState<{ item?: Item; name?: string; id?: string } | null>(null);   // wish: 장비를 고르고 나면 이어서 할 추천
  useEffect(() => { if (!wish || sheet) return; setWish(null); if (own.tools.length) { if (wish.item) advise(wish.item); else adviseNew(wish.name ?? "", wish.id); } }, [wish, sheet]);
  async function advise(i: Item) {
    if (asking) return; if (!own.tools.length) { setWish({ item: i }); return setSheet("gear"); }
    setAsking(true); setErr(""); const was = spot;
    try {
      const r = await api.advise({ bean: i.card.id, skip: (raw(i.item).mine ?? []).flatMap((x) => (x.base?.startsWith("method|") ? [x.base.slice(7)] : [])) }, own), { id, ...x } = r.recipe, now = live.current.find((y) => y.item === i.item), old = now?.mine ?? []; if (!now) return;   // 기다리는 동안 지운 원두
      let one: Recipe = { ...x, own: true, base: `method|${id}`, at: Date.now(), scope: "bean", shared_by: 1, evidence: "", why: r.why };
      if (own.dose && one.dose_g && one.dose_g !== own.dose && one.water_g) { const y = dose(one, own.dose, true, one); if (!wrong(y)) one = { ...y, why: tr`${r.why} 원두를 ${one.dose_g}g에서 ${own.dose}g으로 바꾸고 물도 같은 비율로 맞췄습니다.` }; }
      const [z, ground] = one.method === "filter" ? regrind({ ...one, own: undefined, dose_g: r.recipe.dose_g }, one, own, null, r.recipe.dose_g) : [one, null]; if (ground && !wrong(z)) one = { ...z, why: `${d(one.why)} ${ground}.` };
      const got = old.filter((y) => y.why), out = got.length > 4 && (got.find((y) => !now.jots?.[spotOf(y, old)]) ?? got[0]), mine = [...old.filter((y) => y !== out), one], card = mixed({ ...now, mine }).card, { key, item: seen, recipe: kept } = look.current;
      note_(i.item, { mine }); api.setMine(i, mine).catch(() => {});
      if (key === was) { api.remember(card, one); setSel(i.item); setRi(card.recipes.indexOf(one)); return; }
      if (seen === i.item && kept) { setSel(i.item); setRi(Math.max(0, card.recipes.indexOf(kept))); }   // 다른 것을 보거나 내리는 중이면 보던 추출법을 그대로 둔다
      setNote(tr`${bn(i.card.bean)}에 추천 레시피를 저장했습니다`);
    } catch (e) { setNote((e as Error).message); } finally { setAsking(false); }
  }
  async function adviseNew(name: string, id?: string) {
    if (asking) return; if (!own.tools.length) { setWish({ name, id }); return setSheet("gear"); }
    setAsking(true); setErr(""); const was = spot;
    try { const r = await api.advise({ name, bean: id, before: side.current }, own), now = await api.loadShelf(); setItems(now); setNote(tr`원두함에 저장했습니다`); if (look.current.key !== was) return; setText(""); open(r.item!, now.find((i) => i.item === r.item)?.card); }
    catch (e) { setNote((e as Error).message); } finally { setAsking(false); }
  }

  const tap = (i: Item, brewNow = false) => { ctl.current?.abort(); setBusy(false); spotY.current = scrollY; open(i.item); if (brewNow) setBrew(true); };
  const startBrew = () => { if (!item || !recipe) return; api.remember(item.card, recipe); setSel(item.item); setRi(at); setBrew(true); };
  const none = !items.length, snap = () => cam.current?.click(), adding = <>{install && <button className="ag" onClick={install}>{tr`앱으로 설치`}</button>}{iphone && <button className="ag" onClick={() => { settle(); setSheet("ios"); }}>{tr`앱으로 설치`}</button>}{up.apk && <a className="ag" href="/app/bean-archive.apk" download>{tr`APK 받기`}</a>}<button className="ag" lang={en ? "ko" : "en"} onClick={() => { settle(); swap(); }}>{en ? "한국어" : "English"}</button></>;

  return (
    <div role={brew ? undefined : "main"} className={`app ${none ? "first" : "home"} ${open_ || res || busy ? "with-detail" : ""} tab-${view} ${typing ? "typing" : ""}`}>
      <section className="left">
        <header className="top">{none || size ? <strong>Bean Archive</strong> : <h1>{tr`내 원두함`}</h1>}{!phone && <button className="pill" onClick={() => { settle(); setSheet("link"); }}><Device />{paired ? tr`연결됨` : tr`기기 연결`}</button>}</header>
        {none && <><button className="find" type="button" onClick={snap} aria-label={tr`원두 봉투 찍기`} tabIndex={-1}><Frame /><Camera /></button>
          <div className="say"><h1>{tr`원두 봉투를 찍어 주세요`}</h1><p>{tr`로스터가 공개한 추출법을 찾아 드립니다`}</p></div></>}
        <div className="acts">
          <form className={`ask ${seek ? "open" : ""}`} onSubmit={submit} role="search" onKeyDown={(e) => e.key === "Escape" && shut()}>
            <div className="row"><button className="ic shut" type="button" onClick={shut} aria-label={tr`검색 닫기`}><Back /></button>
              <label className="field"><Search /><span className="sr">{tr`원두 검색하기`}</span><input id="q" value={text} onFocus={() => setSeek(true)} onChange={(e) => setText(e.target.value)} placeholder={tr`검색하기`} autoComplete="off" enterKeyHint="search" maxLength={120} /></label>
              {text.trim() && <button className="main" type="submit">{tr`검색`}</button>}</div>
            {sug.length > 0 && <ul className="sug">{sug.map((s) => <li key={s.id}><Tile name={bn(s)} who={[rn(s), sale(s), methods(s) || bare(s)].filter(Boolean).join(", ")} onClick={() => go({ chosen: s.id })} /></li>)}</ul>}
            {seek && !text.trim() && <div className="tastes" role="group" aria-label={tr`맛으로 찾기`}>{TASTES.map((t) => <button key={t} type="button" onClick={() => { setText(t); go({ text: t }); }}>{t}</button>)}</div>}
          </form>
          <button className={none ? "main big" : "main line"} type="button" onClick={snap}>{size === 2 ? <><Photo />{tr`봉투 사진 올리기`}</> : <><Camera />{tr`봉투 찍기`}</>}</button>
          <input ref={cam} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) go({ image: f }); }} />
        </div>
        {err && !open_ && <p className="err" role="alert">{err}</p>}
        {gone && <div className="err" role="alert">{tr`이 기기의 원두함을 서버에서 찾을 수 없습니다.`}<button className="quiet" onClick={() => api.renew().then((i) => { setItems(i); setGone(false); setErr(""); }).catch((e) => setErr(e.message))}>{tr`새 원두함으로 시작`}</button></div>}
        {!none && <>{!!size && <h2 className="mine">{tr`내 원두함 `}<span>{items.length}</span></h2>}<ul className="shelf">{shelf.map((i) => { const b = i.card.bean, r = i.card.recipes[api.pick(i.card)], n = cups(i.left, r?.dose_g), few = n === 0 ? (i.left! > 0 ? tr`거의 다 마심` : tr`다 마심`) : n != null && n < 4 && tr`${n}번 남음`, me = { name: bn(b), who: [rn(b), i.roasted && !empty(i) && age(i.roasted), few].filter(Boolean).join(", "), how: brief(r), fresh: fresh.includes(i.item), onClick: () => tap(i) };
            if (size || i !== last) return <li key={i.item}><Tile {...me} on={!!size && i === item} /></li>;
            const now = canBrew(r), said = history(i)[0]?.word; return (
            <li key={i.item} className="last"><Tile {...me} fresh={false} who={[rn(b), i.roasted && age(i.roasted), few || i.brewed && tr`${day(i.brewed)} 내림`, said && WORD[said]].filter(Boolean).join(", ")} /><button className="main now" onClick={() => tap(i, now)} aria-label={now ? tr`${bn(b)} 바로 내리기` : undefined}>{now ? tr`바로 내리기` : tr`추출법 보기`}</button></li>); })}</ul></>}
        {!phone && <footer className="foot">{!none && <><button className="ag" onClick={() => setSheet("gear")}>{tr`내 장비`}</button><button className="ag" onClick={() => { settle(); setSheet("logs"); }}>{tr`기록`}</button></>}{!none && size !== 2 && <button className="ag" onClick={() => { settle(); setSheet("move"); }}>{tr`새 폰으로 옮기기`}</button>}<button className="ag" onClick={() => { settle(); setRisk(false); setSheet(none ? "find" : "safe"); }}>{none ? tr`원두함 되찾기` : tr`분실 대비`}</button>{adding}
        </footer>}
      </section>
      {(view === "log" || view === "set") && <section className="tabview"><header className="top"><h1>{view === "log" ? tr`기록` : tr`설정`}</h1></header>
        {view === "log" ? <Logs items={items} onOpen={(i) => tap(i)} onBrew={(i, n) => { tap(i); setRi(n); setBrew(true); }} /> : <Settings paired={paired} gear={owned(own)} go={(k) => { settle(); if (k === "safe") setRisk(false); setSheet(k); }}><div className="more">{adding}</div></Settings>}</section>}

      <section className="right" ref={detail} tabIndex={-1} aria-live="polite">
        {(res || busy) && <button className="ic back" onClick={leave} aria-label={busy ? tr`그만 찾기` : tr`원두함으로`}>{busy ? <Close /> : <Back />}</button>}
        {busy && <Finding steps={steps} shot={shot} />}
        {res && res.type !== "saved" && <Answer res={res} asking={asking} onAdvise={() => adviseNew(res.query ?? "", res.type === "none" ? res.bean?.id : undefined)} onChoose={(id) => go({ chosen: id })} onPhoto={snap} onFind={(t) => { setText(t); go({ text: t }); }} />}
        {item && recipe && !busy && <Detail key={item.item} item={item} r={recipe} ri={at} setRi={(n) => { setSel(item.item); setRi(n); }} onBack={leave} onBrew={startBrew} onRemove={() => remove(item)} own={own} onGear={() => setSheet("gear")} asking={asking} auto={auto && !brew} onAuto={() => setAuto(false)} onAdvise={() => advise(item)} onRoasted={(d) => setRoasted(item, d)} onJot={(k, t) => setJot(item, k, t)} onLeft={() => { setSel(item.item); setRi(at); setSheet("left"); }} onReport={() => { setSel(item.item); setRi(at); setSheet("report"); }} fitting={fitting} onTune={(f) => fix(item, recipe, f)} mineIs={bestGrind(items, item, recipe, own)} onGrind={(n) => { const x = toGrind(start(recipe, item.card.recipes), n, own); if (!x) return setNote(tr`이 도구로는 그 분쇄도로 맞출 수 없습니다`); setSel(item.item); setRi(at); setMade({ to: null, label: "", r: x, said: [tr`내 기록에서 찾은 분쇄도로 맞춥니다`], why: null }); setSheet("mine"); }} onFix={() => { setSel(item.item); setRi(at); setMade(null); setSheet("mine"); }} />}
        {!size && (item || res || busy) && !brew && <BackBar onBack={leave}>{item && recipe && !busy && canBrew(recipe) && <button className="main big" onClick={startBrew}>{recipe.mode === "plain" && recipe.method !== "espresso" ? tr`시간 재기` : tr`추출 시작`}</button>}</BackBar>}
      </section>
      {phone && !brew && <Nav tab={tab} go={goTab} snap={snap} />}

      {brew && item && recipe && <Brew item={item} recipe={recipe} jot={item.jots?.[spotOf(recipe, item.card.recipes)] ?? ""} onJot={(t) => setJot(item, spotOf(recipe, item.card.recipes), t)} onTune={tuner(item, recipe, own, bestGrind(items, item, recipe, own)) !== undefined ? () => { setBrew(false); setAuto(true); } : undefined} stop={stop} onClose={() => setBrew(false)} onHome={() => { setBrew(false); back(); scrollTo(0, 0); }} onLog={(l) => setLog(item, l)} onDone={(l) => { const t = Date.now() / 1000; setItems((x) => { const n = order(x.map((y) => (y.item === item.item ? { ...y, brewed: t, brews: y.brews + 1, left: y.left == null ? y.left : Math.max(0, y.left - (recipe.dose_g ?? 0)) } : y))); api.keep(n); return n; }); api.brewed(item, recipe.dose_g).catch(() => {}); setLog(item, l); }} onTaste={(at_, w) => setTaste(item, at_, w, toolName(recipe, item.card.recipes))} />}
      {sheet === "mine" && item && recipe && (() => { const now = made ? undefined : recipe.own ? recipe : mineOf(recipe, item.card.recipes); return <MineSheet item={item} memo={!!now && !!item.jots?.[spotOf(now, item.card.recipes)]} said={made?.said} why={made?.why} from={made?.r ?? now ?? start(recipe, item.card.recipes)} onSave={(r) => setMine(item, r)} onDrop={now && (() => setMine(item, now, true))}>{(body) => <Sheet title={tr`나만의 레시피`} onClose={() => setSheet(null)}>{body}</Sheet>}</MineSheet>; })()}
      {sheet === "link" && <LinkSheet paired={paired} onClose={() => setSheet(null)} onLinked={(r) => { came(r); setNote(r?.moved ? tr`원두함을 옮겨 왔습니다` : tr`기기를 연결했습니다`); }} />}
      {sheet === "safe" && <SafeSheet onClose={() => setSheet(null)} onFound={found} />}
      {sheet === "find" && <Sheet title={tr`원두함 되찾기`} onClose={() => setSheet(null)}><Recover onDone={found} /></Sheet>}
      {sheet === "ios" && <PhoneSheet some={!none || own.tools.length > 0} onClose={() => setSheet(null)} />}
      {sheet === "left" && item && <Sheet title={tr`남은 원두`} onClose={() => setSheet(null)}><LeftForm left={item.left} set={(g) => setLeft(item, g)} /></Sheet>}
      {sheet === "report" && item && recipe && <Sheet title={tr`틀린 정보 알리기`} onClose={() => setSheet(null)}><ReportForm send={(kind, words) => api.report(item.card.id, toolName(recipe, item.card.recipes), kind, words)} onSent={() => { setSheet(null); setNote(tr`알려 주셔서 고맙습니다`); }} /></Sheet>}
      {sheet === "logs" && <Sheet title={tr`기록`} onClose={() => setSheet(null)}><Logs items={items} onOpen={(i) => { setSheet(null); tap(i); }} onBrew={(i, n) => { setSheet(null); tap(i); setRi(n); setBrew(true); }} /></Sheet>}
      {sheet === "move" && <MoveSheet onClose={() => setSheet(null)} />}
      {sheet === "gear" && <GearSheet wish={!!wish} own={own} set={(g) => { setGear(g); setOwn(g); }} onClose={() => { setSheet(null); if (open_) setRi(api.pick(open_.card)); }} />}
      {note && !undo && <div className={`toast note ${redo ? "act" : ""}`} role="status">{redo ? <span>{note}</span> : note}{redo && <button onClick={redo}>{tr`되돌리기`}</button>}</div>}
      {news && <Center title={up.text} yes={up.state === "ready" ? tr`업데이트` : tr`다시 하기`} onYes={up.go} onLater={up.later} wait={up.state === "doing"}>{tr`저장한 원두와 장비는 그대로 남습니다.`}</Center>}
      {warn && <Center title={tr`폰이 고장 나도 되찾게 해 둘까요?`} yes={tr`정해 두기`} onYes={() => { later(); setSheet("safe"); }} onLater={later}>{tr`아이디와 비밀번호만 정해 두면 새 폰에서 원두함을 되찾습니다.`}</Center>}
      {undo && <div className="toast" role="status"><span>{tr`‘${bn(undo.card.bean)}’ 원두를 지웠습니다`}</span><button onClick={restore}>{tr`되돌리기`}</button></div>}
    </div>
  );
}

// 에이전트가 거치는 단계. 어떤 도구의 소식인지로 지금 어디인지 안다
const AT: Record<string, number> = { read_bag: 0, search_bean: 0, ask_ai: 0, guard: 0, fallback: 0, get_recipe: 1, check_recipe: 1, save_to_shelf: 2 };

/** 원두 한 칸: 이름, 로스터, 추출법 한 줄. 원두함, 예시, 추천, 고르기에 모두 쓴다. */
function Tile({ name, who, how, on, fresh, onClick }: { name: string; who: string; how?: string; on?: boolean; fresh?: boolean; onClick: () => void }) {
  return <button type="button" className={`t ${on ? "on" : ""} ${fresh ? "fresh" : ""}`} aria-current={on || undefined} onClick={onClick}><b className="n">{name}</b><span className="p">{who}</span>{how && <span className="h">{how}</span>}</button>;
}
/** 추출법 한 줄: 하리오 V60, 원두 18g, 물 280g */
const brief = (r: Recipe) => [d(toolName(r)), ...facts(r).slice(0, 2).map((f) => `${d(f.k)} ${f.v}${d(f.u)}`)].join(", ");
const Frame = () => <><i className="c a" /><i className="c b" /><i className="c d" /><i className="c e" /></>;

/** 찾는 동안: 찍은 사진과 지금 어디까지 왔는지. */
function Finding({ steps, shot }: { steps: StepEvent[]; shot: string }) {
  const at = Math.max(0, ...steps.map((s) => AT[s.tool ?? ""] ?? 0));
  const plan = [shot ? [tr`봉투를 읽는 중`, tr`봉투를 읽었습니다`] : [tr`원두를 찾는 중`, tr`원두를 찾았습니다`], [tr`공식 추출법을 찾는 중`, tr`공식 추출법을 찾았습니다`, tr`공식 추출법 찾기`], [tr`원두함에 저장하는 중`, tr`원두함에 저장했습니다`, tr`원두함에 저장`]];
  return <div className={`finding ${shot ? "photo" : ""}`}>{shot && <div className="find" aria-hidden="true"><Frame /><img src={shot} alt="" /></div>}
    <ol>{plan.map(([doing, did, todo], i) => <li key={i} className={i < at ? "ok" : i === at ? "now" : ""}>{i < at ? <Check /> : <i className={i === at ? "spin" : "dot"} />}<b>{i < at ? did : i === at ? doing : todo}</b></li>)}</ol></div>;
}

/** 고를 원두. 나머지는 '더 보기'에 접어 두고, 펼친 뒤에는 글자로 거른다. 거른 목록에 없으면 전체 목록에서 이어 찾는다. */
/** 검색 칸을 열면 보이는 맛. 누르면 바로 찾는다. */
const TASTES = [tr`고소하고 산미 적은`, tr`초콜릿`, tr`과일향`, tr`꽃향`, tr`산미 있는`, tr`묵직한`];
function Pick({ list, onChoose }: { list: Brief[]; onChoose: (id: string) => void }) {
  const [all, setAll] = useState(false), [word, setWord] = useState(""), [far, setFar] = useState<Brief[]>([]), first = list.filter((c) => !c.more), more = list.filter((c) => c.more), flat = (s: string) => s.replace(/\s/g, "").toLowerCase(), w = flat(word);
  const here = (all ? list : first).filter((c) => !w || flat(`${c.name_ko}${c.name}${c.roaster_ko}${c.origin ?? ""}${c.process ?? ""}${en ? [bn(c), rn(c), d(c.origin), d(c.process)] : ""}`).includes(w)), few = w.length > 1 && here.length < 4, show = few ? [...here, ...far.filter((c) => !here.some((h) => h.id === c.id))] : here;
  useEffect(() => { setFar([]); if (!few) return; const c = new AbortController(), id = setTimeout(() => api.suggest(word, c.signal).then(setFar).catch(() => {}), 160); return () => { clearTimeout(id); c.abort(); }; }, [word, few]);
  return <>{all && <label className="field few"><Search /><span className="sr">{tr`글자로 거르기`}</span><input value={word} onChange={(e) => setWord(e.target.value)} placeholder={tr`이름, 로스터, 산지로 거르기`} maxLength={40} /></label>}
    {show.length > 0 && <ul className="pick">{show.map((c) => <li key={c.id}><Tile name={bn(c)} who={rn(c)} how={[d(c.taste || c.process), sale(c), bare(c)].filter(Boolean).join(", ")} onClick={() => onChoose(c.id)} /></li>)}</ul>}{all && !show.length && <p role="status">{tr`맞는 원두가 없습니다`}</p>}
    {!all && more.length > 0 && <button className="main big line" onClick={() => setAll(true)}>{!first.length ? tr`비슷한 원두 보기` : new Set(more.map((c) => c.roaster_ko)).size === 1 ? tr`${rn(more[0])} 원두 더 보기` : tr`다른 원두 더 보기`}</button>}</>;
}

/** 결과 화면 안의 검색 칸. 봉투에서 읽은 이름이나 방금 찾은 말이 채워져 있어, 고쳐서 바로 이어 찾는다. */
function Again({ q, onFind, onChoose }: { q: string; onFind: (t: string) => void; onChoose: (id: string) => void }) {
  const [text, setText] = useState(q), [sug, setSug] = useState<Brief[]>([]);
  useEffect(() => { setSug([]); if (text.trim().length < 2 || text === q) return; const c = new AbortController(), id = setTimeout(() => api.suggest(text, c.signal).then(setSug).catch(() => {}), 160); return () => { clearTimeout(id); c.abort(); }; }, [text]);
  return <form className="again" role="search" onSubmit={(e) => { e.preventDefault(); if (text.trim()) onFind(text.trim()); }}>
    <div className="row"><label className="field"><Search /><span className="sr">{tr`원두 검색하기`}</span><input value={text} onChange={(e) => setText(e.target.value)} placeholder={tr`검색하기`} autoComplete="off" enterKeyHint="search" maxLength={120} /></label><button className="main line" type="submit">{tr`검색`}</button></div>
    {sug.length > 0 && <ul className="sug">{sug.map((s) => <li key={s.id}><Tile name={bn(s)} who={[rn(s), sale(s), methods(s) || bare(s)].filter(Boolean).join(", ")} onClick={() => onChoose(s.id)} /></li>)}</ul>}</form>;
}

function Answer({ res, asking, onAdvise, onChoose, onPhoto, onFind }: { asking: boolean; onAdvise: () => void; res: Exclude<Result, { type: "saved" }>; onChoose: (id: string) => void; onPhoto: () => void; onFind: (t: string) => void }) {
  const again = <Again key={res.query} q={res.query ?? ""} onFind={onFind} onChoose={onChoose} />, ask = (main: boolean) => <button className={main ? "main big" : "main big line"} aria-disabled={asking} onClick={onAdvise}>{asking ? tr`고르는 중` : tr`레시피 추천받기`}</button>;
  if (res.type === "choose") { const taste = res.candidates.some((c) => c.taste); return <div className="answer"><h1>{taste ? tr`맛이 맞는 원두입니다` : res.candidates.filter((c) => !c.more).length === 1 ? tr`이 원두가 맞나요?` : tr`어떤 원두인가요?`}</h1><Pick list={res.candidates} onChoose={onChoose} /><h3>{taste ? tr`다른 말로 찾기` : tr`찾는 원두가 없나요?`}</h3>{again}{!taste && ask(false)}</div>; }
  if (res.type === "back") return <div className="answer"><h1>{d(res.text)}</h1><div className="do"><button className="main" onClick={onPhoto}>{tr`이름 있는 면 찍기`}</button></div>{again}{!!res.candidates?.length && <Pick list={res.candidates} onChoose={onChoose} />}</div>;
  if (res.type === "none" && res.vague) return <div className="answer"><h1>{d(res.text)}</h1><div className="tabs" role="group" aria-label={tr`이렇게 찾아보세요`}>{[tr`고소한`, tr`산미 있는`, tr`디카페인`, tr`에티오피아`, tr`블렌드`, tr`아이스`].map((t) => <button key={t} onClick={() => onFind(t)}><span>{t}</span></button>)}</div>{again}</div>;
  if (res.type === "none") {
    const q = res.query.length > 24 ? res.query.slice(0, 24) + "…" : res.query, refs = res.refs ?? [], kin = res.candidates ?? [], one = new Set(kin.map((c) => c.roaster_ko)).size === 1, same = new Set(refs.map((c) => c.why?.join(", "))).size === 1 && refs[0].why?.join(", ");
    const near = refs.length > 0 && <><h3>{tr`비슷한 원두는 이렇게 내립니다`}</h3><p>{tr`이 원두의 공식 추출법은 아닙니다.`}</p>
        <ul className="refs">{refs.map((c) => <li key={c.id}><div><b>{bn(c)}</b><span>{rn(c)}{!same && c.why?.length ? tr`. 같은 점: ${c.why.join(", ")}` : ""}</span>{c.recipe && <><strong>{d(toolName(c.recipe))}</strong><span className="nums">{facts(c.recipe).map((f) => `${d(f.k)} ${f.v}${d(f.u)}`).join(", ")}</span>{c.recipe.note && <span>{polite(c.recipe.note)}</span>}</>}</div></li>)}</ul></>;
    if (res.bean) return <div className="answer"><p className="who">{rn(res.bean)}</p><h1>{bn(res.bean)}</h1><p>{tr`로스터가 공개한 추출법이 없는 원두입니다.`}</p>{ask(true)}<button className="quiet" onClick={onPhoto}>{tr`봉투에 추출법이 있으면 찍기`}</button>{near}<h3>{tr`이 원두가 아닌가요?`}</h3>{again}</div>;
    return <div className="answer"><h1>{!q ? d(res.text) : tr`‘${typed(q)}’ 원두를 찾지 못했습니다`}</h1>{again}
      {kin.length > 0 && <><h3>{one ? tr`${rn(kin[0])}의 다른 원두` : tr`비슷한 원두`}</h3><Pick list={kin} onChoose={onChoose} /></>}
      {q && ask(true)}<button className="quiet" onClick={onPhoto}>{tr`봉투에 추출법이 있으면 찍기`}</button>{near}</div>;
  }
  return <div className="answer"><h1>{d(res.text)}</h1>{again}<div className="do"><button className="main" onClick={onPhoto}>{tr`다시 찍기`}</button></div></div>;
}

/** 산지나 가공방식을 일부만 밝힌 원두. 밝히지 않은 것은 줄째로 뺀다. */
function about(b: Item["card"]["bean"], k: "origin" | "process") {
  return b[k] && b.partial?.includes(k) ? tr`${b[k]} (일부만 공개)` : "";   // 머리에 이미 나온 것은 되풀이하지 않는다
}

/** 도구 단추 위의 한 줄. 내 도구에 꼭 맞는 추출법이 아닐 때만 그렇다고 말한다. */
const WHY = [tr`추출 도구`, tr`드리퍼 종류가 적혀 있지 않은 추출법입니다`, tr`내 도구와 비슷한 도구의 추출법입니다`];

/** 지난번 맛에 맞춰 조절할 수 있는가. 없으면 undefined, 내 장비에도 함께 맞출 것이 있으면 그것, 맛만 맞추면 null. 두 기록의 사이로 좁혀진 분쇄도가 있으면 그것을 앞세우므로 권하지 않는다. */
function tuner(item: Item, r: Recipe, own: Gear, mineIs: ReturnType<typeof bestGrind>): Fitted | null | undefined {
  const all = item.card.recipes, sour = pending(item, r), here = fits(r, all, own).find((f) => !f.to);
  if (!sour || r.mode === "source" || !(here || moves(item, r, start(r, all)).some((id) => /^(sour|bitter|slow|fast)-/.test(id)))) return;
  return mineIs?.how === "between" && plan(sour)?.only !== "rest" ? undefined : here ?? null;
}
/** 설정에 보이는 내 장비 한 줄. */
const owned = (g: Gear) => { const t = TOOLS.filter((x) => g.tools.includes(x.id)).map((x) => d(x.name)), n = t.length - 2; return [t.slice(0, 2).join(", ") + (n > 0 ? tr` 외 ${n}개` : ""), d(GRINDERS.find((x) => x.id === g.grinder)?.name)].filter(Boolean).join(", "); };

function Detail({ onReport, auto, onAuto, onJot, item, r, ri, setRi, onBack, onBrew, onRemove, own, asking, fitting, onAdvise, onTune, onGear, onRoasted, onLeft, onFix, mineIs, onGrind }: { onReport: () => void; auto: boolean; onAuto: () => void; onJot: (recipe: string, words: string) => void; mineIs: ReturnType<typeof bestGrind>; onGrind: (n: number) => void; fitting: string; onTune: (f?: Fitted) => void; asking: boolean; onAdvise: () => void; item: Item; r: Recipe; ri: number; setRi: (n: number) => void; onBack: () => void; onBrew: () => void; onRemove: () => void; own: Gear; onGear: () => void; onRoasted: (d: string) => void; onLeft: () => void; onFix: () => void }) {
  const { bean: b, source: s, recipes } = item.card, go = canBrew(r), [all, setAll] = useState(false), from = r.source?.url ?? s.url, buy = b.country === "KR" && !(b.ended && b.seen), sum = differs(r), bloom = sum && r.steps[0].label.includes("뜸") && Math.abs(r.steps[r.steps.length - 1].to_g - r.steps[0].to_g - r.water_g!) < 0.5 ? r.steps[0].to_g : 0, esp = r.method === "espresso", drawn = !!r.evidence?.startsWith("[상세 이미지]");
  const right = best(item.card, own), why = !own.tools.length ? WHY[0] : right < 0 ? tr`내 도구의 추출법은 없습니다` : ri === right ? WHY[fit(r, own)] : WHY[0];
  const mine = inMine(r, own.grinder), rough = !own.grinder && usual(r), fitted = fits(r, recipes, own), here = fitted.find((f) => !f.to), sour = pending(item, r), ask = !sour && !here && (r.own || !mineOf(r, recipes)) && own.tools.length > 0 && fit(r, own) <= 1 && canBrew(r) && moves(item, r, start(r, recipes)).length > 0, films = videosFor(item.card, r);
  // 반영하지 않은 지난번이 있으면 한 번에 하나만 권한다. 두 기록의 사이로 좁혀진 분쇄도가 있을 때만 그것을 앞세운다
  const seen = sour ?? history(item).find(telling), tuned = tuner(item, r, own, mineIs), grindy = r.mode !== "source" && mineIs && (!sour || mineIs.how === "between") ? mineIs : null, now = ground(r) ?? null;
  useEffect(() => { if (!auto) return; onAuto(); if (tuned !== undefined) onTune(tuned ?? undefined); }, [auto]);   // 다 내린 화면에서 맛에 맞춰 조절하기를 누르고 왔다
  const src = r.mode === "source", table = !src && r.steps.length > 0, plain = !src && !table, note = extra(r), few = recipes.length > 6 && !all && ri < 5, len = bn(b).length / (en ? 1.7 : 1);
  const spot = spotOf(r, recipes), lost = Object.entries(item.jots ?? {}).filter(([k]) => !recipes.some((x) => spotOf(x, recipes) === k));   // lost: 로스터가 추출법을 바꿔 붙일 데가 없어진 메모
  return (
    <article className={`detail ${plain ? "plain" : ""}`}>
      <div className="bar"><button className="ic" onClick={onBack} aria-label={tr`원두함으로`}><Back /></button><button className="ic remove" onClick={onRemove} aria-label={tr`원두함에서 지우기`} title={tr`원두함에서 지우기`}><Trash /></button></div>
      <header className="id"><p className="who">{rn(b)}{b.country && b.country !== "KR" ? `, ${country[b.country]}` : ""}</p><h1 className={len > 16 ? "long" : len > 8 ? "mid" : ""}>{bn(b)}</h1>{b.origin && <p>{d(b.origin)}</p>}<div className="notes"><Roasted on={item.roasted} set={onRoasted} /><Left left={item.left} dose={r.dose_g} onOpen={onLeft} /></div></header>
      <div className="info">
        <LastTaste t={seen} say={sour ? [advice(sour, r), ...signs(sour, true)] : []} busy={fitting === "taste" || !!sour && fitting === here?.label} onTune={tuned !== undefined ? () => onTune(tuned ?? undefined) : undefined} />
        {recipes.length > 1 && <><div className="hd"><h2 className="ask-tool">{why}</h2><button className="quiet" onClick={onGear}>{tr`내 장비`}</button></div>
          <div className="tabs" role="group" aria-label={tr`추출 도구`}>{recipes.map((x, i) => (few && i > 4 ? null : <button key={i} aria-pressed={i === ri} onClick={() => setRi(i)}><span>{d(toolName(x, recipes))}</span></button>))}{few && <button onClick={() => setAll(true)}><span>{tr`더 보기`}</span></button>}</div></>}
        <div className="hd"><h2>{trust(item.card, r)}</h2>{r.own && !r.why ? <button className="quiet" onClick={() => onFix()}>{tr`고치기`}</button> : from && <a href={from} target="_blank" rel="noreferrer noopener">{tr`원문 보기`}<Out /></a>}</div>
        {r.why && <p className="hint">{d(r.why)}</p>}
        {src && <div className="conflict"><h3>{bloom ? tr`총량에 뜸 ${bloom}g이 들어가는지 적혀 있지 않습니다` : sum ? tr`로스터가 적은 물의 양이 서로 다릅니다` : r.problems?.[0]?.includes("범위") ? tr`로스터 원문에 보통과 다른 숫자가 있습니다` : tr`로스터 원문의 숫자가 서로 다릅니다`}</h3><p>{bloom ? tr`뜸을 빼고 더하면 ${r.water_g}g, 넣으면 ${r.steps[r.steps.length - 1].to_g}g입니다. 그래서 물 붓기는 안내하지 않습니다.` : sum ? tr`어느 쪽이 맞는지 알 수 없어 물 붓기는 안내하지 않습니다.` : `${d(r.problems?.[0])} ${esp ? tr`그래서 시간은 재 드리지 않습니다.` : tr`그래서 물 붓기는 안내하지 않습니다.`}`} {drawn ? tr`‘원문 보기’에서 로스터의 그림을 확인해 주세요.` : tr`아래 원문을 보고 내려 주세요.`}</p></div>}
        <dl className={`facts ${facts(r).length > 3 ? "four" : ""}`}>{facts(r).map((f) => <div key={f.k}><dt>{sum && f.k === "물" ? tr`물(적힌 총량)` : d(f.k)}</dt><dd>{f.v}<u>{d(f.u)}</u></dd></div>)}</dl>
        {recipes.length === 1 && r.tool && <p className="grind"><span>{tr`도구`}</span>{d(toolName(r))}</p>}
        {recipes.length === 1 && own.tools.length > 0 && right < 0 && <p className="hint in">{tr`내 도구의 추출법은 없습니다`}</p>}
        {r.grind && <p className="grind"><span>{tr`분쇄`}</span>{d(r.grind)}</p>}
        {mine && <><p className="grind"><span>{tr`내 그라인더`}</span>{d(mine.name)}: {d(mine.set)}</p>{mine.note && <p className="hint in">{d(mine.note)}</p>}</>}
        {grindy && <MyGrind b={grindy} name={(n) => called(r, n, own)} at={now && (now[0] + now[1]) / 2} onUse={() => onGrind(grindy.clicks)} />}
        {rough && <><p className="grind"><span>{tr`분쇄 참고`}</span>{tr`코만단테 ${rough.lo}~${rough.hi}클릭`}</p><p className="hint in">{d(rough.note)}</p></>}
        {!own.grinder && (convertible(r) || rough) && <button className="quiet in" onClick={onGear}>{tr`내 그라인더 눈금으로 보기`}</button>}
        {src && <>{sum && <SumChart r={r} bloom={!!bloom} />}<figure className="said"><figcaption>{drawn ? tr`로스터 그림에서 옮긴 글` : tr`로스터 원문`}</figcaption><blockquote>{r.evidence?.replace("[상세 이미지] ", "").split(" / ").filter((l, i, x) => l !== x[i - 1]).join("\n")}</blockquote></figure></>}
        {table && <><Plan r={r} /><Pours r={r} /></>}
        {note && <p className={plain ? "txt" : "how"}>{note}</p>}
        {plain && !esp && !note && <p className="hint">{tr`나눠 붓는 방법은 적혀 있지 않습니다`}</p>}
        <Jot key={spot} text={item.jots?.[spot] ?? ""} onSave={(t) => onJot(spot, t)} />
        {lost.map(([k, t]) => <div key={k} className="jot"><b>{tr`지난 레시피의 메모`}</b><span>{t}</span><button className="quiet" onClick={() => onJot(k, "")}>{tr`지우기`}</button></div>)}
        {go && <div className="go"><button className="main big" onClick={onBrew}>{plain && !esp ? tr`시간 재기` : tr`추출 시작`}</button></div>}
        {fitted.filter((f) => f.to || !sour).map((f) => <button key={f.label} className="main big line fit" aria-disabled={!!fitting} onClick={() => onTune(f)}>{fitting === f.label ? tr`맞추는 중` : f.label}</button>)}
        {ask && <button className="main big line fit" aria-disabled={!!fitting} onClick={() => onTune()}>{fitting ? tr`맞추는 중` : tr`내 장비에 맞추기`}</button>}
        {r.method === "filter" && <button className="main big line fit" aria-disabled={asking} onClick={onAdvise}>{asking ? tr`고르는 중` : r.why ? tr`다른 레시피 추천받기` : tr`레시피 추천받기`}</button>}
        {(!r.own || r.why) && <button className="quiet fix" onClick={() => onFix()}>{r.why ? tr`이 레시피 고치기` : mineOf(r, recipes) ? tr`나만의 레시피 고치기` : tr`나만의 레시피 만들기`}</button>}
        {films.length > 0 && <section className="films"><h2>{tr`공식 추출 영상`}</h2><ul>{films.map((f) => <li key={f.id}><a href={`https://www.youtube.com/watch?v=${f.id}`} target="_blank" rel="noreferrer noopener"><Play /><span><b>{f.title}</b><small>{f.by}</small></span><Out /></a></li>)}</ul></section>}
        <dl className="more">
          {(en && b.name_ko !== bn(b) && b.country === "KR" ? <div><dt>{tr`원래 이름`}</dt><dd lang="ko">{b.name_ko}</dd></div> : b.name !== bn(b) && <div><dt>{tr`원래 이름`}</dt><dd lang="en">{b.name}</dd></div>)}{b.kind && <div><dt>{tr`종류`}</dt><dd>{d(b.kind)}</dd></div>}{b.process && !about(b, "process") && <div><dt>{tr`가공`}</dt><dd>{d(b.process)}</dd></div>}{(["origin", "process"] as const).map((k) => about(b, k) && <div key={k}><dt>{k === "origin" ? tr`산지` : tr`가공`}</dt><dd>{about(b, k)}</dd></div>)}{b.notes && <div><dt>{tr`맛`}</dt><dd>{d(b.notes)}</dd></div>}
        </dl>
        <div className="trust"><p>{r.why ? tr`출처: ${r.source?.label}` : tr`출처: ${[...new Set([r.source?.label, s.label].map((x) => x?.replace(/\(.+\)$/, "")).filter(Boolean))].join(", ")} (${date(s.checked)} 확인)`}{b.ended && b.seen && <><br />{tr`${date(b.seen)}에 확인했을 때 품절이거나 판매가 끝났습니다`}</>}</p>
          {s.url && (buy || s.url !== from) && <p><a className="main line" href={s.url} target="_blank" rel="noreferrer noopener">{buy ? tr`파는 곳에서 보기` : tr`원두 정보 보기`}<Out /></a></p>}{item.card.tier === "official" && <button className="quiet" onClick={onReport}>{tr`틀린 정보 알리기`}</button>}</div>
      </div>
    </article>
  );
}

/** 놓치면 안 되는 알림(새 버전, 분실 대비). 화면 가운데에 띄우고, 바깥을 잘못 눌러도 닫히지 않는다. */
function Center({ title, yes, wait = false, onYes, onLater, children }: { title: string; yes: string; wait?: boolean; onYes: () => void; onLater: () => void; children: React.ReactNode }) {
  const d = useRef<HTMLDialogElement>(null); useEffect(() => { const x = d.current; x?.showModal(); return () => x?.close(); }, []);
  return <dialog ref={d} className="news" aria-labelledby="news" onCancel={(e) => { e.preventDefault(); onLater(); }}><h2 id="news" role="status">{title}</h2>
    {!wait && <><p>{children}</p><button className="main big" autoFocus onClick={onYes}>{yes}</button><button onClick={onLater}>{tr`나중에`}</button></>}</dialog>;
}

function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const d = useRef<HTMLDialogElement>(null); useEffect(() => { d.current?.showModal(); }, []);
  return <dialog ref={d} className="sheet" onClose={onClose} onClick={(e) => e.target === d.current && d.current?.close()}><div><div className="head"><h2>{title}</h2><button className="ic" onClick={() => d.current?.close()} aria-label={tr`닫기`}><Close /></button></div>{children}</div></dialog>;
}

/** 내 장비. 누르는 대로 저장한다. 그라인더는 하나, 도구는 여러 개. */
function GearSheet({ wish, own, set, onClose }: { wish: boolean; own: Gear; set: (g: Gear) => void; onClose: () => void }) {
  const flip = (id: string) => set({ ...own, tools: own.tools.includes(id) ? own.tools.filter((t) => t !== id) : [...own.tools, id] });
  const pours = own.tools.some((t) => t !== "esp"), amount = (k: "dose" | "basket", name: string, gs: number[]) => <><h3>{name}</h3><div className="tabs" role="group" aria-label={name}>{[null, ...gs].map((n) => <button key={n ?? 0} aria-pressed={(own[k] ?? null) === n} onClick={() => set({ ...own, [k]: n })}><span>{n ? `${n}g` : tr`로스터대로`}</span></button>)}</div></>;
  return <Sheet title={tr`내 장비`} onClose={onClose}><p>{wish ? tr`내릴 도구를 고르면 그 도구에 맞는 레시피를 추천합니다.` : tr`고른 도구의 추출법을 먼저 보여 주고, 레시피를 내 장비에 맞춰 드립니다.`}</p>
    <Choose name={tr`추출 도구`} word={tr`도구`} list={TOOLS} common={COMMON} on={(id) => own.tools.includes(id)} flip={flip} />
    {wish && <button className="main big" disabled={!own.tools.length} onClick={onClose}>{tr`레시피 추천받기`}</button>}
    {pours && amount("dose", tr`한 번에 내리는 원두`, [12, 15, 18, 20, 25, 30])}{own.tools.includes("esp") && amount("basket", tr`에스프레소 바스켓`, [14, 16, 18, 20, 22])}
    {papered(own) && <><h3>{tr`종이 필터`}</h3><div className="tabs" role="group" aria-label={tr`종이 필터`}>{[null, ...PAPERS].map((x) => <button key={x?.id ?? ""} aria-pressed={(own.paper ?? null) === (x?.id ?? null)} onClick={() => set({ ...own, paper: x?.id ?? null })}><span>{d(x?.name) ?? tr`보통 종이`}</span></button>)}</div></>}
    <Choose name={tr`그라인더`} word={tr`그라인더`} list={GRINDERS} common={COMMON_GRINDERS} on={(id) => own.grinder === id} flip={(id) => set({ ...own, grinder: own.grinder === id ? null : id })} /></Sheet>;
}
/** 많이 쓰는 것과 고른 것만 펼쳐 두고, 나머지는 글자로 찾거나 모두 연다. */
function Choose({ name, word, list, common, on, flip }: { name: string; word: string; list: { id: string; name: string; aka?: string }[]; common: string[]; on: (id: string) => boolean; flip: (id: string) => void }) {
  const [q, setQ] = useState(""), [all, setAll] = useState(false), [had] = useState(() => list.filter((t) => on(t.id)).map((t) => t.id)), flat = (s: string) => s.replace(/[\s-]/g, "").toLowerCase(), w = flat(q), show = list.filter((t) => (w ? flat(t.name + d(t.name) + (t.aka ?? "")).includes(w) : all || common.includes(t.id) || had.includes(t.id) || on(t.id)));
  return <><h3>{name}</h3><label className="field few"><Search /><span className="sr">{tr`${word} 검색하기`}</span><input value={q} onChange={(e) => setQ(e.target.value)} placeholder={tr`${word} 검색하기`} maxLength={30} autoComplete="off" /></label>
    <div className="tabs" role="group" aria-label={name}>{show.map((t) => <button key={t.id} aria-pressed={on(t.id)} onClick={() => flip(t.id)}><span>{d(t.name)}</span></button>)}{!w && !all && <button onClick={() => setAll(true)}><span>{tr`더 보기`}</span></button>}</div>{w && !show.length && <p role="status">{tr`찾는 ${word}가 없습니다`}</p>}</>;
}

/** 웹과 앱 연결. 번호를 보여 주는 쪽과 넣는 쪽 가운데 어느 쪽이어도 된다. 둘의 원두가 합쳐지고, 그 뒤로는 저절로 맞춰진다. */
type Joined = Awaited<ReturnType<typeof api.join>>;
/** 이 기기의 번호. 시간이 지나면 새로 받고, 다른 기기에 넣으면 알려 준다. */
function usePin(ask: typeof api.link, onUsed: () => void) {
  const [pin, setPin] = useState(""), [e, setE] = useState(""), [n, setN] = useState(0);
  useEffect(() => { let on = true, end = 0; setE("");
    ask().then((r) => { if (on) { setPin(r.pin); end = window.setTimeout(() => setN((x) => x + 1), r.seconds * 1000); } }).catch((x) => on && setE(x.message));
    return () => { on = false; clearTimeout(end); }; }, [n]);
  useEffect(() => { if (!pin) return; const id = setInterval(() => api.linked(pin).then((r) => { if (r.used) { clearInterval(id); onUsed(); } }).catch(() => {}), 1500); return () => clearInterval(id); }, [pin]);
  return { pin, show: e ? <p role="alert">{e}</p> : <><p className="code" aria-label={tr`연결 번호 ${pin}`}>{pin ? `${pin.slice(0, 3)} ${pin.slice(3)}` : "··· ···"}</p><p className="hint">{tr`10분 동안 쓸 수 있습니다.`}</p></> };
}
/** 폰을 바꿀 때. 새 폰에서 원두가 보이는지 사람이 확인한 뒤에만 옛 폰을 비운다. */
function MoveSheet({ onClose }: { onClose: () => void }) {
  const [done, setDone] = useState(false), [e, setE] = useState(""), [busy, setBusy] = useState(false), { pin, show } = usePin(api.move, () => setDone(true));
  if (done) return <Sheet key="done" title={tr`새 폰으로 옮겼습니다`} onClose={onClose}><p>{tr`새 폰에 원두가 보이면 이 폰의 원두함은 지워도 됩니다.`}</p>{e && <p role="alert" className="err">{e}</p>}
    <button className="main big" disabled={busy} onClick={() => { setBusy(true); setE(""); api.leave(pin).catch((x) => { setE(x.message); setBusy(false); }); }}>{tr`이 폰에서 지우기`}</button><button className="main big line" onClick={onClose}>{tr`두 폰에서 함께 쓰기`}</button></Sheet>;
  return <Sheet key="pin" title={tr`새 폰으로 옮기기`} onClose={onClose}><p>{tr`원두함과 내 장비, 설정이 함께 옮겨집니다.`}</p>
    <h3>{tr`새 폰에 넣을 번호`}</h3>{show}<p>{tr`새 폰에서 Bean Archive를 열고 `}<b>{tr`기기 연결`}</b>{tr`을 누른 뒤 이 번호를 넣으세요.`}</p></Sheet>;
}
/** 아이폰에 설치하는 법. 홈 화면 앱은 사파리와 저장소가 따로라, 저장해 둔 것이 있으면 옮기는 번호도 함께 준다. */
function PhoneSheet({ some, onClose }: { some: boolean; onClose: () => void }) {
  const [m, setM] = useState(""), copy = (t: string, ok: string) => navigator.clipboard?.writeText(t).then(() => setM(ok)).catch(() => setM(tr`복사하지 못했습니다`));
  if (inside) return <Sheet title={tr`아이폰에 설치`} onClose={onClose}><p>{tr`지금 연 화면에서는 설치할 수 없습니다. 주소를 복사해 `}<b>{tr`사파리`}</b>{tr`에서 여세요.`}</p><button className="main big" onClick={() => copy(location.origin, tr`주소를 복사했습니다`)}>{tr`주소 복사`}</button>{m && <p role="status">{m}</p>}</Sheet>;
  return <Sheet title={tr`아이폰에 설치`} onClose={onClose}><ol className="how"><li><span>{tr`사파리의 `}<b>{tr`공유`}</b>{tr` 단추`}<Share />{tr`를 누르세요. 안 보이면 `}<b>⋯</b>{tr`를 먼저 누르세요.`}</span></li><li><span><b>{tr`홈 화면에 추가`}</b>{tr`를 고르고 `}<b>{tr`추가`}</b>{tr`를 누르세요.`}</span></li>{some && <li><span>{tr`홈 화면에서 앱을 열고 `}<b>{tr`기기 연결`}</b>{tr`에 아래 번호를 넣으세요. 저장한 원두와 장비가 옮겨집니다.`}</span></li>}</ol>{some && <Carry copy={copy} />}{m && <p role="status">{m}</p>}</Sheet>;
}
function Carry({ copy }: { copy: (t: string, ok: string) => void }) {
  const [done, setDone] = useState(false), { pin, show } = usePin(api.move, () => setDone(true));
  return done ? <p role="status">{tr`앱으로 옮겼습니다. 이제 홈 화면의 앱을 쓰세요.`}</p> : <>{show}<button className="main big line" disabled={!pin} onClick={() => copy(pin, tr`번호를 복사했습니다`)}>{tr`번호 복사`}</button></>;
}
function LinkSheet({ paired, onClose, onLinked }: { paired: boolean; onClose: () => void; onLinked: (r?: Joined) => void }) {
  const { show } = usePin(api.link, onLinked);
  return <Sheet title={tr`기기 연결`} onClose={onClose}>{paired ? <p>{tr`다른 기기와 원두함을 함께 쓰고 있습니다.`}</p> : <p><b>{tr`한 기기에서만`}</b>{tr` 번호를 넣으면 두 기기의 원두함이 합쳐집니다.`}</p>}
    <h3>{tr`이 기기의 번호`}</h3>
    {show}
    <Join id="pin" label={tr`다른 기기의 번호 넣기`} size={6} go={tr`연결하기`} onDone={onLinked} /></Sheet>;
}
/** 폰이 없어도 되찾을 수 있게 미리 해 두는 곳. 비밀번호 칸의 이름을 맞춰 두어 휴대폰의 비밀번호 관리자가 저장하고 새 폰에서 채워 준다. */
function SafeSheet({ onClose, onFound }: { onClose: () => void; onFound: (r: Joined) => void }) {
  const [who, setWho] = useState<string | null | undefined>(undefined), [edit, setEdit] = useState(false), [m, setM] = useState("");
  useEffect(() => { api.guarded().then(setWho).catch(() => setWho(null)); }, []);
  return <Sheet title={tr`분실 대비`} onClose={onClose}>{who && !edit ? <><p>{tr`폰을 잃어버리거나 고장 나면 새 폰의 `}<b>{tr`원두함 되찾기`}</b>{tr`에 아이디와 비밀번호를 넣으세요.`}</p><h3>{tr`아이디`}</h3><p className="code small">{who}</p><button className="quiet" onClick={() => setEdit(true)}>{tr`아이디와 비밀번호 바꾸기`}</button></>
    : who === undefined ? <p>{tr`확인하는 중입니다.`}</p> : <><p>{tr`아이디와 비밀번호를 정해 두면 이 폰이 없어도 새 폰에서 원두함과 장비를 되찾습니다. 비밀번호를 잊으면 알려 드릴 수 없습니다.`}</p><Secret fresh go={tr`정하기`} send={api.guard} onDone={(x) => { setWho(x); setEdit(false); }} /></>}
    <details><summary>{tr`보안 코드`}</summary><p>{tr`아이디 대신 이 코드를 적어 두어도 됩니다. 남에게 보여 주지 마세요.`}</p><p className="code small">{api.code()}</p><button className="quiet" onClick={() => navigator.clipboard?.writeText(api.code() ?? "").then(() => setM(tr`보안 코드를 복사했습니다`))}>{tr`코드 복사`}</button>{m && <p role="status">{m}</p>}
</details><details><summary>{tr`쓰던 원두함 되찾기`}</summary><Recover onDone={onFound} /></details></Sheet>;
}
function Recover({ onDone }: { onDone: (r: Joined) => void }) {
  return <><p>{tr`쓰던 폰에서 정한 아이디와 비밀번호를 넣으세요.`}</p><Secret go={tr`되찾기`} send={api.recover} onDone={onDone} /><details><summary>{tr`보안 코드로 되찾기`}</summary><Join id="key" label={tr`적어 둔 보안 코드`} size={12} go={tr`되찾기`} onDone={onDone} /></details></>;
}
function Secret<T>({ fresh = false, go, send, onDone }: { fresh?: boolean; go: string; send: (who: string, word: string) => Promise<T>; onDone: (r: T) => void }) {
  const [who, setWho] = useState(""), [word, setWord] = useState(""), [see, setSee] = useState(false), [e, setE] = useState(""), [busy, setBusy] = useState(false), id = fresh ? "new" : "old";
  return <form className="secret" onSubmit={(x) => { x.preventDefault(); if (busy) return; setBusy(true); setE(""); send(who, word).then(onDone).catch((y) => { setE((y as Error).message); setBusy(false); }); }}>
    <label htmlFor={`${id}-who`}>{tr`아이디`}</label><input id={`${id}-who`} name="username" value={who} onChange={(x) => setWho(x.target.value)} autoComplete="username" autoCapitalize="none" spellCheck={false} minLength={2} maxLength={30} required />
    <label htmlFor={`${id}-word`}>{fresh ? tr`비밀번호 (4자 이상)` : tr`비밀번호`}</label><div className="row"><input id={`${id}-word`} name="password" type={see ? "text" : "password"} value={word} onChange={(x) => setWord(x.target.value)} autoComplete={fresh ? "new-password" : "current-password"} minLength={fresh ? 4 : undefined} maxLength={100} required aria-describedby={e ? `${id}-e` : undefined} /><button className="main line" type="button" aria-pressed={see} onClick={() => setSee(!see)}>{see ? tr`숨기기` : tr`보기`}</button></div>
    {e && <p id={`${id}-e`} role="alert" className="err">{e}</p>}<button className="main big" type="submit" disabled={busy}>{busy ? tr`확인하는 중` : go}</button></form>;
}
function Join({ id, label, size, go, onDone }: { id: string; label: string; size: 6 | 12; go: string; onDone: (r: Joined) => void }) {
  const [v, setV] = useState(""), [e, setE] = useState(""), [busy, setBusy] = useState(false), k = v.replace(size === 6 ? /\D/g : /[^A-Za-z0-9]/g, "");
  async function send(key: string) { setBusy(true); setE(""); try { onDone(await api.join(key)); } catch (y) { setE((y as Error).message); setBusy(false); } }
  return <form onSubmit={(x) => { x.preventDefault(); if (k.length === size && !busy) send(k); }}><label htmlFor={id}>{label}</label><div className="row"><input id={id} value={v} onChange={(x) => { const t = x.target.value, d = t.replace(/\D/g, ""); setV(t); setE(""); if (size === 6 && d.length === 6 && d !== k && !busy) send(d); }} inputMode={size === 6 ? "numeric" : "text"} placeholder={size === 6 ? "000 000" : "ABCD-EFGH-JKLM"} autoComplete="off" autoCapitalize="characters" maxLength={size + 3} aria-describedby={e ? `${id}-e` : undefined} /><button className="main" type="submit" disabled={k.length !== size || busy}>{busy ? tr`연결하는 중` : go}</button></div>{e && <p id={`${id}-e`} role="alert" className="err">{e}</p>}</form>;
}
