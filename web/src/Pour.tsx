import { tr } from "./i18n";
import { useId } from "react";
import type { Recipe } from "./types";
import { clock, polite, range, task } from "./format";

/** 단계 이름에 로스터가 적은 '1분 30초까지', '1:00까지'를 초로 읽는다. 없으면 null. */
export function until(label: string) { const m = label.match(/(?:(\d+):(\d\d)|(?:(\d+)분)? ?(?:(\d+)초)?)까지/); if (!m) return null; const s = Number(m[1] ?? m[3] ?? 0) * 60 + Number(m[2] ?? m[4] ?? 0); return s || null; }

const DRIP = /^(?:마지막 )?물이 (?:다|모두) 빠지면 드리퍼를 내린다$/;
/** 추출법의 표. 언제, 저울이 몇 g이 될 때까지, 무엇을 할지 한 줄씩 적는다. 시각을 적지 않은 로스터의 것은 순서만 적는다. */
export function Pours({ r }: { r: Recipe }) {
  const timed = r.steps.every((s) => s.t != null), drip = DRIP.test(r.note ?? "");
  return <table className="pours"><thead><tr><th>{timed ? tr`시각` : tr`순서`}</th><th>{tr`저울 눈금`}</th><th>{tr`할 일`}</th></tr></thead><tbody>
    {r.steps.map((s, i) => { const k = task(r, i); return <tr key={i}><td>{s.t != null ? clock(s.t) : tr`${i + 1}번째`}</td><td>{s.to_g}<small>{tr`g까지`}</small></td><td>{k.text}{k.how && k.how !== k.text && <small>{k.how}</small>}</td></tr>; })}
    {(r.time_s || drip) && <tr className="fin"><td colSpan={2}>{range(r.time_s, clock)}</td><td>{drip ? tr`물이 빠지면 드리퍼 내리기` : tr`추출 끝`}</td></tr>}
  </tbody></table>;
}
/** 표에 다 담기지 않은 로스터의 말. '3분 안에 끝낸다'는 표의 마지막 줄과 같은 시각이면 되풀이하지 않는다. */
export const extra = (r: Recipe) => {
  if (!r.note || (r.steps.length && DRIP.test(r.note))) return "";
  return polite(!r.steps.length ? r.note : r.note.replace(/(?:^|\. )(\d+)분(?: (\d+)초)? 안에 끝낸다$/, (all, m, s) => (+m * 60 + +(s ?? 0) === r.time_s?.[1] ? "" : all)));
};

/** 추출 화면의 계단. 가로는 시간, 높이는 저울 눈금이다. 물이 실제로 얼마나 부어졌는지는 앱이 모르므로 색은 지난 시간만큼만 찬다. */
export type Bar = { name: string; at: string; end?: string; long: number; high: number; is: "done" | "now" | "next" | "goal" | "" ; fill?: number };
export const Water = ({ bars, say }: { bars: Bar[]; say: string }) => <div className={`water ${bars.length > 4 ? "many" : ""}`} role="img" aria-label={say}>{bars.map((b, i) => <div key={i} className={b.is} style={{ flex: `${b.long} 1 0` }}><b>{b.name}</b><s style={{ height: `calc(var(--high) * ${b.high.toFixed(3)})` }}>{b.fill != null && <u style={{ width: `${Math.min(1, Math.max(0, b.fill)) * 100}%` }} />}</s><small>{b.at}{b.end && <em>{b.end}</em>}</small></div>)}</div>;

/** 한 단계가 이어지는 시간. 끝나는 시각을 모르면 앞 단계들의 평균이다. 시각이 없는 추출법은 모두 같은 폭이다. */
export const span = (r: Recipe, i: number) => { const s = r.steps, end = r.time_s?.[1]; return s.some((x) => x.t == null) ? 1 : s[i + 1] ? s[i + 1].t! - s[i].t! : Math.max(15, end ? end - s[i].t! : s[i].t! / Math.max(1, i)); };
/** 추출법 화면의 계단. 추출 화면에서 차오를 것과 같은 그림이다. */
export function Plan({ r }: { r: Recipe }) {
  const s = r.steps, most = Math.max(...s.map((x) => x.to_g), 1);
  return <div className="plan"><Water say={tr`물 붓는 순서: ${s.map((x) => x.t == null ? tr`${x.to_g}g까지` : tr`${clock(x.t)}에 ${x.to_g}g까지`).join(", ")}`} bars={s.map((x, i) => ({ name: `${x.to_g}g`, at: x.t != null ? clock(x.t) : tr`${i + 1}번째`, end: i === s.length - 1 && r.time_s && x.t != null ? clock(r.time_s[1]) : undefined, long: span(r, i), high: x.to_g / most, is: "" }))} /></div>;
}

/** 단계를 더한 양이 적힌 총량과 다를 때. 둘 다 로스터가 적은 숫자라 어느 쪽도 고치지 않고 차이만 보여 준다. */
export const differs = (r: Recipe) => !!r.problems?.[0]?.startsWith("단계별 물을 더하면") && r.steps.length > 0 && r.water_g != null;
export function SumChart({ r, bloom }: { r: Recipe; bloom: boolean }) {
  const id = useId(), W = 640, H = 230, top = 54, bottom = 42, s = r.steps, sum = s[s.length - 1].to_g, all = Math.max(r.water_g!, sum), Y = (g: number) => H - (g / all) * H * 0.92, line = Y(r.water_g!), w = W / s.length;
  const block = (cls: string, clip?: string) => <g className={cls} clipPath={clip}>{s.map((x, i) => <rect key={i} x={i * w} y={Y(x.to_g)} width={w - 6} height={H - Y(x.to_g)} rx="5" />)}</g>;
  return <figure className="sum"><svg viewBox={`0 0 ${W} ${H + top + bottom}`} role="img" aria-label={tr`적힌 총량은 ${r.water_g}g, 단계를 더하면 ${sum}g`}><g transform={`translate(0 ${top})`}>
    <clipPath id={id}><rect x="0" y="-9" width={W} height={line + 9} /></clipPath>
    {block("in")}{sum > r.water_g! && block("over", `url(#${id})`)}<line x1="0" x2={W} y1={line} y2={line} />
    <text className="g" x="0" y={line - 12}>{tr`적힌 총량 ${r.water_g}g`}</text><text className="g" x={W} y={Y(sum) - 14} textAnchor="end">{bloom ? tr`뜸까지 더하면 ${sum}g` : tr`더하면 ${sum}g`}</text>
    {s.map((x, i) => <text key={i} className="add" x={i * w} y={H + 33}>{i ? "+" : ""}{+(x.to_g - (s[i - 1]?.to_g ?? 0)).toFixed(1)}g</text>)}
  </g></svg></figure>;
}
