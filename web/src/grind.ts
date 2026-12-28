import type { Recipe } from "./types";
import data from "../../data/grinders.json";
import tools from "../../data/tools.json";

/** 그라인더마다 눈금 적는 법, 제조사가 적은 권장 범위, 코만단테 클릭에서 환산하는 표. 표가 있는 것은 여러 환산표가 서로 맞는 그라인더뿐이다(data/grinders.json). */
type Grinder = { id: string; name: string; maker: string; pre: string; unit: string; ranges: Record<string, string | undefined>; same?: boolean; c40?: Record<string, string[] | undefined> };
export const GRINDERS = data as unknown as Grinder[];
const C40 = /코만단테(?: C40| MK\d)? (?:약 )?(\d+)(?:~(\d+))?클릭/;
const WAY: [RegExp, string, string][] = [[/에스프레소/, "esp", "에스프레소"], [/에어로프레스/, "aero", "에어로프레스"], [/프렌치프레스/, "press", "프렌치프레스"], [/모카포트/, "moka", "모카포트"], [/케멕스/, "chemex", "케멕스"], [/클레버|커피메이커|체즈베|델터|OXO/, "", ""], [/./, "drip", "드립"]];

/** 이 추출법의 분쇄도를 내 그라인더 눈금으로. kind: same 로스터가 적은 값 그대로, near 환산한 시작점, usual 로스터가 적지 않아 다른 로스터들의 V60 추출법으로 어림한 것, maker 제조사의 일반 범위. 근거가 없으면 null. */
export function inMine(r: Recipe, id: string | null): { kind: "same" | "near" | "maker" | "usual"; name: string; set: string; note: string } | null {
  const g = GRINDERS.find((x) => x.id === id); if (!g) return null;
  const m = r.grind?.match(C40), a = m?.[1], b = m?.[2] ?? a, name = g.name, say = (v: string) => `${g.pre}${v}${g.unit}`;
  if (a && b) {
    const said = a === b ? a : `${a}~${b}`;
    if (g.same) return m![0] === r.grind ? null : { kind: "same", name, set: say(said), note: "" };   // 이미 그대로 적혀 있으면 되풀이하지 않는다
    const lo = g.c40?.[a]?.[0], hi = g.c40?.[b]?.[1];
    if (lo && hi) return { kind: "near", name, set: say(`${lo}~${hi}`), note: `코만단테 ${said}클릭을 환산한 시작점입니다. 맛을 보고 조절해 주세요.` };
  }
  const u = usual(r), near = u && !g.same ? [g.c40?.[u.lo]?.[0], g.c40?.[u.hi]?.[1]] : u && [u.lo, u.hi];
  if (u && near?.[0] && near[1]) return { kind: "usual", name, set: say(`${near[0]}~${near[1]}`), note: u.note };
  const [, way, word] = WAY.find(([re]) => re.test(r.tool))!, v = g.ranges[way];
  return v ? { kind: "maker", name, set: say(v), note: `${g.maker}의 ${word} 권장 범위입니다` } : null;
}
/** 로스터가 분쇄도를 적지 않은 V60 추출법의 참고값. 분쇄도를 밝힌 로스터들의 가운데 절반이다(ingest/tools.py). 다른 도구는 밝힌 로스터가 세 곳이 안 되어 어림하지 않는다. */
export function usual(r: Recipe) {
  if (r.grind || r.method !== "filter" || !/^하리오 V60/.test(r.tool)) return null;
  const c = tools[r.tool.includes("아이스") ? "v60-ice" : "v60"].click;
  return { lo: String(Math.round(c.lo)), hi: String(Math.round(c.hi)), note: `로스터가 분쇄도를 적지 않아, 다른 로스터 ${c.roasters}곳의 ${r.tool.includes("아이스") ? "아이스 " : ""}V60 추출법으로 어림한 시작점입니다` };
}
export const convertible = (r: Recipe) => C40.test(r.grind ?? "");
