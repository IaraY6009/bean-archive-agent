import type { Card, Recipe } from "./types";
import { box } from "./device";

/** 가진 장비. 이 기기에만 적어 둔다. 로스터의 숫자는 바꾸지 않고, 어느 추출법을 먼저 펼칠지와 분쇄도를 어떻게 읽을지에만 쓴다. */
export type Gear = { grinder: string | null; tools: string[] };
const KEY = "bean.gear";
export const gear = (): Gear => { try { return { grinder: null, tools: [], ...JSON.parse(box.getItem(KEY) ?? "{}") }; } catch { return { grinder: null, tools: [] }; } };
export const setGear = (g: Gear) => box.setItem(KEY, JSON.stringify(g));

type Shape = "cone" | "flat" | "other";
/** 고를 수 있는 도구. re는 로스터가 적은 도구 이름, shape는 물이 빠지는 모양이다. 모양이 같으면 그 도구의 추출법이 없을 때 대신 펼친다. */
export const TOOLS: { id: string; name: string; re: RegExp; shape: Shape }[] = [
  { id: "v60", name: "하리오 V60", re: /V60|^하리오 드리퍼|^하리오·오리가미|^원뿔형/, shape: "cone" },
  { id: "wave", name: "칼리타 웨이브", re: /칼리타 웨이브|^바닥이 평평한/, shape: "flat" },
  { id: "kalita", name: "칼리타 사다리꼴", re: /^칼리타(?! 웨이브)/, shape: "other" },
  { id: "origami", name: "오리가미", re: /오리가미/, shape: "cone" },
  { id: "switch", name: "하리오 스위치", re: /스위치/, shape: "cone" },
  { id: "clever", name: "클레버", re: /클레버/, shape: "other" },
  { id: "neo", name: "하리오 네오", re: /네오/, shape: "cone" },
  { id: "solo", name: "솔로 드리퍼", re: /솔로/, shape: "other" },
  { id: "orea", name: "오레아", re: /오레아/, shape: "flat" },
  { id: "chemex", name: "케멕스", re: /케멕스/, shape: "other" },
  { id: "aero", name: "에어로프레스", re: /에어로프레스/, shape: "other" },
  { id: "press", name: "프렌치프레스", re: /프렌치프레스/, shape: "other" },
  { id: "moka", name: "모카포트", re: /모카포트/, shape: "other" },
  { id: "maker", name: "커피메이커", re: /커피메이커/, shape: "other" },
  { id: "esp", name: "에스프레소 머신", re: /에스프레소 머신/, shape: "other" },
];
export const toolsOf = (r: Recipe) => TOOLS.filter((t) => t.re.test(r.tool));
const iced = (r: Recipe) => r.tool.includes("아이스");

/** 내 도구와 얼마나 맞는가. 0 같은 도구, 1 로스터가 도구를 밝히지 않은 드리퍼, 2 모양이 같은 도구, 3 다른 도구. */
export function fit(r: Recipe, g = gear()): 0 | 1 | 2 | 3 {
  const mine = TOOLS.filter((t) => g.tools.includes(t.id)), its = toolsOf(r);
  if (its.some((t) => mine.includes(t))) return 0;
  const shapes = mine.map((t) => t.shape as string).filter((s) => s !== "other"), pours = mine.some((t) => !["aero", "press", "moka", "maker", "esp"].includes(t.id));
  if (pours && /^드리퍼/.test(r.tool)) return 1;
  return its.some((t) => shapes.includes(t.shape)) ? 2 : 3;
}
/** 내 도구에 가장 맞는 추출법의 자리. 비기면 로스터가 앞세운 순서를 지키고, 숫자가 어긋나 안내할 수 없는 것과 아이스는 뒤로 미룬다. 맞는 것이 없으면 -1. */
export function best(c: Card, g = gear()) {
  if (!g.tools.length) return -1;
  const s = c.recipes.map((r, i) => ({ i, f: fit(r, g), k: fit(r, g) * 4 + (r.mode === "source" ? 6 : 0) + (iced(r) ? 9 : 0) })).filter((x) => x.f < 3);
  return s.length ? s.reduce((a, b) => (b.k < a.k ? b : a)).i : -1;
}
