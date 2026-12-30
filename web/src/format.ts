import { d, en, rn, tr } from "./i18n";
import type { Card, Recipe } from "./types";
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const range = (v: number[] | null, f: (n: number) => string = String) => (!v ? null : v[0] === v[1] ? f(v[0]) : `${f(v[0])}${en ? "–" : "~"}${f(v[1])}`);
export const country: Record<string, string> = { US: tr`미국`, CA: tr`캐나다`, GB: tr`영국`, ES: tr`스페인`, AU: tr`호주`, JP: tr`일본`, KR: tr`한국`, DE: tr`독일`, IT: tr`이탈리아`, FR: tr`프랑스`, NL: tr`네덜란드`, CH: tr`스위스`, IE: tr`아일랜드`, CZ: tr`체코`, SK: tr`슬로바키아`, PL: tr`폴란드`, SI: tr`슬로베니아`, IN: tr`인도`, ZA: tr`남아프리카공화국` };
const methodName = (r: { method: string }) => (r.method === "espresso" ? "에스프레소" : "필터");
/** 도구 단추의 이름. '하리오 V60 (아이스)'는 'V60 아이스'로 줄이고, 같은 도구가 둘이면 로스터가 적은 맛의 방향을 붙인다. */
export const toolName = (r: Recipe, all: Recipe[] = [r]): string => {
  if (r.own) { const { own, ...x } = r, same = all.filter((y) => y.own && !y.why === !r.why && y.tool === r.tool && (y.style ?? null) === (r.style ?? null)); return `${r.why ? "추천" : "나만의"} ${toolName(x, [x, ...all.filter((y) => !y.own && y.tool === r.tool && (y.style ?? null) !== (r.style ?? null))])}${same.length > 1 ? ` ${same.indexOf(r) + 1}` : ""}`; }
  if (!r.tool || r.tool === "에스프레소 머신") return r.tool ? "에스프레소" + twin(r, all) : methodName(r);
  const t = twin(r, all), m = r.tool.replaceAll("·", ", ").match(/^(.+?) \((.+)\)$/), name = m ? `${m[1]} ${m[2]}` : r.tool.replaceAll("·", ", "); return (m || t ? name.replace(/^하리오 (?=V60)/, "") : name) + t;
};
const twin = (r: Recipe, all: Recipe[]) => { const t = all.filter((x) => !x.own && x.tool === r.tool); return t.length < 2 ? "" : r.style ? ` ${r.style.replaceAll("·", ", ")}` : ` ${t.indexOf(r) + 1}`; };
/** 목록의 메모는 '붓는다'로 끝난다. 화면에서는 '붓습니다'로 말한다. */
export const polite = (s: string) => en ? d(s) : s.replace(/([가-힣]+)다(?=$|[.,)])/g, (all, w: string) => {
  if (w.endsWith("는") && w.length > 1) return w.slice(0, -1) + "습니다";
  const c = w.charCodeAt(w.length - 1) - 0xac00, tail = c % 28; return tail === 0 || tail === 4 ? w.slice(0, -1) + String.fromCharCode(0xac00 + c - tail + 17) + "니다" : w + "습니다"; });
/** 한 단계에서 할 일. add는 이번에 더 붓는 양, how는 로스터가 따로 적은 방법이다. */
export const task = (r: Recipe, i: number) => {
  const s = r.steps[i], add = +(s.to_g - (r.steps[i - 1]?.to_g ?? 0)).toFixed(1), next = r.steps[i + 1], bloom = s.label.includes("뜸"), plain = /^(마지막 |\d+번째 )?붓기$|^뜸 들이기$|^\d+g (붓고 )?뜸(들이기)?$/.test(s.label);
  const wait = bloom && s.t != null && next?.t != null ? next.t - s.t : 0;
  return { add, bloom, how: plain ? "" : d(s.label), text: add <= 0 ? d(s.label) : bloom ? (wait ? tr`${add}g 붓고 ${wait}초 기다리기` : tr`${add}g 붓고 뜸 들이기`) : i ? tr`${add}g 더 붓기` : tr`${add}g 붓기` };
};
export const methods = (c: { methods: string[] }) => c.methods.map((m) => d(methodName({ method: m }))).join(", ");
/** 물 붓기를 안내할 수 있는 추출법인가. */
export const canBrew = (r: Recipe) => r.mode !== "source" && !(r.mode === "plain" && !r.time_s);
/** 이름은 알지만 로스터가 추출법을 공개하지 않은 원두. */
export const bare = (c: { bare?: boolean }) => (c.bare ? tr`공개한 추출법 없음` : "");
// 한국에서 살 수 있는지 먼저 알려 준다
export const sale = (c: { country: string | null; ended: boolean }) => c.country === "KR" ? (c.ended ? tr`품절` : "") : c.country ? country[c.country] : "";
export const day = (t: number) => { const d = Math.floor((new Date().setHours(0, 0, 0, 0) - new Date(t * 1000).setHours(0, 0, 0, 0)) / 864e5); return d <= 0 ? tr`오늘` : d === 1 ? tr`어제` : d < 30 ? tr`${d}일 전` : new Date(t * 1000).toLocaleDateString(en ? "en-GB" : "ko-KR"); };
export const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** 볶은 지 며칠. 볶은 날은 한국 날짜이므로 시각 없이 날짜끼리만 뺀다. */
export const age = (s: string) => { const n = Math.round((new Date(new Date().toDateString()).getTime() - new Date(`${s}T00:00`).getTime()) / 864e5); return n <= 0 ? tr`오늘 볶음` : tr`볶은 지 ${n}일`; };
export const date = (s: string) => { const [y, m, d] = s.split("-").map(Number); return en ? `${d} ${MONTH[m - 1]} ${y}` : `${y}년 ${m}월 ${d}일`; };
/** 남은 원두로 몇 번 더 내릴 수 있나. 적어 두지 않았거나 한 번에 쓰는 양을 모르면 null. */
export const cups = (left: number | null | undefined, dose: number | null | undefined) => (left == null ? null : left <= 0 ? 0 : dose ? Math.floor(left / dose + 0.05) : null);
export const facts = (r: Recipe) => [
  r.dose_g != null && { k: "원두", v: `${r.dose_g}`, u: "g" },
  r.method === "espresso" ? r.yield_g && { k: "추출량", v: range(r.yield_g)!, u: "g" } : r.water_g != null && { k: "물", v: `${r.water_g}`, u: "g" },
  (r.dose_g == null || (r.method === "filter" && r.water_g == null)) && r.ratio && { k: "원두와 물", v: r.ratio, u: "" },
  r.temp_c && { k: "물 온도", v: range(r.temp_c)!, u: "°C" },
  r.time_s && { k: "추출 시간", v: r.method === "espresso" ? range(r.time_s)! : range(r.time_s, clock)!, u: r.method === "espresso" ? "초" : "" },
].filter(Boolean) as { k: string; v: string; u: string }[];
export const trust = (c: Card, r: Recipe) => r.why ? tr`내 장비에 맞춰 추천한 레시피` : r.own ? tr`내가 고친 레시피` : c.tier === "bag" ? tr`봉투에 적힌 추출법` : r.scope === "bean" ? tr`이 원두에 맞춘 추출법` : tr`${rn(c.bean)}의 공통 추출법`;
