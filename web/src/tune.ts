import { tr } from "./i18n";
import data from "../../data/tuning.json";
import { history, plan, telling } from "./coach";
import { toolName } from "./format";
import type { Gear } from "./gear";
import { c40, inMine, usual } from "./grind";
import { mineOf, step, wrong } from "./mine";
import type { Item, Recipe } from "./types";

/** 레시피를 조금씩 맞춘다. 무엇을 바꿀지는 AI(server/advise.py의 tune)나 규칙이 고르고, 얼마나 바꿀지는 출처가 있는 자료(data/tuning.json)대로 여기서 셈한다. 분쇄도는 코만단테 클릭으로 셈한 뒤 내 그라인더 눈금으로 옮긴다. */
type Move = { id: string; for: Recipe["method"]; group: "taste" | "bean"; kind: "grind" | "temp" | "yield" | "bloom"; when: string; v: number; days?: number; does: string; source: { label: string }[] };
const MOVES = data.moves as Move[], SPAN = data.temp, TOP = 45;
/** 가장 곱게 갈 수 있는 코만단테 클릭. 드리퍼는 코만단테가 에스프레소로 적은 7~13클릭에 들어가지 않게 14에서 멈춘다. 로스터들이 드리퍼에 적은 것도 14클릭이 가장 곱다. */
export const floor = (r: Recipe) => (r.method === "espresso" ? 8 : 14);
export const PAPERS = data.papers;
const OFFSET = data.tools as unknown as Record<string, [number, number] | undefined>;
type Two = [number, number];

/** 코만단테 클릭으로 본 분쇄도. 로스터가 적지 않은 V60은 다른 로스터들의 값으로 어림한 것이다. */
const clicksOf = (r: Recipe): Two | null => { const u = r.clicks ?? c40(r); if (u) return u; const x = usual(r); return x && [+x.lo, +x.hi]; };
/** 분쇄도를 클릭만큼 옮긴다(+가 굵게). 클릭을 모르면 글로만 적는다. 옮길 수 없으면 null. */
export function shift(r: Recipe, d: Two, g: Gear): Recipe | null {
  const c = clicksOf(r), way = d[0] + d[1] < 0 ? "곱게" : "굵게";
  if (!c) { if (/적힌 것보다|^지난번보다/.test(r.grind ?? "")) return null; return { ...r, grind: r.grind ? `${r.grind} (적힌 것보다 조금 ${way})` : `지난번보다 조금 ${way}` }; }
  const to: Two = [c[0] + d[0], c[1] + d[1]]; if (d[0] < 0 && to[0] < floor(r) || to[1] > TOP) return null;
  return named({ ...r, clicks: to, grind: `코만단테 ${span(to)}클릭` }, g);
}
const span = ([a, b]: Two) => { const lo = Math.floor(a), hi = Math.ceil(b); return lo === hi ? `${lo}` : `${lo}~${hi}`; };
/** 클릭을 내 그라인더 눈금으로 적는다. 환산표가 없는 그라인더면 코만단테로 둔다. */
const named = (r: Recipe, g: Gear): Recipe => { const m = inMine(r, g.grinder); return m?.kind === "near" ? { ...r, grind: `${m.name} ${m.set}` } : r; };
/** 다른 도구로 옮길 때 분쇄도를 얼마나 옮기는가. 두 도구가 같은 표에 있을 때만 안다. */
export const between = (from: string | undefined, to: string): Two | null => { const a = OFFSET[from ?? ""], b = OFFSET[to]; return a && b ? [b[0] - a[1], b[1] - a[0]] : null; };
/** 원두 양이 바뀌면 분쇄도도 바꾼다. 조금 바뀐 것은 그대로 두고, 많이 바뀌어도 max까지만 옮긴다. 출처가 견준 것은 V60 1인용과 2인용이라 그보다 훨씬 먼 양까지 이어 셈하지 않는다. */
export const forDose = (was: number, now: number): Two | null => { const n = now - was; const v = Math.sign(n) * Math.min(data.dose.max, Math.abs(n) * data.dose.per_g); return Math.abs(n) < data.dose.from ? null : [v, v]; };

const days = (on: string) => (Date.now() - Date.parse(`${on}T00:00`)) / 864e5;
/** 아직 반영하지 않은 지난번 맛이나 물 빠짐. 이 레시피로 내린 것만 보고, 레시피를 고친 뒤에는 새로 내려야 다시 센다. 로스터의 추출법에서 만든 나만의 레시피가 있으면 거기서 이어 가므로, 로스터의 것에서는 묻지 않는다. 맞춰 온 것을 덮어쓰지 않게. */
export const pending = (i: Item, r: Recipe) => { const all = i.card.recipes, name = toolName(r, all), t = history(i).find((x) => x.tool === name && telling(x)); return t && plan(t) && t.at > (r.own ? r.at ?? 0 : 0) && (r.own || !mineOf(r, all)) ? t : null; };
const bloomed = (r: Recipe) => r.steps.length > 1 && r.steps[0].label.includes("뜸") && r.steps.every((s) => s.t != null) ? r.steps[1].t! : 0;

/** 지금 이 레시피에서 바꿔 볼 만한 것들. r은 화면에 보이는 레시피, x는 고치기 시작하는 값이다. 로스터가 이 원두에 맞춰 적은 추출법은 가공방식까지 보고 적은 것이라 다시 손대지 않는다. */
export function moves(i: Item, r: Recipe, x: Recipe, taste = true): string[] {
  const last = taste ? pending(i, r) : null, p = last && plan(last), b = i.card.bean, did = r.did ?? [], open = r.scope === "roaster" && !r.own;
  return MOVES.filter((m) => m.for === r.method && (m.group === "taste" ? !!p && m.when === p.when && (!p.only || (m.kind === "grind") === (p.only === "grind")) : !did.includes(m.id) && (m.when === "fresh" ? !!i.roasted && days(i.roasted) <= m.days! : open && new RegExp(m.when).test(b.process ?? "") && !b.process!.includes(",")))
    && (m.kind !== "grind" || m.group === "taste" || !!clicksOf(x) || !!x.grind) && !!tune(x, [m.id], NONE)).filter((m, _, all) => m.group !== "taste" || m.kind !== "grind" || !!clicksOf(x) || !!x.grind || !all.some((y) => y.group === "taste" && y.kind !== "grind")).map((m) => m.id);   // 분쇄도를 모르면 셈할 수 있는 것(물 온도, 추출량)을 바꾼다
}
const WHEN: Record<string, string> = { sour: tr`지난번에 시어서`, bitter: tr`지난번에 써서`, slow: tr`지난번에 물이 느리게 빠져서`, fast: tr`지난번에 물이 빨리 빠져서` };
const NONE: Gear = { grinder: null, tools: [] };

/** 코만단테 클릭 하나를 내 그라인더 눈금으로 부른다. */
export const called = (r: Recipe, n: number, g: Gear) => named({ ...r, own: true, clicks: [n, n], grind: `코만단테 ${span([n, n])}클릭` }, g).grind!;
/** 내 기록에서 찾은 분쇄도로 맞춘다. */
export const toGrind = (r: Recipe, n: number, g: Gear): Recipe | null => { const x = { ...r, clicks: [n, n] as Two, grind: `코만단테 ${span([n, n])}클릭` }; return n < floor(r) || n > TOP ? null : named(x, g); };

/** 고른 것을 셈해서 옮긴다. 옮길 수 없는 것이 하나라도 있으면 null. */
export function tune(r: Recipe, ids: string[], g: Gear): { r: Recipe; said: string[] } | null {
  let x = r; const said: string[] = [];
  for (const m of ids.map((id) => MOVES.find((y) => y.id === id))) {
    if (!m) return null; const by = tr`(${m.source.map((s) => s.label).join(", ")} 안내)`, why = m.group === "taste" ? WHEN[m.when] : m.when === "fresh" ? tr`볶은 지 얼마 안 되어` : /디카페인/.test(m.when) ? tr`디카페인이라서` : tr`발효한 원두라서`;
    if (m.kind === "grind") { const c = clicksOf(x), y = shift(x, [m.v, m.v], g); if (!y) return null; said.push((c ? (m.v < 0 ? tr`${why} 코만단테 ${Math.abs(m.v)}클릭만큼 더 곱게 갑니다 ${by}` : tr`${why} 코만단테 ${Math.abs(m.v)}클릭만큼 더 굵게 갑니다 ${by}`) : m.v < 0 ? tr`${why} 조금 더 곱게 갑니다 ${by}` : tr`${why} 조금 더 굵게 갑니다 ${by}`)); x = y; }
    else if (m.kind === "temp") { const t = x.temp_c?.map((v) => Math.min(SPAN.hi, Math.max(SPAN.lo, v + m.v))) as Two | undefined; if (!t || (m.v > 0 ? t[1] <= x.temp_c![1] : t[0] >= x.temp_c![0]) || t.some((v, k) => (v - x.temp_c![k]) * m.v < 0)) return null; const n = Math.abs(m.v > 0 ? t[1] - x.temp_c![1] : t[0] - x.temp_c![0]); said.push(m.v > 0 ? tr`${why} 물을 ${+n.toFixed(1)}도 더 뜨겁게 합니다 ${by}` : tr`${why} 물을 ${+n.toFixed(1)}도 덜 뜨겁게 합니다 ${by}`); x = { ...x, temp_c: t }; }
    else if (m.kind === "yield") { if (!x.yield_g) return null; const y = x.yield_g.map((v) => Math.round(v * m.v)) as Two; said.push(m.v > 1 ? tr`${why} 추출량을 10분의 1쯤 늘립니다 ${by}` : tr`${why} 추출량을 10분의 1쯤 줄입니다 ${by}`); x = { ...x, yield_g: y }; }
    else { const t = bloomed(x), d = m.v - t; if (t < 20 || d < 5) return null; const late = (s: string | null | undefined) => s?.replace(/(\d+):(\d\d)/g, (all, a, b) => { const n = +a * 60 + +b; return n < t ? all : `${Math.floor((n + d) / 60)}:${String((n + d) % 60).padStart(2, "0")}`; })
        .replace(/(\d+)분(?: (\d+)(?:~(\d+))?초)?( 초반)?/g, (all, a, b, c, soon) => { const n = +a * 60 + +(b ?? 0), say = (v: number) => `${Math.floor(v / 60)}분${v % 60 ? ` ${v % 60}초` : ""}`; return n < t ? all : `${say(n + d)}${c ? `~${say(+a * 60 + +c + d)}` : ""}${soon ? " 안팎" : ""}`; });
      x = { ...x, steps: x.steps.map((s, k) => (k ? { ...step(x, k, {}).steps[k], t: s.t! + d } : /초/.test(s.label) ? { ...s, label: "뜸 들이기" } : s)), time_s: x.time_s && [x.time_s[0] + d, x.time_s[1] + d], note: late(x.note) }; said.push(tr`${why} 뜸을 ${m.v}초까지 늘립니다 ${by}`); }
    x = { ...x, did: [...(x.did ?? []), m.id].slice(-12) };
  }
  return wrong(x) ? null : { r: x, said };
}
/** 서버에 닿지 못했을 때 규칙으로 고른다. 맛에서 하나, 원두에서 하나이고 같은 값을 두 번 바꾸지 않는다. 지난번에 한 것은 뒤로 미룬다. */
export function plain(can: string[], did: string[] = []) {
  const out: Move[] = []; for (const m of can.map((id) => MOVES.find((y) => y.id === id)!).sort((a, b) => +(did.at(-1) === a.id) - +(did.at(-1) === b.id))) if (!out.some((o) => o.group === m.group || o.kind === m.kind)) out.push(m);
  return out.map((m) => m.id);
}
