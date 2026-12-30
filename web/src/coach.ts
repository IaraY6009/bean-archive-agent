import { d, tr } from "./i18n";
import data from "../../data/tuning.json";
import { toolName } from "./format";
import { toolsOf, type Gear } from "./gear";
import { c40 } from "./grind";
import type { Item, Look, Log, Recipe, Word } from "./types";

/** 다음에 무엇을 신경 쓸지. 사진에서 보이는 것은 AI가 읽고(server/look.py), 물 빠짐과 맛과 지난 기록을 함께 놓고 무엇을 바꿀지는 여기서 규칙으로 정한다. 한 번에 하나만 권한다. 근거는 data/tuning.json의 moves와 signs에 있다. */
type Flow = NonNullable<Log["flow"]>;
const SIGNS = data.signs as Record<"crater" | "slope" | "wall" | "mud" | "dust", { see: string; do: string; source: { label: string } }>;

/** 물이 커피 층을 지나 빠지는 도구인가. 프렌치프레스나 모카포트처럼 빠지는 빠르기를 볼 수 없는 것은 묻지 않는다. */
export const drains = (r: Recipe) => { const t = toolsOf(r); return r.method === "filter" && (t.length ? t.some((x) => x.pour || x.id === "clever" || x.id === "phin") : /^드리퍼/.test(r.tool)); };
/** 잰 시간으로 본 물 빠짐. 로스터가 적은 시간에서 30초 넘게 벗어나야 빠르거나 느리다고 한다. 적힌 시간이 없으면 모른다. 에스프레소는 1초만 벗어나도 다르다. */
export const paced = (r: Recipe, s: number | null): Flow | undefined => { if (s == null || !r.time_s) return; const off = r.method === "espresso" ? 1 : data.pace.off; return s < r.time_s[0] - off ? "fast" : s > r.time_s[1] + off ? "slow" : "ok"; };
/** 이 기록의 물 빠짐. 잰 시간이나 사람이 고른 것만 믿고 사진으로는 정하지 않는다. */
export const flowOf = (l?: Log): Flow | undefined => l?.flow;

/** 한 번 내린 것: 같은 시각의 맛과 기록을 합친 것. */
export type Brewed = { at: number; tool: string; word?: Word; log?: Log };
export function history(i: Item): Brewed[] {
  const m = new Map<number, Brewed>(); for (const t of i.tastes ?? []) m.set(t.at, { at: t.at, tool: t.tool, word: t.word });
  for (const l of i.logs ?? []) m.set(l.at, { ...m.get(l.at), at: l.at, tool: l.tool, log: l }); return [...m.values()].sort((a, b) => b.at - a.at);
}
/** 바꿀 까닭이 되는 말이 있는가: 맛을 적었거나, 물이 빠르거나 느렸다. */
export const telling = (b: Brewed) => !!b.word || ["fast", "slow"].includes(flowOf(b.log) ?? "");

/** 무엇을 바꿀까. when은 data/tuning.json의 갈래, only는 분쇄도만(grind) 또는 분쇄도 말고(rest). 바꿀 것이 없으면 null.
 * 물이 느린데 시었으면 더 곱게 갈수록 막히고, 빠른데 썼으면 더 굵게 갈수록 빨라지므로 분쇄도는 두고 다른 것을 바꾼다. */
export function plan(b: Brewed): { when: "sour" | "bitter" | "slow" | "fast"; only?: "grind" | "rest" } | null {
  const f = flowOf(b.log), mud = b.log?.look?.surface === "mud";
  if (b.word === "good") return null;
  if (b.word === "bitter") return { when: "bitter", only: f === "fast" ? "rest" : f === "slow" || mud ? "grind" : undefined };
  if (b.word === "sour") return { when: "sour", only: f === "slow" || mud ? "rest" : f === "fast" ? "grind" : undefined };
  return f === "slow" || f === "fast" ? { when: f } : null;
}
/** 다음에 할 일 한 문장. */
export function next(b: Brewed, r: Recipe): string {
  const f = flowOf(b.log), mud = b.log?.look?.surface === "mud", p = plan(b), esp = r.method === "espresso", was = f === "slow" ? tr`물이 느리게 빠졌고` : f === "fast" ? tr`물이 빨리 빠졌고` : mud ? tr`가루가 진흙처럼 가라앉았고` : "";
  if (b.word === "good") return tr`다음에도 이대로 내리면 됩니다`;
  if (!p) return "";
  if (p.when === "slow") return tr`물이 느리게 빠졌습니다. 다음에는 더 굵게 갈아 보세요`;
  if (p.when === "fast") return tr`물이 빨리 빠졌습니다. 다음에는 더 곱게 갈아 보세요`;
  const it = p.when === "sour" ? tr`시었습니다` : tr`썼습니다`, more = p.when === "sour", both = tr`${was} ${it}.`;
  if (p.only === "rest") return `${both} ${esp ? (more ? tr`분쇄도는 그대로 두고 추출량을 늘려 보세요` : tr`분쇄도는 그대로 두고 추출량을 줄여 보세요`) : more ? tr`분쇄도는 그대로 두고 물을 더 뜨겁게 해 보세요` : tr`분쇄도는 그대로 두고 물을 덜 뜨겁게 해 보세요`}`;
  if (p.only === "grind") return `${both} ${more ? tr`다음에는 더 곱게 갈아 보세요` : tr`다음에는 더 굵게 갈아 보세요`}`;
  return esp ? (more ? tr`다음에는 추출량을 늘리거나 더 곱게 갈아 보세요` : tr`다음에는 추출량을 줄이거나 더 굵게 갈아 보세요`) : more ? tr`다음에는 더 곱게 갈거나 물을 더 뜨겁게 해 보세요` : tr`다음에는 더 굵게 갈거나 물을 덜 뜨겁게 해 보세요`;
}
type Sign = keyof typeof SIGNS;
const found = (l?: Look): Sign[] => l ? ([l.dust === "many" && "dust", l.surface === "mud" && "mud", l.shape === "crater" ? "crater" : l.shape === "slope" ? "slope" : l.wall === "much" && "wall"] as const).filter((x) => !!x) as Sign[] : [];
/** 사진에서 본 것으로 권하는 것. 맛이 좋았으면 고치라고 하지 않는다. 진흙처럼 가라앉은 것은 분쇄도를 이미 권했으면(plan) 되풀이하지 않는다. full이면 무엇을 보았는지도 함께 말한다. */
export const signs = (b: Brewed, full = false): string[] => b.word === "good" ? [] : found(b.log?.look).filter((k) => k !== "mud" || !plan(b)).map((k) => `${full ? `${d(SIGNS[k].see)}. ` : ""}${d(SIGNS[k].do)} ${tr`(${SIGNS[k].source.label} 안내)`}`);
/** 사진에서 본 것 그대로. 눈에 띄는 것이 없을 때도 무엇을 보았는지는 말한다. */
export function sees(l: Look): string {
  const f = found(l), all = [...f.map((k) => d(SIGNS[k].see)), !f.length && l.shape === "flat" && tr`가루가 평평하게 남았습니다`, !f.length && l.surface === "grain" && tr`진흙처럼 막힌 흔적은 보이지 않습니다`, l.dust === "few" && !l.surface && !l.shape && tr`고운 가루는 많이 보이지 않습니다`].filter(Boolean);
  return all.length ? all.join(". ") : tr`이 사진으로는 알 수 있는 것이 없습니다`;
}

/** 이 기록에 적어 둘 분쇄도. 로스터가 적었거나 내가 맞춘 것만이고, 어림한 값이나 너무 넓은 범위는 적지 않는다. */
export const ground = (r: Recipe): [number, number] | undefined => { const c = r.clicks ?? c40(r); return c && c[1] - c[0] <= 4 ? [c[0], c[1]] : undefined; };
const mid = (v: number[]) => { const s = [...v].sort((a, b) => a - b), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
export type Best = { clicks: number; how: "good" | "between" | "others"; n: number; low?: number; high?: number };
/** 내 기록으로 본 나에게 맞는 분쇄도(코만단테 클릭). 같은 도구와 같은 그라인더로 내린 것만 본다.
 * 이 원두로 좋았던 적이 있으면 그 가운데 값, 없으면 쓰거나 막혔던 가장 굵은 것과 시거나 빨랐던 가장 고운 것의 사이, 그것도 없으면 다른 원두로 세 번 넘게 좋았던 것의 가운데 값이다. 모자라면 말하지 않는다. */
export function best(items: Item[], item: Item, r: Recipe, g: Gear): Best | null {
  const its = toolsOf(r).map((t) => t.id).join(), same = (b: Brewed, i: Item) => { const l = b.log; if (!l?.clicks || (l.grinder ?? null) !== g.grinder) return false; const x = { ...r, tool: b.tool, own: undefined } as Recipe; return (toolsOf(x).map((t) => t.id).join() || b.tool) === (its || toolName(r, i.card.recipes)) && b.tool.includes("아이스") === r.tool.includes("아이스"); };
  const all = (i: Item) => history(i).filter((b) => same(b, i)).map((b) => ({ c: (b.log!.clicks![0] + b.log!.clicks![1]) / 2, p: plan(b), good: b.word === "good" })), here = all(item), good = here.filter((x) => x.good).map((x) => x.c);
  if (good.length) return { clicks: mid(good), how: "good", n: good.length };
  const low = here.filter((x) => x.p && x.p.only !== "rest" && ["bitter", "slow"].includes(x.p.when)).map((x) => x.c), high = here.filter((x) => x.p && x.p.only !== "rest" && ["sour", "fast"].includes(x.p.when)).map((x) => x.c), a = Math.max(...low), b = Math.min(...high);
  if (low.length && high.length && b - a >= 2) return { clicks: Math.round((a + b) / 2), how: "between", n: low.length + high.length, low: a, high: b };
  const far = items.filter((i) => i.item !== item.item).flatMap((i) => all(i).filter((x) => x.good).map((x) => x.c));
  return far.length >= 3 ? { clicks: Math.round(mid(far)), how: "others", n: far.length } : null;
}
