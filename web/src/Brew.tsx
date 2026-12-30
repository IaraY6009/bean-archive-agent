import { bn, d, tr } from "./i18n";
import { useEffect, useRef, useState, type RefObject } from "react";
import type { Item, Log, Look, Recipe, Word } from "./types";
import { drains, ground, next as advice, paced, signs } from "./coach";
import { AskFlow, AskTaste, Jot, LookAt } from "./Notes";
import { VOICE } from "./api";
import { clock, facts, polite, range, task, toolName } from "./format";
import { gear } from "./gear";
import { inMine } from "./grind";
import { CLOSING, DONE, EARLY, heads, pour as pouring, STOP } from "./speech";
import { box, floats, hush, onTiny, say, stayAwake, tint, warm } from "./device";
import { Check, Close, Pause, Play, Sound } from "./icons";
import { span, until, Water, type Bar } from "./Pour";

function useVoice() {
  const [on, set] = useState(box.getItem(VOICE) !== "off");
  return { on, say: (t: string) => { if (on) say(t); }, toggle: () => { set(!on); box.setItem(VOICE, on ? "off" : "on"); if (on) hush(); else warm(); } };
}

/** 실제 시각을 기준으로 재서 탭이 잠시 멈춰도 시간이 밀리지 않는다. */
function useTimer() {
  const [ms, set] = useState(0), [run, setRun] = useState(false), from = useRef(0);
  useEffect(() => { if (!run) return; from.current = performance.now() - ms; const id = setInterval(() => set(performance.now() - from.current), 100); return () => clearInterval(id); }, [run]);
  return { s: ms / 1000, run, start: () => { warm(); setRun(true); }, pause: () => setRun(false), reset: () => { setRun(false); set(0); } };
}
const left = (s: number) => { const n = Math.max(0, Math.ceil(s)), m = Math.floor(n / 60); return !m ? tr`${n % 60}초 남음` : n % 60 ? tr`${m}분 ${n % 60}초 남음` : tr`${m}분 남음`; };

/** stop: 앱의 뒤로 가기도 닫기 버튼과 똑같이 동작하게 App이 부르는 자리. onHome: 다 내린 뒤 원두함으로.
 * 80cm 떨어져 읽는 화면이다. 위에서부터 할 일, 저울 눈금, 다음 차례, 계단. 다음 물이 가까우면 화면 전체가 어두워져 멀리서도 안다. */
export function Brew({ item, recipe: r, jot, onJot, onTune, stop, onClose, onHome, onDone, onLog, onTaste }: { item: Item; recipe: Recipe; jot: string; onJot: (t: string) => void; onTune?: () => void; stop: RefObject<() => void>; onClose: () => void; onHome: () => void; onDone: (l: Log) => void; onLog: (l: Log) => void; onTaste: (at: number, w: Word | "") => void }) {
  const t = useTimer(), v = useVoice(), [n, setN] = useState(0), [done, setDone] = useState(false), said = useRef(-1), told = useRef(-1), box = useRef<HTMLDivElement>(null), [ask, setAsk] = useState<"leave" | "end" | null>(null), [word, setWord] = useState<Word | "">(""), [log, setLog] = useState<Log | null>(null), [dry, setDry] = useState<Look>(), b = item.card.bean;
  const shot = r.method === "espresso", timed = r.mode === "timed", manual = r.mode === "steps", steps = r.steps, end = r.time_s?.[1] ?? null;
  const cur = timed ? Math.max(0, steps.findLastIndex((x) => x.t! <= t.s)) : n, now = steps[cur], mine = inMine(r, gear().grinder), next = steps[cur + 1], job = now && task(r, cur);

  // 내리는 중에는 실수로 눌러도 시간이 사라지지 않게 한 번 묻는다. 묻는 동안에도 물은 빠지므로 시간은 계속 잰다
  stop.current = () => { if (done) onHome(); else if (t.s < 3 || ask) onClose(); else setAsk("leave"); };
  const ready = !t.run && t.s === 0, last = timed && !next && end != null, wait = timed && next ? next.t! - t.s : null;
  // 다음 물 10초 전에 알린다. 붓는 사이가 짧으면 그만큼 늦게. 로스터가 '1분까지 붓기'처럼 그때까지 부으라고 적었으면 아직 붓는 중이므로 알리지 않는다
  const pour = now ? until(now.label) : null, poured = timed && !ready && pour != null && t.s >= pour, warn = timed && next ? Math.min(10, Math.max(5, (next.t! - now.t!) * 0.35)) : 0;
  const soon = t.run && wait != null && wait > 0 && wait <= warn && (pour ?? 0) <= next.t! - warn;
  const zone = shot && r.time_s ? (t.s < r.time_s[0] ? "before" : t.s <= r.time_s[1] + 0.99 ? "in" : "over") : null;
  const dark = !done && !ask && (soon || (t.run && zone === "in"));
  useEffect(() => { tint(dark ? "#0f1613" : undefined, dark ? "#0f1613" : undefined); }, [dark]);
  useEffect(() => { box.current?.focus(); const k = (e: KeyboardEvent) => e.key === "Escape" && stop.current(); addEventListener("keydown", k); return () => { removeEventListener("keydown", k); hush(); tint(); }; }, []);
  useEffect(() => { if (t.run) return stayAwake(); }, [t.run]);
  const [tiny, setTiny] = useState(false);   // 다른 앱 위에 떠 있는 작은 창
  useEffect(() => { onTiny(setTiny); return () => onTiny(() => {}); }, []);
  useEffect(() => { if (t.run) { floats(true); return () => { floats(false); }; } }, [t.run]);
  useEffect(() => { if (!t.run || !now || said.current === cur) return; said.current = cur;
    v.say(pouring(r, cur, told.current === cur)); }, [t.run, cur]);
  useEffect(() => { if (soon) { told.current = cur + 1; v.say(heads(r, cur + 1)); } }, [soon]);
  useEffect(() => { if (t.run && zone === "in") v.say(STOP); }, [zone, t.run]);
  const over = !shot && !manual && end != null && t.s >= end, near = last && t.s >= r.time_s![0], closing = t.run && (near ? t.s >= now.t! + 10 : over);   // 마지막 물을 부으라는 말을 자르지 않게 10초는 둔다
  useEffect(() => { if (closing) v.say(CLOSING); }, [closing]);
  // 목표 시간이 지나도 물이 남아 있을 수 있어 사람이 끝낼 때까지 잰다. 그래야 느리게 빠진 것을 안다. 3분이 넘도록 누르지 않으면 끝내고, 그 시간은 적지 않는다
  const gone = !shot && !manual && end != null && t.s >= end + 180;
  useEffect(() => { if (gone && t.run) finish(false); }, [gone]);
  function finish(seen = true) {
    t.pause(); setAsk(null); if (done) return;   // 물을 다 붓기 전에 그만둔 것은 물 빠짐으로 세지 않는다
    const full = !timed || t.s >= steps[steps.length - 1].t!, s = seen && full ? Math.round(t.s) : null, g = gear().grinder;
    const l: Log = { at: Date.now(), tool: toolName(r, item.card.recipes), ...(s && { s }), ...((drains(r) || shot) && full && { flow: paced(r, s) }), ...(ground(r) && { clicks: ground(r) }), ...(g && { grinder: g }), ...(dry && { look: dry }) };
    setLog(l); setDone(true); v.say(r.time_s && t.s < r.time_s[0] - 1 ? EARLY : DONE); onDone(l);
  }
  const more = (p: Partial<Log>) => { const l = { ...log!, ...p }; setLog(l); onLog(l); };

  if (done && tiny) return <div className="brew tiny" role="dialog" aria-label={tr`${bn(b)} 추출`} ref={box}><h1>{tr`다 내렸습니다`}</h1></div>;
  if (done && log) {
    // 로스터가 적은 시간과 견주어 있는 그대로 말한다
    const early = r.time_s != null && t.s < r.time_s[0] - 1, late = shot && zone === "over", list = [...facts(r).filter((f) => f.k === "원두" || f.k === "물"), { k: "시간", v: shot ? `${Math.round(t.s)}` : clock(t.s), u: shot ? tr`초` : "" }, ...(r.time_s && (shot || log.flow === "slow" || log.flow === "fast") ? [{ k: "목표", v: range(r.time_s, shot ? String : clock)!, u: shot ? tr`초` : "" }] : [])].filter((f) => f.k !== "시간" || log.s);
    const brewed = { at: log.at, tool: log.tool, word: word || undefined, log }, say = [advice(brewed, r), ...signs(brewed)].filter(Boolean), bed = log.look && (log.look.surface || log.look.shape || log.look.wall) ? log.look : undefined;
    return <div className="brew done" role="dialog" aria-modal="true" aria-label={tr`${bn(b)} 추출`} tabIndex={-1} ref={box}>
      <div className="hero"><Check /></div>
      <main><h1 aria-live="polite" className={early || late ? "long" : ""}>{early ? tr`목표보다 일찍 끝냈습니다` : late ? tr`목표보다 오래 걸렸습니다` : tr`다 내렸습니다`}</h1><p className="sv">{bn(b)}</p>{item.left != null && <p>{tr`원두 ${Math.round(item.left)}g 남음`}</p>}
        <dl className="facts">{list.map((f) => <div key={f.k}><dt>{d(f.k)}</dt><dd>{f.v}<u>{d(f.u)}</u></dd></div>)}</dl>
        <AskTaste word={word} onPick={(w) => { setWord(w); onTaste(log.at, w); }} />
        {drains(r) && <><AskFlow flow={log.flow} onPick={(flow) => more({ flow })} /><LookAt label={tr`남은 가루 찍고 조언받기`} want="bed" had={bed} onSeen={(l) => more({ look: { ...(dry ?? {}), ...l } })} /></>}
        {say.length > 0 && <section className="coach" role="status">{say.map((s) => <p key={s}>{s}</p>)}{onTune && <button className="main line" onClick={onTune}>{tr`맛에 맞춰 조절하기`}</button>}</section>}
        <Jot text={jot} onSave={onJot} /></main>
      <footer><button className="main big" autoFocus onClick={onHome}>{tr`원두함으로`}</button></footer></div>;
  }

  const head = ready ? tr`준비됐나요?` : ask ? (ask === "leave" ? tr`그만 내릴까요?` : tr`여기서 끝낼까요?`) : !t.run ? tr`멈췄습니다` : shot ? (zone === "in" ? tr`지금 멈추세요` : zone === "over" ? tr`목표 시간을 지났습니다` : r.yield_g ? tr`저울이 ${range(r.yield_g)}g이면 멈추세요` : tr`추출하는 중입니다`)
    : soon ? tr`${Math.ceil(wait!)}초 뒤 부으세요` : near || over ? tr`물이 다 빠지면 끝내세요` : poured ? tr`물이 빠지기를 기다리세요` : !now ? (r.water_g != null ? tr`물 ${r.water_g}g을 부으세요` : tr`물을 부으세요`) : job.add > 0 ? cur ? tr`${job.add}g 더 부으세요` : tr`${job.add}g 부으세요` : job.text;
  const num = shot ? [`${Math.floor(t.s)}`, tr`초`] : !now ? [clock(t.s), ""] : [`${(soon ? next : now).to_g}`, tr`g까지`], cap = shot || !now ? tr`지난 시간` : tr`저울 눈금`;
  const then = shot ? (r.time_s ? tr`${range(r.time_s)}초에 끝냅니다` : "") : over ? tr`목표 시간 ${clock(end!)}이 지났습니다` : !now ? (r.time_s ? tr`${range(r.time_s, clock)}에 끝냅니다` : "") : soon ? (task(r, cur + 1).add > 0 ? tr`${task(r, cur + 1).add}g을 더 붓습니다` : "") : timed ? (next ? tr`${Math.ceil(wait!)}초 뒤 ${next.to_g}g까지` : end ? tr`${clock(end)}에 끝납니다` : tr`마지막 물입니다`) : next ? tr`다음은 ${next.to_g}g까지` : tr`마지막 물입니다`;
  const one = manual || shot || !now || near || (timed && !next && !end);   // 큰 단추 하나로 넘기거나 끝내는 때
  // 로스터가 '1분까지 붓기'처럼 언제까지 부을지 적은 단계에서만 지금쯤의 눈금을 알려 준다. 적지 않은 것은 짐작하지 않는다
  const was = steps[cur - 1]?.to_g ?? 0, by = t.run && timed && now && pour != null && pour > now.t! && t.s < pour && job.add > 0 ? Math.round(was + (job.add * (t.s - now.t!)) / (pour - now.t!)) : null;
  const small = shot ? [r.dose_g != null && tr`원두 ${r.dose_g}g`, r.temp_c && tr`물 ${range(r.temp_c)}°C`].filter(Boolean).join(", ") : soon ? task(r, cur + 1).how : [!near && !over && job?.how, by != null && tr`지금 저울이 ${by}g쯤이면 알맞습니다`, one && now && tr`지난 시간 ${clock(t.s)}`].filter(Boolean).join(", ");

  if (tiny) return <div className={`brew tiny ${dark ? "soon" : ""}`} role="dialog" aria-label={tr`${bn(b)} 추출`} ref={box}><h1>{head}</h1><div className="num"><b>{num[0]}</b><span>{num[1]}</span></div>{!shot && now && <p>{clock(t.s)}{wait != null && !soon && tr`, ${Math.ceil(wait)}초 뒤 ${next.to_g}g`}</p>}</div>;

  // 계단: 나눠 붓는 추출법은 단계마다 한 칸, 나머지는 기다리는 칸과 끝내는 칸
  const most = Math.max(...steps.map((x) => x.to_g), 1), gap = (i: number) => (timed ? span(r, i) : 1);
  const bars: Bar[] = steps.length ? steps.map((x, i) => ({ name: `${x.to_g}g`, at: x.t != null ? clock(x.t) : timed ? "" : tr`${i + 1}번째`, long: gap(i), high: x.to_g / most, is: ready ? "" : i < cur ? "done" : i === cur ? "now" : i === cur + 1 && soon ? "next" : "", fill: !ready && i === cur && timed ? (t.s - x.t!) / gap(i) : undefined }))
    : !r.time_s ? [] : (() => { const [a, z] = r.time_s, f = shot ? (s: number) => tr`${s}초` : clock, w: Bar = { name: tr`기다리기`, at: f(0), long: a, high: 0.62, is: t.s < a ? "now" : "done", fill: t.s < a ? t.s / a : undefined };
      return a === z ? [{ ...w, end: f(z) }] : [w, { name: shot ? tr`멈추기` : tr`끝내기`, at: f(a), end: f(z), long: Math.max(z - a, a * 0.44), high: 0.62, is: "goal", fill: t.s >= a ? (t.s - a) / (z - a) : undefined } as Bar]; })();
  const toggle = <button className={`pz ${one ? "soft" : ""}`} onClick={t.run ? t.pause : t.start} aria-label={t.run ? tr`일시정지` : tr`이어서 내리기`}>{t.run ? <Pause /> : <Play />}</button>, again = <button className="main soft" onClick={() => { t.reset(); setN(0); said.current = told.current = -1; }}>{tr`처음부터`}</button>;

  return (
    <div className={`brew ${dark ? "soon" : ""} ${shot ? "shot" : ""} ${ready ? "ready" : ""}`} role="dialog" aria-modal="true" aria-label={tr`${bn(b)} 추출`} tabIndex={-1} ref={box}>
      <header><button className="ic" onClick={() => stop.current()} aria-label={tr`닫기`}><Close /></button><span>{bn(b)}</span><button className="voice" onClick={v.toggle} aria-label={v.on ? tr`음성 켜짐, 누르면 끄기` : tr`음성 꺼짐, 누르면 켜기`}><Sound on={v.on} />{v.on ? tr`음성 켜짐` : tr`음성 꺼짐`}</button></header>
      <main>
        <h1 aria-live="polite" className={head.length > 10 ? "long" : ""}>{head}</h1>
        {ready ? <ul className="prep">
          {(r.dose_g != null || r.grind) && <li><b>{tr`원두 갈기`}</b>{r.dose_g != null && <strong>{r.dose_g}<u>g</u></strong>}{r.grind && <span>{d(r.grind)}</span>}{mine && mine.kind !== "maker" && <span>{tr`내 그라인더: ${mine.name} ${mine.set}`}</span>}{drains(r) && <LookAt label={tr`간 원두 찍어 보기`} want="ground" had={dry} onSeen={setDry} />}</li>}
          {r.temp_c && <li><b>{shot ? tr`물 온도` : tr`물 데우기`}</b><strong>{range(r.temp_c)}<u>°C</u></strong></li>}
          {shot ? r.yield_g && <li><b>{tr`추출량`}</b><strong>{range(r.yield_g)}<u>g</u></strong></li> : steps.length ? <li><b>{tr`저울 맞추기`}</b><strong>0<u>g</u></strong><span>{tr`원두를 담은 도구를 올리고 맞추세요`}</span></li> : r.water_g != null && <li><b>{tr`물`}</b><strong>{r.water_g}<u>g</u></strong></li>}
          {r.note && (!steps.length || r.note.includes("얼음")) && <li><span>{polite(r.note)}</span></li>}
          {jot && <li className="my"><b>{tr`메모`}</b><span>{jot}</span></li>}
        </ul> : <><p className="cap">{cap}</p><div className={`num ${num[0].length > 3 ? "wide" : ""} ${shot || !now ? "clock" : ""}`}><b>{num[0]}</b><span>{num[1]}</span></div>{then && <p className="nx">{then}</p>}{small && <p className="sm">{small}</p>}</>}
      </main>
      {bars.length > 0 && <Water bars={bars} say={steps.length ? tr`물 붓는 순서: ${steps.map((x) => (x.t == null ? tr`${x.to_g}g까지` : tr`${clock(x.t)}에 ${x.to_g}g까지`)).join(", ")}` : tr`목표 시간 ${range(r.time_s, shot ? (s) => tr`${s}초` : clock)}`} />}
      <footer>
        {ready ? <button className="main big" autoFocus onClick={t.start}>{tr`시작`}</button>
          : ask ? <><button className="main stop" autoFocus onClick={() => setAsk(null)}>{tr`계속 내리기`}</button><button className="main stop soft" onClick={ask === "leave" ? onClose : () => finish()}>{ask === "leave" ? tr`그만두기` : tr`끝내기`}</button></>
          : one ? <>{toggle}{!t.run ? again : null}{manual && next ? <button className="main stop" onClick={() => setN(n + 1)}>{tr`다음 물 붓기`}</button> : <button className="main stop" onClick={() => finish()}>{tr`추출 끝`}</button>}</>
          : <>{toggle}<div><b>{clock(t.s)}</b>{end && <small>{left(end - t.s)}</small>}</div>{t.run ? <button className="main soft" onClick={() => (last ? finish() : setAsk("end"))}>{tr`끝내기`}</button> : again}</>}
      </footer>
    </div>
  );
}
