import { d, tr } from "./i18n";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import * as api from "./api";
import { flowOf, sees, type Best, type Brewed } from "./coach";
import type { Item, Log, Look, Recipe, Word } from "./types";
import { age, clock, cups, date, day, range, toolName } from "./format";
import { baseOf, dose, step, total, wrong } from "./mine";
import { Camera, Close, Minus, Plus } from "./icons";

/** 내린 뒤의 맛. 한 번 누르면 적히고, 다시 누르면 지운다. */
const WORDS: [Word, string][] = [["good", tr`좋았어요`], ["sour", tr`시었어요`], ["bitter", tr`썼어요`]];
export function AskTaste({ word, onPick }: { word: Word | ""; onPick: (w: Word | "") => void }) {
  return <section className="taste"><h2 id="taste">{tr`맛이 어땠나요?`}</h2><div role="group" aria-labelledby="taste">{WORDS.map(([w, t]) => <button key={w} aria-pressed={w === word} onClick={() => onPick(w === word ? "" : w)}>{t}</button>)}</div>
  </section>;
}
/** 물이 빠진 빠르기. 사람이 끝낸 시간으로 미리 골라 두고, 다르면 고친다. */
const FLOWS: [NonNullable<Log["flow"]>, string][] = [["fast", tr`빨랐어요`], ["ok", tr`알맞았어요`], ["slow", tr`느렸어요`]];
export function AskFlow({ flow, onPick }: { flow?: Log["flow"]; onPick: (f: Log["flow"]) => void }) {
  return <section className="taste flow"><h2 id="flow">{tr`물이 어떻게 빠졌나요?`}</h2><div role="group" aria-labelledby="flow">{FLOWS.map(([f, t]) => <button key={f} aria-pressed={f === flow} onClick={() => onPick(f === flow ? undefined : f)}>{t}</button>)}</div></section>;
}
/** 간 원두나 다 내린 뒤의 가루를 찍어 본다. 사진은 남기지 않고 본 것만 돌려준다. */
export function LookAt({ label, want, had, onSeen }: { label: string; want: "ground" | "bed"; had?: Look; onSeen: (l: Look) => void }) {
  const pick = useRef<HTMLInputElement>(null), [busy, setBusy] = useState(false), [m, setM] = useState("");
  async function see(f: File) {
    setBusy(true); setM("");
    try { const r = await api.look(f); if (r.kind === want && r.sharp && r.look.water) setM(tr`물이 아직 남아 있습니다. 다 빠진 뒤에 찍어 주세요`); else if (r.kind === want && r.sharp) onSeen(r.look); else setM(r.kind === "other" ? tr`커피 가루가 보이지 않습니다. 가루가 가운데 오게 다시 찍어 주세요` : r.kind !== want ? (want === "bed" ? tr`다 내린 뒤 필터에 남은 가루를 찍어 주세요` : tr`물을 붓기 전의 간 원두를 찍어 주세요`) : tr`흐릿해서 알 수 없습니다. 밝은 곳에서 가까이 찍어 주세요`); }
    catch (e) { setM((e as Error).message); } finally { setBusy(false); }
  }
  return <div className="look"><button className={want === "bed" ? "main line" : "quiet"} aria-disabled={busy} onClick={() => !busy && pick.current?.click()}><Camera />{busy ? tr`사진을 보는 중` : had ? tr`다시 찍기` : label}</button>
    <input ref={pick} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) see(f); }} />{(m || had) && <p role="status">{m || sees(had!)}</p>}</div>;
}
/** 추출법 화면의 지난번. 이 레시피로 내린 것이 시거나 썼거나 물이 빠르거나 느렸으면, 다음에 할 일(say)을 말하고 그 자리에서 조절할 수 있다. */
export function LastTaste({ t, say, busy, onTune }: { t?: Brewed; say: string[]; busy: boolean; onTune?: () => void }) {
  if (!t) return null; const f = flowOf(t.log), said = [WORDS.find(([w]) => w === t.word)?.[1], f && f !== "ok" && (f === "slow" ? tr`물이 느리게 빠졌어요` : tr`물이 빨리 빠졌어요`)].filter(Boolean).join(", ");
  return <div className="tasted"><p><b>{day(t.at / 1000)}</b> {said}<small>{[d(t.tool), t.log?.s && clock(t.log.s)].filter(Boolean).join(", ")}</small></p>{say.map((s) => <p key={s} className="hint">{s}</p>)}{onTune && <button className="main line" aria-disabled={busy} onClick={onTune}>{busy ? tr`맞추는 중` : tr`맛에 맞춰 조절하기`}</button>}</div>;
}

/** 레시피의 메모. 저장 단추 없이, 손을 멈추거나 칸을 벗어나거나 앱을 닫으면 저장한다. */
export function Jot({ text, onSave }: { text: string; onSave: (t: string) => void }) {
  const [v, setV] = useState<string | null>(null), box = useRef<HTMLTextAreaElement>(null), now = useRef({ v, text, onSave }); now.current = { v, text, onSave };
  const save = () => { const { v, text, onSave } = now.current; if (v != null && v.trim() !== text) onSave(v.trim()); };
  useEffect(() => { if (v == null) return; const id = setTimeout(save, 800); return () => clearTimeout(id); }, [v]);
  useEffect(() => { const f = () => { if (document.hidden) save(); }; document.addEventListener("visibilitychange", f); return () => { document.removeEventListener("visibilitychange", f); save(); }; }, []);
  useLayoutEffect(() => { const b = box.current; if (b) { b.style.height = "auto"; b.style.height = `${b.scrollHeight}px`; } }, [v]);   // 적은 만큼 칸이 자란다
  if (v == null) return text ? <button className="jot" onClick={() => setV(text)}><b>{tr`메모`}</b><span>{text}</span></button> : <button className="quiet jot-new" onClick={() => setV("")}>{tr`메모 적기`}</button>;
  return <label className="jot"><b>{tr`메모`}</b><textarea ref={box} autoFocus rows={2} maxLength={Math.max(500, text.length)} value={v} placeholder={tr`예: 다음에는 조금 더 굵게`} onFocus={(e) => e.target.setSelectionRange(e.target.value.length, e.target.value.length)} onChange={(e) => setV(e.target.value)} onBlur={() => { save(); setV(null); }} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); e.currentTarget.blur(); } }} /></label>;
}

/** 내 기록에서 찾은 나에게 맞는 분쇄도. */
export function MyGrind({ b, name, at, onUse }: { b: Best; name: (n: number) => string; at: number | null; onUse: () => void }) {
  return <><p className="grind"><span>{tr`내게 맞는 분쇄도`}</span>{d(name(b.clicks))}</p><p className="hint in">{b.how === "good" ? (b.n > 1 ? tr`이 원두로 좋았던 ${b.n}번의 가운데 값입니다` : tr`이 원두로 좋았던 값입니다`) : b.how === "between" ? tr`곱다고 느낀 값과 굵다고 느낀 값의 사이입니다` : tr`다른 원두로 좋았던 ${b.n}번의 가운데 값입니다`}</p>
    {(at == null || Math.abs(at - b.clicks) >= 1) && <button className="quiet in" onClick={onUse}>{tr`이 분쇄도로 맞추기`}</button>}</>;
}

/** 볶은 날. 글자를 누르면 휴대폰의 날짜 고르기가 열린다. */
export function Roasted({ on, set }: { on: string | null | undefined; set: (d: string) => void }) {
  const now = new Date(), today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  return <div className="roasted"><label><span>{on ? <><b>{age(on)}</b><small>{date(on)}</small></> : tr`로스팅 날짜 적기`}</span>
    <input type="date" aria-label={tr`로스팅 날짜`} value={on ?? ""} max={today} min="2015-01-01" onClick={(e) => { try { e.currentTarget.showPicker(); } catch { /* 오래된 브라우저는 칸을 누르면 스스로 연다 */ } }} onChange={(e) => { const v = e.target.value; if (!v || (v >= "2015-01-01" && v <= today)) set(v); }} /></label>
    {on && <button className="ic" aria-label={tr`로스팅 날짜 지우기`} onClick={() => set("")}><Close /></button>}</div>;
}

/** 남은 원두. 봉투 사진에서 무게를 읽었으면 이미 적혀 있고, 내릴 때마다 줄어든다. */
export function Left({ left, dose, onOpen }: { left: number | null | undefined; dose: number | null; onOpen: () => void }) {
  const n = cups(left, dose);
  return <button className="left-g" onClick={onOpen}>{left == null ? tr`남은 양 적기` : left <= 0 ? <b>{tr`다 마셨습니다`}</b> : <><b>{tr`${Math.round(left)}g 남음`}</b>{n != null && <small>{n ? tr`${n}번 더` : tr`한 번 내리기에 모자랍니다`}</small>}</>}</button>;
}
const BAGS = [100, 200, 250, 500, 1000];
export function LeftForm({ left, set }: { left: number | null | undefined; set: (g: number | null) => void }) {
  const [g, setG] = useState(left ? String(Math.round(left)) : ""), ok = +g > 0 && +g <= 5000;
  return <><p>{tr`내릴 때마다 쓴 만큼 줄어듭니다.`}</p><h3>{tr`새 봉투`}</h3><div className="tabs" role="group" aria-label={tr`새 봉투`}>{BAGS.map((n) => <button key={n} onClick={() => set(n)}><span>{n < 1000 ? `${n}g` : `${n / 1000}kg`}</span></button>)}</div>
    <h3>{tr`직접 적기`}</h3><form className="grams" onSubmit={(e) => { e.preventDefault(); if (ok) set(+g); }}><label><span className="sr">{tr`남은 원두(g)`}</span><input inputMode="numeric" value={g} maxLength={4} autoComplete="off" onFocus={(e) => e.target.select()} onChange={(e) => setG(e.target.value.replace(/\D/g, ""))} /><u>g</u></label><button className="main" disabled={!ok}>{tr`저장`}</button></form>
    {left != null && <div className="do">{left > 0 && <button className="quiet" onClick={() => set(0)}>{tr`다 마셨어요`}</button>}<button className="quiet" onClick={() => set(null)}>{tr`적지 않기`}</button></div>}</>;
}

/** 숫자 한 줄. 단추로 조금씩, 또는 숫자를 눌러 바로 적는다. 범위로 적힌 값은 폭을 지킨 채 함께 옮긴다. */
function Row({ name, unit, v, by, was, show = String, set }: { name: string; unit: string; v: number[]; by: number; was?: string; show?: (n: number) => string; set: (v: [number, number]) => void }) {
  const [typed, setTyped] = useState<string | null>(null), one = v[0] === v[1], move = (d: number) => { setTyped(null); set(v.map((x) => +(d > 0 ? Math.floor(x / by + 1e-6) * by + by : Math.ceil(x / by - 1e-6) * by - by).toFixed(1)) as [number, number]); };
  return <div className="num-row"><span>{name}{was && <small>{tr`로스터 ${was}`}</small>}</span><button className="ic" aria-label={tr`${name} 줄이기`} onClick={() => move(-1)}><Minus /></button>
    {one && show === String ? <label><input inputMode="decimal" aria-label={name} value={typed ?? v[0]} onFocus={(e) => e.target.select()} onChange={(e) => { const s = e.target.value.replace(",", ".").replace(/[^\d.]/g, ""); setTyped(s); if (+s > 0) set([+s, +s]); }} onBlur={() => setTyped(null)} /><u>{unit}</u></label> : <output>{range(v, show)}<u>{unit}</u></output>}
    <button className="ic" aria-label={tr`${name} 늘리기`} onClick={() => move(1)}><Plus /></button></div>;
}

/** 로스터의 추출법을 복사해 숫자만 고친다. 로스터의 것은 바뀌지 않는다. */
export function MineSheet({ item, from, said, why, memo, onSave, onDrop, children }: { memo?: boolean; item: Item; from: Recipe; said?: string[]; why?: string | null; onSave: (r: Recipe) => void; onDrop?: () => void; children: (body: ReactNode) => ReactNode }) {
  const [r, set] = useState(from), [link, setLink] = useState(true), [mark, setMark] = useState(from), base = baseOf(from, item.card.recipes), bad = wrong(r), esp = r.method === "espresso";
  // mark: 비율을 셈하는 바탕. 원두 말고 다른 것을 고치면 그때의 값이 새 바탕이 된다
  const put = (x: Recipe) => { set(x); setMark(x); }, was = (now: unknown, old: unknown, text: string | null | undefined) => (base && text && JSON.stringify(now) !== JSON.stringify(old) ? text : undefined), both = (n: number | null) => [n!, n!];
  return children(<>
    <p>{from.source && !base ? tr`${from.source.label.replace(/ ?\(.+\)$/, "").replace(/ 레시피$/, "")} 레시피를 바탕으로 고칩니다.` : said ? tr`${toolName(base ?? { ...r, own: undefined })} 추출법을 맞춰 고쳤습니다. 로스터의 추출법은 그대로 남습니다.` : tr`${toolName(base ?? { ...r, own: undefined })} 추출법을 바탕으로 고칩니다. 로스터의 추출법은 그대로 남습니다.`}</p>
    {why && <p className="hint">{d(why)}</p>}
    {!!said?.length && <ul className="why">{said.map((s) => <li key={s}>{s}</li>)}</ul>}
    <div className="edit">
      {r.dose_g != null && <Row name={tr`원두`} unit="g" by={1} v={both(r.dose_g)} was={was(r.dose_g, base?.dose_g, base?.dose_g ? `${base.dose_g}g` : null)} set={([g]) => set(dose(r, g, link, mark))} />}
      {r.dose_g != null && (r.water_g != null || r.yield_g) && <label className="check"><input type="checkbox" checked={link} onChange={(e) => { setLink(e.target.checked); setMark(r); }} />{esp ? tr`추출량도 같은 비율로 바꾸기` : tr`물도 같은 비율로 바꾸기`}</label>}
      {!esp && r.water_g != null && <Row name={tr`물`} unit="g" by={10} v={both(r.water_g)} was={was(r.water_g, base?.water_g, base?.water_g ? `${base.water_g}g` : null)} set={([g]) => put(total(r, g, r))} />}
      {esp && r.yield_g && <Row name={tr`추출량`} unit="g" by={1} v={r.yield_g} was={was(r.yield_g, base?.yield_g, base?.yield_g && `${range(base.yield_g)}g`)} set={(v) => put({ ...r, yield_g: v })} />}
      {r.temp_c && <Row name={tr`물 온도`} unit="°C" by={1} v={r.temp_c} was={was(r.temp_c, base?.temp_c, base?.temp_c && `${range(base.temp_c)}°C`)} set={(v) => put({ ...r, temp_c: v })} />}
      {r.time_s && <Row name={tr`추출 시간`} unit={esp ? tr`초` : ""} by={esp ? 1 : 5} v={r.time_s} show={esp ? String : clock} was={was(r.time_s, base?.time_s, base?.time_s && range(base.time_s, esp ? (n) => tr`${n}초` : clock))} set={(v) => put({ ...r, time_s: v })} />}
      <label className="line tall"><span>{tr`분쇄`}{was(r.grind, base?.grind, base?.grind) && <small>{tr`로스터 ${base!.grind}`}</small>}</span><input value={d(r.grind) ?? ""} maxLength={100} placeholder={tr`예: 코만단테 22클릭`} onChange={(e) => put({ ...r, grind: e.target.value || null, clicks: undefined })} /></label>
    </div>
    {r.steps.length > 0 && <details><summary>{tr`물 붓는 순서 고치기`}</summary><div className="edit">{r.steps.map((s, i) => <div key={i} className="pour"><h3>{tr`${i + 1}번째`}</h3>
      {s.t != null && i > 0 && <Row name={tr`시각`} unit="" by={5} v={both(s.t)} show={clock} set={([t]) => put(step(r, i, { t }))} />}<Row name={tr`저울 눈금`} unit="g" by={5} v={both(s.to_g)} set={([g]) => put(step(r, i, { to_g: g }))} /></div>)}</div></details>}
    {bad && <p className="err" role="alert">{bad}</p>}
    <div className="save"><button className="main big" disabled={!!bad} onClick={() => onSave({ ...r, why: undefined, grind: r.grind?.trim() || null })}>{tr`저장`}</button></div>{onDrop && <button className="main big line" onClick={onDrop}>{memo ? tr`나만의 레시피와 메모 지우기` : tr`나만의 레시피 지우기`}</button>}
  </>);
}

const WRONG = [["recipe", tr`추출법`], ["bean", tr`원두 설명`], ["sale", tr`판매 여부`], ["link", tr`링크`], ["etc", tr`그 밖에`]] as const;
/** 틀린 정보 알리기. 무엇이 틀렸는지만 고르면 보낼 수 있고, 자세한 내용은 적고 싶을 때만 적는다. */
export function ReportForm({ send, onSent }: { send: (kind: string, words: string) => Promise<unknown>; onSent: () => void }) {
  const [kind, setKind] = useState(""), [words, setWords] = useState(""), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  return <form className="report" onSubmit={async (e) => { e.preventDefault(); if (!kind || busy) return; setBusy(true); setErr(""); try { await send(kind, words.trim()); onSent(); } catch (x) { setErr((x as Error).message); setBusy(false); } }}>
    <h3 id="wrong">{tr`무엇이 다른가요?`}</h3><div className="tabs" role="group" aria-labelledby="wrong">{WRONG.map(([k, t]) => <button type="button" key={k} aria-pressed={k === kind} onClick={() => setKind(k)}><span>{t}</span></button>)}</div>
    <label className="jot"><b>{tr`자세한 내용 (안 적어도 됩니다)`}</b><textarea rows={3} maxLength={500} value={words} onChange={(e) => setWords(e.target.value)} /></label>
    {err && <p className="err" role="alert">{err}</p>}<div className="save"><button className="main big" disabled={!kind} aria-disabled={busy}>{busy ? tr`보내는 중` : tr`보내기`}</button></div></form>;
}
