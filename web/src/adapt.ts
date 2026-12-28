import data from "../../data/tools.json";
import { canBrew, clock } from "./format";
import { fit, TOOLS, toolsOf, type Gear } from "./gear";
import { inMine } from "./grind";
import { dose, mineOf, start, wrong } from "./mine";
import type { Recipe } from "./types";

/** 로스터의 추출법을 내 장비에 맞춘다. 숫자는 두 군데서만 온다: 로스터가 이 원두에 적은 값과, 그 도구의 공식 추출법들의 가운뎃값(data/tools.json). 근거가 없으면 그대로 두고 그렇다고 말한다. */
type Mid = { mid: number; roasters: number; n: number };
const T = data as Record<string, Partial<Record<"dose" | "ratio" | "temp" | "time" | "click", Mid>>>;
/** 물을 부어 내리는 도구. 서로 바꿔도 비율과 붓는 순서를 그대로 쓸 수 있다. 나머지는 담가 두거나 압력으로 내려 방법이 다르다. */
const POUR = TOOLS.filter((t) => t.pour && t.id !== "switch" && (["cone", "flat", "trap"].includes(t.shape) || ["solo", "chemex"].includes(t.id))).map((t) => t.id), LIKE: Record<string, string> = { switch: "clever", neo: "v60" };
const ref = (id: string) => T[LIKE[id] ?? id] ?? {}, by = (m: Mid, id = "") => `${id === "switch" ? "클레버와 스위치 " : ""}공식 추출법 ${m.n}개(로스터 ${m.roasters}곳)`;
const near = (n: number, k: number) => Math.round(n / k) * k;
export type Fitted = { to: string | null; label: string; r: Recipe; said: string[] };

function one(r: Recipe, all: Recipe[], g: Gear, to: (typeof TOOLS)[number] | null): Fitted | null {
  let x = start(r, all); const said: string[] = [], esp = r.method === "espresso", want = esp ? g.basket : to && !POUR.includes(to.id) ? null : g.dose;
  if (to) {
    x = { ...x, tool: to.name, style: null, base: `${x.base}@${to.id}` };
    const m = ref(to.id), was = toolsOf(r).map((t) => ref(t.id)).find((t) => t.time) ?? (/^드리퍼|^원뿔/.test(r.tool) ? T.drip : undefined);
    if (POUR.includes(to.id)) {
      const more = m.time && was?.time && !/아이스/.test(r.tool) ? near(m.time.mid - was.time.mid, 5) : 0;
      const kept = [!(want && want !== x.dose_g) && "원두와 물", x.temp_c && "온도", x.steps.length && "붓는 순서"].filter(Boolean);
      if (kept.length) said.push(`로스터가 적은 그대로 둔 것: ${kept.join(", ")}`);
      if (more && x.time_s) { x.time_s = [x.time_s[0] + more, x.time_s[1] + more]; said.push(`추출 시간을 ${clock(Math.abs(more))} ${more > 0 ? "늘렸습니다" : "줄였습니다"}. ${to.name} ${by(m.time!)}와 견준 차이입니다`); }
      else if (m.time && was?.time && x.time_s) said.push(`추출 시간도 그대로입니다. ${to.name} ${by(m.time)}와 견주어 차이가 없습니다`);
      else if (x.time_s) said.push(`${m.time ? toolsOf(r)[0]?.name ?? r.tool : to.name}의 공식 추출법이 적어 시간은 견주지 못하고 그대로 두었습니다`);
    } else {
      if (!m.time || !x.dose_g) return null;
      const d = m.dose && to.id !== "maker" ? near(m.dose.mid, 1) : x.dose_g, k = m.ratio?.mid ?? (r.water_g && r.dose_g ? r.water_g / r.dose_g : 0); if (!k) return null;
      x = { ...x, dose_g: d, water_g: near(d * k, 5), time_s: [near(m.time.mid, 5), near(m.time.mid, 5)], steps: [], note: null, ratio: null, yield_g: null, temp_c: to.id === "moka" ? null : x.temp_c };
      said.push(`${to.name}는 내리는 방식이 달라 원두, 물, 시간을 ${by(m.time, to.id)}의 가운뎃값으로 바꿨습니다`); if (x.temp_c) said.push("물 온도는 로스터가 적은 그대로입니다");
      x.grind = null;   // 드리퍼의 분쇄도는 맞지 않는다
    }
  }
  if (want && x.dose_g && want !== x.dose_g && (esp ? x.yield_g : x.water_g)) { said.push(`원두를 ${x.dose_g}g에서 ${want}g으로 바꾸고 ${esp ? "추출량" : "물"}도 같은 비율로 맞췄습니다`); x = dose(x, want, true, x); }
  if (!said.length) return null;   // 분쇄도 눈금만 바꾸는 것은 화면의 '내 그라인더'가 이미 보여 준다
  const pour = !to || POUR.includes(to.id), mine = inMine(to?.id === "chemex" ? { ...x, grind: null } : pour ? { ...x, tool: r.tool } : x, g.grinder);   // 케멕스는 종이가 두꺼워 V60의 분쇄도를 그대로 쓰지 않는다
  if (mine && mine.kind !== "same" && !(pour && r.grind && mine.kind === "maker")) {   // 로스터가 적은 분쇄도를 제조사의 넓은 범위로 덮지 않는다
    x.grind = `${mine.name} ${mine.set}`; said.push(`분쇄도: ${mine.note.replace(/입니다.*$/, "입니다")}`); }
  else if (!pour && mine?.kind !== "same") said.push(g.grinder ? "내 그라인더의 이 도구용 눈금은 근거가 없어 비워 두었습니다" : "분쇄도는 비워 두었습니다. 내 장비에서 그라인더를 고르면 채웁니다");
  if (wrong(x)) return null;
  return { to: to?.id ?? null, label: to ? `${to.name}에 맞추기` : "내 장비에 맞추기", r: x, said };
}

/** 지금 보는 추출법을 내 장비에 맞출 수 있는 방법들. 그 도구의 추출법이 이미 있으면 그것을 보면 되므로 만들지 않는다. */
export function fits(r: Recipe, all: Recipe[], g: Gear): Fitted[] {
  if (r.own || r.mode === "source" || !canBrew(r) && !r.dose_g) return [];
  const has = (id: string) => all.some((x) => fit(x, { grinder: null, tools: [id] }) <= 1 && x.tool.includes("아이스") === r.tool.includes("아이스"));
  if (r.method === "espresso") return g.tools.includes("esp") && !mineOf(r, all) ? [one(r, all, g, null)].filter((x) => !!x) : [];
  const here = fit(r, g) <= 1 || !g.tools.some((t) => t !== "esp"), to = TOOLS.filter((t) => t.id !== "esp" && g.tools.includes(t.id) && !has(t.id) && !(r.tool.includes("아이스") && !POUR.includes(t.id)));
  return [...(here && !mineOf(r, all) ? [one(r, all, g, null)] : []), ...to.map((t) => one(r, all, g, t))].filter((x) => !!x);
}
