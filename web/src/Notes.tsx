import { useState, type ReactNode } from "react";
import type { Item, Recipe, Taste, Word } from "./types";
import { age, clock, date, day, range, toolName } from "./format";
import { baseOf, dose, step, total, wrong } from "./mine";
import { Close } from "./icons";

/** 내린 뒤의 맛. 한 번 누르면 적히고, 다시 누르면 지운다. */
const WORDS: [Word, string][] = [["good", "좋았어요"], ["sour", "시었어요"], ["bitter", "썼어요"]];
const TIP: Record<Word, string> = { good: "", sour: "너무 시면 더 곱게 갈거나 물을 더 뜨겁게 해 보세요", bitter: "너무 쓰면 더 굵게 갈거나 물을 덜 뜨겁게 해 보세요" };
export function AskTaste({ word, onPick }: { word: Word | ""; onPick: (w: Word | "") => void }) {
  return <section className="taste"><h2 id="taste">맛이 어땠나요?</h2><div role="group" aria-labelledby="taste">{WORDS.map(([w, t]) => <button key={w} aria-pressed={w === word} onClick={() => onPick(w === word ? "" : w)}>{t}</button>)}</div>
    <p role="status">{word && (TIP[word] || "적어 두었습니다")}</p></section>;
}
/** 추출법 화면의 지난번 맛. 이 레시피로 내린 것이 시거나 썼으면 그 자리에서 조절할 수 있다. */
export function LastTaste({ tastes, busy, onTune }: { tastes: Taste[]; busy: boolean; onTune?: () => void }) {
  const t = tastes[0]; if (!t) return null; const said = WORDS.find(([w]) => w === t.word)![1];
  return <div className="tasted"><p><b>{day(t.at / 1000)}</b> {said}<small>{t.tool}</small></p>{onTune && <button className="main line" disabled={busy} onClick={onTune}>{busy ? "맞추는 중" : "맛에 맞춰 조절하기"}</button>}</div>;
}

/** 볶은 날. 글자를 누르면 휴대폰의 날짜 고르기가 열린다. */
export function Roasted({ on, set }: { on: string | null | undefined; set: (d: string) => void }) {
  const now = new Date(), today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  return <div className="roasted"><label><span>{on ? <><b>{age(on)}</b><small>{date(on)}</small></> : "로스팅 날짜 적기"}</span>
    <input type="date" aria-label="로스팅 날짜" value={on ?? ""} max={today} min="2015-01-01" onClick={(e) => { try { e.currentTarget.showPicker(); } catch { /* 오래된 브라우저는 칸을 누르면 스스로 연다 */ } }} onChange={(e) => { const v = e.target.value; if (!v || (v >= "2015-01-01" && v <= today)) set(v); }} /></label>
    {on && <button className="ic" aria-label="로스팅 날짜 지우기" onClick={() => set("")}><Close /></button>}</div>;
}

/** 숫자 한 줄. 단추로 조금씩, 또는 숫자를 눌러 바로 적는다. 범위로 적힌 값은 폭을 지킨 채 함께 옮긴다. */
function Row({ name, unit, v, by, was, show = String, set }: { name: string; unit: string; v: number[]; by: number; was?: string; show?: (n: number) => string; set: (v: [number, number]) => void }) {
  const [typed, setTyped] = useState<string | null>(null), one = v[0] === v[1], move = (d: number) => { setTyped(null); set(v.map((x) => +(d > 0 ? Math.floor(x / by + 1e-6) * by + by : Math.ceil(x / by - 1e-6) * by - by).toFixed(1)) as [number, number]); };
  return <div className="num-row"><span>{name}{was && <small>로스터 {was}</small>}</span><button className="ic" aria-label={`${name} 줄이기`} onClick={() => move(-1)}>−</button>
    {one && show === String ? <label><input inputMode="decimal" aria-label={name} value={typed ?? v[0]} onFocus={(e) => e.target.select()} onChange={(e) => { const s = e.target.value.replace(",", ".").replace(/[^\d.]/g, ""); setTyped(s); if (+s > 0) set([+s, +s]); }} onBlur={() => setTyped(null)} /><u>{unit}</u></label> : <output>{range(v, show)}<u>{unit}</u></output>}
    <button className="ic" aria-label={`${name} 늘리기`} onClick={() => move(1)}>＋</button></div>;
}

/** 로스터의 추출법을 복사해 숫자만 고친다. 로스터의 것은 바뀌지 않는다. */
export function MineSheet({ item, from, said, why, onSave, onDrop, children }: { item: Item; from: Recipe; said?: string[]; why?: string | null; onSave: (r: Recipe) => void; onDrop?: () => void; children: (body: ReactNode) => ReactNode }) {
  const [r, set] = useState(from), [link, setLink] = useState(true), [mark, setMark] = useState(from), base = baseOf(from, item.card.recipes), bad = wrong(r), esp = r.method === "espresso";
  // mark: 비율을 셈하는 바탕. 원두 말고 다른 것을 고치면 그때의 값이 새 바탕이 된다
  const put = (x: Recipe) => { set(x); setMark(x); }, was = (now: unknown, old: unknown, text: string | null | undefined) => (base && text && JSON.stringify(now) !== JSON.stringify(old) ? text : undefined), both = (n: number | null) => [n!, n!];
  return children(<>
    <p>{from.source && !base ? `${from.source.label.replace(/ ?\(.+\)$/, "")} 레시피를 바탕으로 고칩니다.` : <>{toolName(base ?? { ...r, own: undefined })} 추출법을 {said ? "맞춰 고쳤습니다" : "바탕으로 고칩니다"}. 로스터의 추출법은 그대로 남습니다.</>}</p>
    {why && <p className="hint">{why}</p>}
    {!!said?.length && <ul className="why">{said.map((s) => <li key={s}>{s}</li>)}</ul>}
    <div className="edit">
      {r.dose_g != null && <Row name="원두" unit="g" by={1} v={both(r.dose_g)} was={was(r.dose_g, base?.dose_g, base?.dose_g ? `${base.dose_g}g` : null)} set={([g]) => set(dose(r, g, link, mark))} />}
      {r.dose_g != null && (r.water_g != null || r.yield_g) && <label className="check"><input type="checkbox" checked={link} onChange={(e) => { setLink(e.target.checked); setMark(r); }} />{esp ? "추출량" : "물"}도 같은 비율로 바꾸기</label>}
      {!esp && r.water_g != null && <Row name="물" unit="g" by={10} v={both(r.water_g)} was={was(r.water_g, base?.water_g, base?.water_g ? `${base.water_g}g` : null)} set={([g]) => put(total(r, g, r))} />}
      {esp && r.yield_g && <Row name="추출량" unit="g" by={1} v={r.yield_g} was={was(r.yield_g, base?.yield_g, base?.yield_g && `${range(base.yield_g)}g`)} set={(v) => put({ ...r, yield_g: v })} />}
      {r.temp_c && <Row name="물 온도" unit="°C" by={1} v={r.temp_c} was={was(r.temp_c, base?.temp_c, base?.temp_c && `${range(base.temp_c)}°C`)} set={(v) => put({ ...r, temp_c: v })} />}
      {r.time_s && <Row name="추출 시간" unit={esp ? "초" : ""} by={esp ? 1 : 5} v={r.time_s} show={esp ? String : clock} was={was(r.time_s, base?.time_s, base?.time_s && range(base.time_s, esp ? (n) => `${n}초` : clock))} set={(v) => put({ ...r, time_s: v })} />}
      <label className="line tall"><span>분쇄{was(r.grind, base?.grind, base?.grind) && <small>로스터 {base!.grind}</small>}</span><input value={r.grind ?? ""} maxLength={100} placeholder="예: 코만단테 22클릭" onChange={(e) => put({ ...r, grind: e.target.value || null, clicks: undefined })} /></label>
    </div>
    {r.steps.length > 0 && <details><summary>물 붓는 순서 고치기</summary><div className="edit">{r.steps.map((s, i) => <div key={i} className="pour"><h3>{i + 1}번째</h3>
      {s.t != null && i > 0 && <Row name="시각" unit="" by={5} v={both(s.t)} show={clock} set={([t]) => put(step(r, i, { t }))} />}<Row name="저울 눈금" unit="g" by={5} v={both(s.to_g)} set={([g]) => put(step(r, i, { to_g: g }))} /></div>)}</div></details>}
    {bad && <p className="err" role="alert">{bad}</p>}
    <button className="main big" disabled={!!bad} onClick={() => onSave({ ...r, why: undefined, grind: r.grind?.trim() || null })}>저장</button>{onDrop && <button className="main big line" onClick={onDrop}>나만의 레시피 지우기</button>}
  </>);
}
