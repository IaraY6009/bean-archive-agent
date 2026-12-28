import type { Card, Recipe } from "./types";
import { box } from "./device";
import data from "../../data/gear.json";

/** 가진 장비. 이 기기에만 적어 둔다. 어느 추출법을 먼저 펼칠지, 분쇄도를 어떻게 읽을지, 무엇에 맞춰 줄지(adapt.ts)에 쓴다. 로스터의 추출법 자체는 바꾸지 않는다. dose와 basket은 한 번에 쓰는 원두(드리퍼, 에스프레소)이고, 없으면 로스터가 적은 대로다. paper는 물이 빨리 빠지는 종이를 쓸 때만 적는다. */
export type Gear = { grinder: string | null; tools: string[]; dose?: number | null; basket?: number | null; paper?: string | null };
const KEY = "bean.gear";
export const gear = (): Gear => { try { return { grinder: null, tools: [], ...JSON.parse(box.getItem(KEY) ?? "{}") }; } catch { return { grinder: null, tools: [] }; } };
export const setGear = (g: Gear) => box.setItem(KEY, JSON.stringify(g));

/** 고를 수 있는 도구(data/gear.json, 서버의 추천도 같은 파일을 쓴다). re는 로스터가 적은 도구 이름, shape는 물이 빠지는 모양이다. 모양이 같으면 그 도구의 추출법이 없을 때 대신 펼친다. pour는 물을 부어 내리는 도구인가, has는 서버에 그 도구로 내리는 공개 레시피가 있는가. */
type Tool = { id: string; name: string; aka: string; shape: "cone" | "flat" | "trap" | "bypass" | "own"; pour: boolean; has: boolean; re: RegExp };
export const TOOLS: Tool[] = data.map((g) => ({ ...g, re: new RegExp(g.re) }) as Tool);
export const papered = (g: Gear) => TOOLS.some((t) => t.pour && ["cone", "flat"].includes(t.shape) && g.tools.includes(t.id));   // 원뿔이나 바닥이 평평한 종이를 쓰는 도구가 있는가
/** 처음에 펼쳐 둘 도구. 나머지는 글자로 찾거나 더 보기로 연다. 로스터들의 추출법에 많이 나오는 순서다. */
export const COMMON = ["v60", "switch", "wave", "kalita", "origami", "clever", "solo", "orea", "chemex", "aero", "press", "moka", "maker", "esp"];
export const COMMON_GRINDERS = ["c40", "c2", "c3", "jx", "km", "ku", "zp6", "k6", "ode2", "enc"];
export const toolsOf = (r: Recipe) => TOOLS.filter((t) => t.re.test(r.tool));
const iced = (r: Recipe) => r.tool.includes("아이스");

/** 내 도구와 얼마나 맞는가. 0 같은 도구, 1 로스터가 도구를 밝히지 않은 드리퍼, 2 모양이 같은 도구, 3 다른 도구. */
export function fit(r: Recipe, g = gear()): 0 | 1 | 2 | 3 {
  const mine = TOOLS.filter((t) => g.tools.includes(t.id)), its = toolsOf(r);
  if (its.some((t) => mine.includes(t))) return 0;
  const shapes = mine.map((t) => t.shape as string).filter((s) => s !== "own"), pours = mine.some((t) => t.pour || t.id === "clever");
  if (pours && /^드리퍼/.test(r.tool)) return 1;
  return its.some((t) => shapes.includes(t.shape)) ? 2 : 3;
}
/** 내 도구에 가장 맞는 추출법의 자리. 비기면 로스터가 앞세운 순서를 지키고, 숫자가 어긋나 안내할 수 없는 것과 아이스는 뒤로 미룬다. 맞는 것이 없으면 -1. */
export function best(c: Card, g = gear()) {
  if (!g.tools.length) return -1;
  const s = c.recipes.map((r, i) => ({ i, f: fit(r, g), k: fit(r, g) * 4 + (r.mode === "source" ? 6 : 0) + (iced(r) ? 9 : 0) + (r.why && r.own ? 1 : 0) }))   // 추천받은 것보다 로스터의 것이 먼저다
   .filter((x) => x.f < 3);
  return s.length ? s.reduce((a, b) => (b.k < a.k ? b : a)).i : -1;
}
