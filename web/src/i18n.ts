import { box, demo } from "./device";

/** 화면의 말. 코드와 저장하는 글은 모두 한국어이고, 영어로 볼 때 보여 주기 직전에만 옮긴다. 그래서 언어를 바꿔도 기록과 레시피가 어긋나지 않는다.
 * 사전은 data/en.json에 있다. ui는 화면 문구, data는 원두와 추출법에 적힌 말과 서버가 보내는 말이다. 숫자는 {0}, {1}로 적고, '25~29'처럼 이어진 범위는 하나로 센다. */
const LANG = "bean.lang", mine = box.getItem(LANG);
/** 고른 언어가 없으면 기기의 언어를 따른다. 쓰는 언어에 한국어가 하나라도 있으면 한국어다. 발표자료 안의 시연은 단추의 글자를 보고 누르므로 늘 한국어다. */
const want = !demo && (mine ? mine === "en" : !navigator.languages.some((x) => /^ko/i.test(x)));
type Words = { ui: Record<string, string>; data: Record<string, string> };
const W = want ? await import("../../data/en.json").then((m) => m.default as Words).catch(() => null) : null;   // 사전을 받지 못하면 한국어로 연다
export const en = !!W;
document.documentElement.lang = en ? "en" : "ko";
export const swap = () => { box.setItem(LANG, en ? "ko" : "en"); location.reload(); };

/** {0}은 값 그대로, {0:day|days}는 숫자와 그에 맞는 낱말. */
const fill = (s: string, v: unknown[]) => s.replace(/\{(\d+)(?::([^|}]*)\|([^}]*))?\}/g, (_, i, one, many) => (many == null ? `${v[+i]}` : `${v[+i]} ${`${v[+i]}` === "1" ? one : many}`));
const HANGUL = /[가-힣]/, NUM = /\d+(?:[.,:]\d+)*(?:~\d+(?:[.,:]\d+)*)?/g;
const look = (s: string) => { const v: string[] = [], hit = W!.data[s.replace(NUM, (n) => `{${v.push(n) - 1}}`)]; return hit == null ? null : fill(hit, v); };
/** 사전에 있는 가장 긴 말부터 이어 붙인다. 모르는 말이 하나라도 있으면 null. */
function join(s: string) {
  const w = s.split(" "), out: string[] = [];
  for (let i = 0, n = 0; i < w.length; i += n) { let hit: string | null = null; for (n = w.length - i; n > 0; n--) { const p = w.slice(i, i + n).join(" "); hit = HANGUL.test(p) ? look(p) : n === 1 ? p : null; if (hit != null) break; } if (hit == null) return null; out.push(hit); }
  return out.join(" ");
}
/** 통째로 찾고, 없으면 문장으로, 그래도 없으면 쉼표와 괄호로 나눠 찾는다. */
const CUTS = [/(\. )/, /(, | \(|\(|\)|·| \+ |: )/];
function part(s: string, k: number): string {
  if (!HANGUL.test(s)) return s;
  const [, a, x, z] = s.match(/^(\s*)(.*?)(\.?\s*)$/s)!, hit = look(x);
  return a + (hit ?? (k < CUTS.length ? x.split(CUTS[k]).map((p) => part(p, k + 1)).join("") : join(x) ?? x)) + z;
}
/** 원두와 추출법에 적힌 말을 옮긴다. 사전에 없는 말은 원문 그대로 둔다. */
export function d(s: string): string;
export function d(s: string | null | undefined): string | null | undefined;
export function d(s: string | null | undefined) { return s && plain(s).replace(/(^|\. )([a-z])(?=..)/g, (x) => (W && HANGUL.test(s) ? x.toUpperCase() : x)); }
const plain = (s: string) => (W && HANGUL.test(s) ? part(s, 0).replace(/(\d)~(?=\d)/g, "$1–") : s);
/** 모두 옮길 수 있을 때만 옮긴다. 이름처럼 반만 옮기면 이상한 말에 쓴다. */
const whole = (s: string) => { const x = plain(s); return HANGUL.test(x) ? s : x; };
/** 사용자가 적은 글. 화면 문구에 끼워 넣어도 옮기지 않는다. */
export const raw = (s: string) => ({ toString: () => s });
/** 화면 문구. 끼워 넣는 값 가운데 자료에서 온 한국어도 함께 옮긴다. */
export function tr(s: TemplateStringsArray, ...v: unknown[]) {
  const x = v.map((y) => (y == null || y === false ? "" : typeof y === "string" ? whole(y) : `${y}`)), hit = W?.ui[s.reduce((a, b, i) => `${a}{${i - 1}}${b}`)];
  return hit == null ? s.reduce((a, b, i) => a + x[i - 1] + b) : fill(hit, x);
}
type Named = { country?: string | null; name: string; name_ko: string; name_en?: string | null; roaster: string; roaster_ko: string; roaster_en?: string | null };
const title = (s: string) => whole(s).replace(/(^|[\s([,])([a-z])(?!e )/g, (x) => x.toUpperCase());
/** 원두와 로스터의 이름. 해외 것은 원래 이름, 국내 것은 영어 이름을 쓰고, 영어 이름을 모르면 봉투에 적힌 한국어 그대로 둔다. */
export const bn = (b: Named) => (!en ? b.name_ko : b.name_en || (b.country === "KR" || !b.country ? title(b.name_ko) : b.name));
export const rn = (b: Named) => (!en ? b.roaster_ko : b.roaster_en || (b.country === "KR" || !b.country ? title(b.roaster_ko) : b.roaster));
