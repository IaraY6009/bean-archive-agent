import { d, tr } from "./i18n";
import type { Recipe } from "./types";
import data from "../../data/grinders.json";
import tools from "../../data/tools.json";

/** 그라인더마다 눈금 적는 법, 제조사가 적은 권장 범위, 코만단테 클릭에서 환산하는 표. 표가 있는 것은 여러 환산표가 서로 맞는 그라인더뿐이다(data/grinders.json). */
type Grinder = { id: string; name: string; was?: string[]; maker: string; pre: string; unit: string; ranges: Record<string, string | undefined>; same?: boolean; c40?: Record<string, string[] | undefined> };
export const GRINDERS = data as unknown as Grinder[];
const C40 = /(?:코만단테|Comandante)(?: C40| MK\d)?,? (?:약 |about )?(\d+)(?:[~–](\d+))? ?(?:클릭|clicks?)/i;
const WAY: [RegExp, string, string][] = [[/에스프레소/, "esp", "에스프레소"], [/에어로프레스/, "aero", "에어로프레스"], [/프렌치프레스/, "press", "프렌치프레스"], [/모카포트/, "moka", "모카포트"], [/케멕스/, "chemex", "케멕스"], [/클레버|커피메이커|체즈베|델터|OXO/, "", ""], [/./, "drip", "드립"]];

/** 환산표의 한 칸. 표의 끝을 세 클릭까지 벗어난 것은 끝의 간격으로 이어 셈한다. 조금씩 맞춰 가다 표를 벗어났을 때 눈금을 잃지 않게. */
function edge(g: Grinder, n: number, side: 0 | 1) {
  const t = g.c40, had = t?.[n]?.[side]; if (!t || had) return had; const ks = Object.keys(t).map(Number), low = Math.min(...ks), high = Math.max(...ks), k = n < low ? low : high, by = n < low ? -1 : 1, away = Math.abs(n - k); if (away > 3) return;
  const a = +t[k]![side], v = a + (a - +t[k - by]![side]) * away; return v > 0 ? v.toFixed(t[k]![side].split(".")[1]?.length ?? 0) : undefined;
}

/** 이 그라인더의 눈금으로 적은 글인가. 이름 바로 뒤에 숫자가 와야 해서 "JE"가 "JE 플러스"로 읽히지 않는다. was는 이름을 바꾸기 전에 저장한 레시피에 남은 옛 이름이다. 영어로 볼 때 적은 것도 읽는다. */
const wrote = (g: Grinder, s: string) => [[g.name, g.pre], ...(g.was ?? []).map((n) => [n, g.pre]), [d(g.name), d(g.pre)]].some(([n, pre]) => s.toLowerCase().startsWith(`${n} ${pre}`.toLowerCase()) && /^\d/.test(s.slice(n.length + 1 + pre.length)));
/** 이 추출법의 분쇄도를 내 그라인더 눈금으로. kind: same 로스터가 적은 값 그대로, near 환산한 시작점, usual 로스터가 적지 않아 다른 로스터들의 V60 추출법으로 어림한 것, maker 제조사의 일반 범위. 근거가 없으면 null. */
export function inMine(r: Recipe, id: string | null): { kind: "same" | "near" | "maker" | "usual"; name: string; set: string; note: string } | null {
  const g = GRINDERS.find((x) => x.id === id); if (!g || r.own && r.grind && !g.same && wrote(g, r.grind)) return null;   // 이미 내 그라인더 눈금으로 적은 것
  const m = r.grind?.match(C40), c = r.own && r.clicks, a = c ? `${Math.floor(c[0])}` : m?.[1], b = c ? `${Math.ceil(c[1])}` : m?.[2] ?? a, name = g.name, say = (v: string) => `${g.pre}${v}${g.unit}`;
  if (a && b) {
    const said = a === b ? a : `${a}~${b}`;
    if (g.same) return m?.[0] === r.grind ? null : { kind: "same", name, set: say(said), note: "" };   // 이미 그대로 적혀 있으면 되풀이하지 않는다
    const lo = r.own ? edge(g, +a, 0) : g.c40?.[a]?.[0], hi = r.own ? edge(g, +b, 1) : g.c40?.[b]?.[1];
    if (lo && hi) return { kind: "near", name, set: say(lo === hi ? lo : `${lo}~${hi}`), note: `코만단테 ${said}클릭을 환산한 시작점입니다. 맛을 보고 조절해 주세요.` };
    if (c && m) return null;   // 맞춰 온 분쇄도를 제조사의 넓은 범위로 덮지 않는다
  }
  const u = usual(r), near = u && !g.same ? [g.c40?.[u.lo]?.[0], g.c40?.[u.hi]?.[1]] : u && [u.lo, u.hi];
  if (u && near?.[0] && near[1]) return { kind: "usual", name, set: say(`${near[0]}~${near[1]}`), note: u.note };
  const [, way, word] = WAY.find(([re]) => re.test(r.tool))!, v = g.ranges[way];
  return v ? { kind: "maker", name, set: say(v), note: tr`${g.maker}의 ${word} 권장 범위입니다` } : null;
}
/** 로스터가 분쇄도를 적지 않은 V60 추출법의 참고값. 분쇄도를 밝힌 로스터들의 가운데 절반이다(ingest/tools.py). 다른 도구는 밝힌 로스터가 세 곳이 안 되어 어림하지 않는다. */
export function usual(r: Recipe) {
  if (r.grind || r.method !== "filter" || !/^하리오 V60/.test(r.tool)) return null;
  const c = tools[r.tool.includes("아이스") ? "v60-ice" : "v60"].click;
  return { lo: String(Math.round(c.lo)), hi: String(Math.round(c.hi)), note: `로스터가 분쇄도를 적지 않아, 다른 로스터들의 ${r.tool.includes("아이스") ? "아이스 " : ""}V60 추출법으로 어림한 시작점입니다` };
}
/** 추출법에 적힌 코만단테 클릭. */
export const c40 = (r: Recipe): [number, number] | null => { const m = r.grind?.match(C40); return m ? [+m[1], +(m[2] ?? m[1])] : null; };
export const convertible = (r: Recipe) => C40.test(r.grind ?? "");
