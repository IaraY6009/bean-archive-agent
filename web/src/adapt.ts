import { en, tr } from "./i18n";
import data from "../../data/tools.json";
import { canBrew, clock } from "./format";
import { fit, papered, TOOLS, toolsOf, type Gear } from "./gear";
import { c40, inMine, usual } from "./grind";
import { dose, mineOf, start, total, wrong } from "./mine";
import { between, floor, forDose, PAPERS, shift } from "./tune";
import type { Recipe } from "./types";

/** 로스터의 추출법을 내 장비에 맞춘다. 숫자는 자료에서만 온다: 로스터가 이 원두에 적은 값, 그 도구의 공식 추출법들의 가운뎃값(data/tools.json), 분쇄도를 옮기는 폭(data/tuning.json), 방식이 다른 도구는 서버가 골라 준 공개 레시피(follow). 근거가 없으면 그대로 두고 그렇다고 말한다. */
type Mid = { mid: number; roasters: number; n: number };
const T = data as Record<string, Partial<Record<"dose" | "ratio" | "temp" | "time" | "click", Mid>>>;
/** 물을 부어 내리는 도구. 서로 바꿔도 비율과 붓는 순서를 그대로 쓸 수 있다. 나머지는 담가 두거나 압력으로 내려 방법이 다르다. */
const POUR = TOOLS.filter((t) => t.pour && t.id !== "switch" && (["cone", "flat", "trap"].includes(t.shape) || ["solo", "chemex"].includes(t.id))).map((t) => t.id), LIKE: Record<string, string> = { switch: "clever", neo: "v60" };
const ref = (id: string) => T[LIKE[id] ?? id] ?? {}, by = (m: Mid, id = "") => id === "switch" ? tr`클레버와 스위치 공식 추출법 ${m.n}개(로스터 ${m.roasters}곳)` : tr`공식 추출법 ${m.n}개(로스터 ${m.roasters}곳)`;
const near = (n: number, k: number) => Math.round(n / k) * k;
/** 은/는. 영문과 숫자로 끝나는 이름은 "는"으로 읽는다. */
const topic = (s: string) => { if (en) return ""; const c = s.charCodeAt(s.length - 1) - 0xac00; return c >= 0 && c < 11172 && c % 28 ? "은" : "는"; };

/** way: 방식이 다른 도구라 서버에서 공개 레시피를 골라 와야 한다. r은 그것을 받지 못했을 때 쓸 값이고, 그마저 없으면 null이다. */
export type Fitted = { to: string | null; label: string; r: Recipe | null; said: string[]; way?: boolean; why?: string | null };

/** 도구, 원두 양, 종이가 바뀐 만큼 분쇄도를 옮긴다. 셈의 바탕이 되는 클릭이나 글이 없으면 그대로 둔다. */
export function regrind(r: Recipe, x: Recipe, g: Gear, to: string | null, was: number | null): [Recipe, string | null] {
  const u = usual(r), c = r.clicks ?? c40(r) ?? (u ? [+u.lo, +u.hi] as [number, number] : null), from = toolsOf(r)[0]?.id, id = to ?? from, soak = !!id && !POUR.includes(id), why: string[] = []; let d: [number, number] = [0, 0];
  const add = (v: [number, number] | null | undefined, name: string) => { if (v && (v[0] || v[1])) { d = [d[0] + v[0], d[1] + v[1]]; why.push(name); } };
  add(to ? between(from, to) : null, tr`도구`); if (!soak && was && x.dose_g) add(forDose(was, x.dose_g), tr`원두 양`);
  const t = TOOLS.find((y) => y.id === id), p = t && t.pour && ["cone", "flat"].includes(t.shape) && !soak && papered(g) ? PAPERS.find((y) => y.id === g.paper) : null; if (p) add([p.v, p.v], tr`종이 필터`);
  if (!why.length || !d[0] && !d[1] || !c && !r.grind) return [x, null];
  const over = c && d[0] < 0 ? floor(x) - (c[0] + d[0]) : 0, end = over > 0; if (end) d = [Math.min(0, d[0] + over), Math.min(0, d[1] + over)];   // 끝을 넘으면 끝에서 멈추고 그렇다고 말한다
  const y = shift({ ...x, clicks: c ?? undefined, grind: c ? x.grind : r.grind }, d, g); if (!y || y.grind === r.grind && !end) return [x, null];
  if (end && !d[0] && !d[1]) return [y, tr`${why.join(", ")}에 맞추면 더 곱게 가야 하지만, 드리퍼로 쓸 수 있는 가장 고운 쪽이라 분쇄도는 그대로 두었습니다`];
  const n = [...new Set([Math.min(...d.map(Math.abs)), Math.max(...d.map(Math.abs))])].map((v) => +v.toFixed(1)).join(en ? "–" : "~"), fine = d[0] + d[1] < 0;
  return [y, [c ? (fine ? tr`분쇄도를 코만단테 ${n}클릭만큼 더 곱게 했습니다` : tr`분쇄도를 코만단테 ${n}클릭만큼 더 굵게 했습니다`) : fine ? tr`분쇄도를 조금 더 곱게 했습니다` : tr`분쇄도를 조금 더 굵게 했습니다`, end && tr`더 곱게 가면 에스프레소 굵기가 되어 여기서 멈췄습니다`, tr`${why.join(", ")}에 맞춘 시작점이니 맛을 보고 조절해 주세요`, c && !r.clicks && !c40(r) && tr`로스터가 분쇄도를 적지 않아 다른 로스터들의 V60 값에서 셈했습니다`].filter(Boolean).join(". ")];
}

function one(r: Recipe, all: Recipe[], g: Gear, to: (typeof TOOLS)[number] | null): Fitted | null {
  let x = start(r, all); const said: string[] = [], esp = r.method === "espresso", want = esp ? g.basket : to && !POUR.includes(to.id) ? null : g.dose;
  if (to) {
    x = { ...x, tool: to.name, style: null, base: `${x.base}@${to.id}` };
    const m = ref(to.id), was = toolsOf(r).map((t) => ref(t.id)).find((t) => t.time) ?? (/^드리퍼|^원뿔/.test(r.tool) ? T.drip : undefined);
    if (POUR.includes(to.id)) {
      const more = m.time && was?.time && !/아이스/.test(r.tool) ? near(m.time.mid - was.time.mid, 5) : 0;
      const kept = [!(want && want !== x.dose_g) && tr`원두와 물`, x.temp_c && tr`온도`, x.steps.length && tr`붓는 순서`].filter(Boolean);
      if (kept.length) said.push(tr`로스터가 적은 그대로 둔 것: ${kept.join(", ")}`);
      if (more && x.time_s) { x.time_s = [x.time_s[0] + more, x.time_s[1] + more]; said.push(more > 0 ? tr`추출 시간을 ${clock(more)} 늘렸습니다. ${to.name} ${by(m.time!)}와 견준 차이입니다` : tr`추출 시간을 ${clock(-more)} 줄였습니다. ${to.name} ${by(m.time!)}와 견준 차이입니다`); }
      else if (m.time && was?.time && x.time_s) said.push(tr`추출 시간도 그대로입니다. ${to.name} ${by(m.time)}와 견주어 차이가 없습니다`);
      else if (x.time_s) said.push(tr`${m.time ? toolsOf(r)[0]?.name ?? r.tool : to.name}의 공식 추출법이 적어 시간은 견주지 못하고 그대로 두었습니다`);
    } else {
      const none = to.has ? { to: to.id, label: tr`${to.name}에 맞추기`, r: null, said: [], way: true } : null;
      if (!m.time || !x.dose_g) return none;
      const d = m.dose && to.id !== "maker" ? near(m.dose.mid, 1) : x.dose_g, k = m.ratio?.mid ?? (r.water_g && r.dose_g ? r.water_g / r.dose_g : 0); if (!k) return none;
      x = { ...x, dose_g: d, water_g: near(d * k, 5), time_s: [near(m.time.mid, 5), near(m.time.mid, 5)], steps: [], note: null, ratio: null, yield_g: null, temp_c: to.id === "moka" ? null : x.temp_c };
      said.push(tr`${to.name}${topic(to.name)} 내리는 방식이 달라 원두, 물, 시간을 ${by(m.time, to.id)}의 가운뎃값으로 바꿨습니다`); if (x.temp_c) said.push(tr`물 온도는 로스터가 적은 그대로입니다`);
      x.grind = null;   // 드리퍼의 분쇄도는 맞지 않는다
    }
  }
  if (want && x.dose_g && want !== x.dose_g && (esp ? x.yield_g : x.water_g)) { said.push(esp ? tr`원두를 ${x.dose_g}g에서 ${want}g으로 바꾸고 추출량도 같은 비율로 맞췄습니다` : tr`원두를 ${x.dose_g}g에서 ${want}g으로 바꾸고 물도 같은 비율로 맞췄습니다`); x = dose(x, want, true, x); }
  const [y, ground] = esp ? [x, null] : regrind(r, x, g, to?.id ?? null, r.dose_g); if (ground) { x = y; said.push(ground); }
  if (!said.length) return null;   // 분쇄도 눈금만 바꾸는 것은 화면의 '내 그라인더'가 이미 보여 준다
  const pour = !to || POUR.includes(to.id), mine = ground ? null : inMine(pour ? { ...x, tool: r.tool } : x, g.grinder);
  if (mine && mine.kind !== "same" && !(pour && r.grind && mine.kind === "maker")) {   // 로스터가 적은 분쇄도를 제조사의 넓은 범위로 덮지 않는다
    const u = usual(r); x.grind = `${mine.name} ${mine.set}`; if (mine.kind !== "maker") x.clicks = r.clicks ?? c40(r) ?? (u ? [+u.lo, +u.hi] : undefined);   // 다음 조절이 이 눈금에서 이어진다
    said.push(tr`분쇄도: ${mine.note.replace(/입니다.*$/, "입니다")}`); }
  else if (!ground && !pour && mine?.kind !== "same") said.push(g.grinder ? tr`내 그라인더의 이 도구용 눈금은 근거가 없어 비워 두었습니다` : tr`분쇄도는 비워 두었습니다. 내 장비에서 그라인더를 고르면 채웁니다`);
  if (wrong(x)) return null;
  return { to: to?.id ?? null, label: to ? tr`${to.name}에 맞추기` : tr`내 장비에 맞추기`, r: x, said, ...(to && !pour && to.has && { way: true }) };
}

/** 방식이 다른 도구로 옮긴다. 붓는 순서와 시간은 공개 레시피(m)를 따르고, 물을 부어 내리는 도구면 물 온도와 비율은 로스터의 것을 지킨다. */
export function follow(r: Recipe, all: Recipe[], g: Gear, id: string, m: Recipe & { id?: string }): Fitted | null {
  const to = TOOLS.find((t) => t.id === id)!, base = start(r, all), soft = to.pour || id === "clever", degrees = /\d ?도/.test(`${m.note ?? ""}${m.steps.map((s) => s.label)}`), said: string[] = [], { id: _, mode, ...way } = m;
  let x: Recipe = { ...base, ...way, tool: to.re.test(m.tool) ? m.tool : to.name, style: null, own: true, base: `${base.base}@${id}`, clicks: undefined, did: undefined, scope: "bean", shared_by: 1, evidence: "", mode };
  const from = m.source!.label.replace(/ ?\(.+\)$/, ""); said.push(tr`${to.name}${topic(to.name)} 내리는 방식이 달라, 붓는 순서와 시간은 ${/레시피|메서드|추출법/.test(from) || en ? from : `${from} 레시피`}를 따랐습니다`);
  if (soft && base.temp_c && !degrees) x.temp_c = base.temp_c; else if (!x.temp_c && base.temp_c && ["press", "aero", "delter"].includes(id)) x.temp_c = base.temp_c;
  const kept = [x.temp_c && x.temp_c === base.temp_c && tr`물 온도`];
  if (soft && g.dose && x.dose_g && g.dose !== x.dose_g) { const y = dose(x, g.dose, true, x); if (!wrong(y)) { said.push(tr`원두를 ${x.dose_g}g에서 ${g.dose}g으로 바꾸고 물도 같은 비율로 맞췄습니다`); x = y; } }
  if (soft && x.dose_g && x.water_g && base.dose_g && base.water_g) { const y = total(x, Math.round((x.dose_g * base.water_g) / base.dose_g), x); if (!wrong(y)) { x = y; kept.push(tr`원두와 물의 비율`); } }
  if (kept.some(Boolean)) said.push(tr`로스터가 적은 그대로 둔 것: ${kept.filter(Boolean).join(", ")}`);
  const [y, ground] = soft || id === "aero" ? regrind(r, x, g, id, null) : [x, null], c = r.clicks ?? c40(r);
  if (ground) { x = y; said.push(ground); }
  else if (c && between(toolsOf(r)[0]?.id, id)) { x = shift({ ...x, clicks: c }, [0, 0], g) ?? x; said.push(tr`분쇄도는 로스터가 적은 그대로입니다`); }
  else { const n = inMine({ ...x, grind: null }, g.grinder); if (n?.kind === "maker") { x.grind = `${n.name} ${n.set}`; said.push(tr`분쇄도: ${n.note}`); } else if (!x.grind) said.push(g.grinder ? tr`내 그라인더의 이 도구용 눈금은 근거가 없어 비워 두었습니다` : tr`분쇄도는 비워 두었습니다. 내 장비에서 그라인더를 고르면 채웁니다`); }
  return wrong(x) ? null : { to: id, label: tr`${to.name}에 맞추기`, r: x, said, way: true };
}

/** 지금 보는 추출법을 내 장비에 맞출 수 있는 방법들. 그 도구의 추출법이 이미 있으면 그것을 보면 되므로 만들지 않는다. */
export function fits(r: Recipe, all: Recipe[], g: Gear): Fitted[] {
  if (r.own || r.mode === "source" || !canBrew(r) && !r.dose_g) return [];
  const has = (id: string) => all.some((x) => fit(x, { grinder: null, tools: [id] }) <= 1 && x.tool.includes("아이스") === r.tool.includes("아이스"));
  if (r.method === "espresso") return g.tools.includes("esp") && !mineOf(r, all) ? [one(r, all, g, null)].filter((x) => !!x) : [];
  const here = fit(r, g) <= 1 || !g.tools.some((t) => t !== "esp"), to = TOOLS.filter((t) => t.id !== "esp" && g.tools.includes(t.id) && !has(t.id) && !(r.tool.includes("아이스") && !POUR.includes(t.id)));
  return [...(here && !mineOf(r, all) ? [one(r, all, g, null)] : []), ...to.map((t) => one(r, all, g, t))].filter((x) => !!x);
}
