import { tr } from "./i18n";
import type { Item, Recipe, Step } from "./types";

/** 나만의 레시피. 로스터의 추출법을 복사해 숫자만 고친 것이고, 로스터의 것은 그대로 남는다. 추출법마다 하나씩 둘 수 있다. */
export const key = (r: Recipe) => (r.own ? `mine|${r.base}` : `${r.tool}|${r.style ?? ""}`);
/** 어느 추출법을 고친 것인가. 도구와 맛의 방향이 같은 추출법이 둘이면 순서로 가른다. */
const baseKey = (r: Recipe, all: Recipe[]) => { const t = all.filter((x) => !x.own && key(x) === key(r)); return t.length > 1 ? `${key(r)}|${t.indexOf(r)}` : key(r); };
/** 메모를 붙일 레시피의 이름. 로스터의 추출법과 그것을 고친 나만의 레시피는 메모를 따로 갖는다. */
export const spotOf = (r: Recipe, all: Recipe[]) => (r.own ? key(r) : baseKey(r, all));
/** 다른 도구에 맞춘 것은 바탕 이름 뒤에 '@도구'를 붙여, 같은 추출법에서 나온 것끼리 서로 덮어쓰지 않게 한다. */
export const baseOf = (r: Recipe, all: Recipe[]) => all.find((x) => !x.own && baseKey(x, all) === r.base?.replace(/@[\w-]+$/, ""));
export const mineOf = (r: Recipe, all: Recipe[]) => all.find((x) => x.own && x.base === baseKey(r, all));
/** 화면에 쓰는 원두: 나만의 레시피를 로스터의 추출법 앞에 놓는다. 로스터가 추출법을 고쳐 바탕이 없어졌어도 남긴다. */
export const mixed = (i: Item): Item => (i.mine?.length ? { ...i, card: { ...i.card, recipes: [...i.mine, ...i.card.recipes] } } : i);

const r1 = (n: number) => Math.round(n * 10) / 10;
/** 글에 적힌 무게도 같은 비율로 바꾼다. '260g을 세 번에 나눠 붓기'가 옛 숫자로 남지 않게. '커피 1g당 물 3g', '초당 5g'은 비율과 빠르기라 그대로 둔다. */
const grams = (s: string, k: number) => /\dg당/.test(s) ? s : s.replace(/(초당 )?(\d+(?:\.\d+)?)(~(\d+(?:\.\d+)?))?(?= ?(?:g|ml)(?![a-z]))/gi, (all, rate, a, b, c) => rate ? all : `${Math.round(a * k)}${b ? `~${Math.round(c * k)}` : ""}`);
const water = (r: Recipe, k: number): Partial<Recipe> => {
  const steps = r.steps.map((s) => ({ ...s, to_g: Math.round(s.to_g * k), label: grams(s.label, k) }));
  return { steps, water_g: steps.length ? steps[steps.length - 1].to_g : r.water_g && Math.round(r.water_g * k), yield_g: r.yield_g && (r.yield_g.map((x) => Math.round(x * k)) as [number, number]), note: r.note && grams(r.note, k) };
};

/** 고치기 시작할 때의 값. 나눠 붓는 추출법의 총량은 늘 마지막 저울 눈금과 같게 둔다. */
export function start(r: Recipe, all: Recipe[]): Recipe {
  if (r.own) return r;
  const { problems, source, evidence, ...x } = r, end = r.steps.at(-1)?.to_g;
  return { ...x, water_g: end ?? r.water_g, own: true, base: baseKey(r, all), at: 0, scope: "bean", shared_by: 1, evidence: "" };
}
/** 원두 양. link면 물과 추출량도 같은 비율로 따라간다. from은 고치기 전의 것이라 여러 번 눌러도 반올림이 쌓이지 않는다. */
export function dose(r: Recipe, g: number, link: boolean, from: Recipe): Recipe {
  if (!link || !from.dose_g) return { ...r, dose_g: g };
  return { ...r, ...water(from, g / from.dose_g), dose_g: g };
}
export function total(r: Recipe, g: number, from: Recipe): Recipe { const w = from.water_g; if (!w) return { ...r, water_g: g }; const x = { ...r, ...water(from, g / w), yield_g: r.yield_g }; x.water_g = g; if (x.steps.length) x.steps[x.steps.length - 1].to_g = g; return x; }
/** 한 단계를 고친다. 로스터의 말에 시각이나 무게가 들어 있으면 고친 숫자와 어긋나므로 할 일의 이름만 남긴다. */
export function step(r: Recipe, i: number, v: Partial<Step>): Recipe {
  const steps = r.steps.map((s, j) => (j === i ? { ...s, ...v, label: /\d/.test(s.label) ? (s.label.includes("뜸") ? "뜸 들이기" : "붓기") : s.label } : s));
  return { ...r, steps, water_g: steps[steps.length - 1].to_g };
}

const LIMIT: [keyof Recipe, string, number, number][] = [["dose_g", "원두", 5, 60], ["water_g", "물", 60, 1000], ["yield_g", "추출량", 15, 90], ["temp_c", "물 온도", 75, 100], ["time_s", "추출 시간", 10, 720]];
/** 저장할 수 없는 까닭. 없으면 null. 서버의 check.py와 같은 기준이고, 인터넷이 끊겨도 바로 알 수 있게 여기서도 본다. */
export function wrong(r: Recipe): string | null {
  const big = r.tool === "커피메이커" || r.tool === "프렌치프레스";
  for (const [k, name, lo, hi0] of LIMIT) { const hi = big && k === "dose_g" ? 100 : big && k === "water_g" ? 1600 : hi0; for (const x of [r[k]].flat() as (number | null | undefined)[]) if (x != null && !(x >= lo && x <= hi)) return k === "time_s" ? tr`추출 시간은 10초에서 12분 사이로 적어 주세요` : name === "추출량" || name === "물" ? tr`${name}은 ${lo}에서 ${hi} 사이로 적어 주세요` : tr`${name}는 ${lo}에서 ${hi} 사이로 적어 주세요`; }
  const g = r.steps.map((s) => s.to_g), t = r.steps.map((s) => s.t).filter((x) => x != null);
  if (g.some((x, i) => !(x > (g[i - 1] ?? 0)))) return tr`저울 눈금은 앞 단계보다 커야 합니다`;
  if (t.some((x, i) => i > 0 && !(x > t[i - 1]))) return tr`붓는 시각은 앞 단계보다 늦어야 합니다`;
  if (t.length && r.time_s && t[t.length - 1] > r.time_s[1]) return tr`마지막으로 붓는 시각이 추출 시간보다 늦습니다`;
  if (r.dose_g && r.water_g) { const k = r.water_g / r.dose_g, lo = r.tool === "모카포트" ? 4 : r.tool.includes("에어로프레스") ? 5 : r.tool.includes("아이스") ? 6 : 8; if (k < lo || k > 22) return tr`물이 원두의 ${r1(k)}배입니다. ${lo}배에서 22배 사이로 맞춰 주세요`; }
  return null;
}
export const modeOf = (r: Recipe) => (r.method === "espresso" ? "shot" : !r.steps.length ? "plain" : r.steps.every((s) => s.t != null) ? "timed" : "steps") as Recipe["mode"];
