import type { Brief, Card, Item, Recipe, Result, RunLog, Status, StepEvent } from "./types";
import { box, demo } from "./device";
import { best } from "./gear";
const CODE = "bean.code", COPY = "bean.items";
if (demo) box.setItem(CODE, demo);
export class Offline extends Error {}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(url, init); } catch { throw new Offline("인터넷이 끊겨 있습니다. 저장한 원두는 그대로 볼 수 있습니다."); }
  if (!r.ok) throw Object.assign(new Error((await r.json().catch(() => null))?.detail ?? "서버가 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요."), { status: r.status });
  return r.json();
}
export const code = () => box.getItem(CODE);
export const setCode = (c: string) => box.setItem(CODE, c);
export const copy = (): Item[] => { try { return JSON.parse(box.getItem(COPY) ?? "[]"); } catch { return []; } };
export const keep = (items: Item[]) => box.setItem(COPY, JSON.stringify(items));
let making: Promise<string> | null = null;   // 첫 화면과 첫 검색이 동시에 원두함을 두 개 만들지 않게 한 요청을 함께 기다린다
export async function ensureShelf() {
  const c = code(); if (c) return c;
  making ??= call<{ code: string }>("/api/shelf", { method: "POST" }).then((r) => { const now = code() ?? r.code; setCode(now); return now; }).finally(() => { making = null; });
  return making;
}
/** 서버의 원두함을 읽는다. 아직 보내지 못한 기록이 있으면 먼저 보내고, 지우는 중인 원두는 뺀다. */
export async function peek() {
  const c = await ensureShelf(); await flush().catch(() => {}); const all = await call<Item[]>(`/api/shelf/${c}`), off = todo().filter((t) => t.op === "del");
  return all.filter((i) => !off.some((t) => t.id === i.item && t.bean === i.card.id));
}
/** 이 기기의 코드가 서버에 없을 때(서버를 새로 깔았을 때) 사용자가 고르면 새 원두함으로 시작한다. 옛 코드는 적어 둔다. */
export async function renew() { box.setItem("bean.old", code() ?? ""); box.removeItem(CODE); box.removeItem(TODO); return loadShelf(); }
export const lost = (e: unknown) => (e as { status?: number }).status === 404;
export async function loadShelf() { const items = await peek(); keep(items); return items; }
export const link = async () => call<{ pin: string; seconds: number }>("/api/link", { method: "POST", body: form({ shelf: await ensureShelf() }) });
export const isLinked = async () => (await call<{ linked: boolean }>(`/api/shelf/${await ensureShelf()}/linked`)).linked;
export const linked = (pin: string) => call<{ used: boolean }>(`/api/link/${pin}`);
/** 다른 기기의 번호(또는 보관 코드)로 두 원두함을 하나로 합친다. */
export async function join(key: string) { const c = await ensureShelf(); await dropNow(); const r = await call<{ code: string; items: Item[] }>("/api/join", { method: "POST", body: form({ key, shelf: c }) }); setCode(r.code); keep(r.items); return r.items; }
const form = (o: Record<string, string>) => { const f = new FormData(); for (const k in o) f.set(k, o[k]); return f; };

/** 원두마다 마지막에 쓴 도구를 이 기기에 기억한다. 기억이 없으면 내 도구에 맞는 것, 그것도 없으면 로스터가 앞세운 첫 번째다. */
const LAST = "bean.last", last = (): Record<string, string> => { try { return JSON.parse(box.getItem(LAST) ?? "{}"); } catch { return {}; } }, tool = (r: Recipe) => `${r.tool}|${r.style ?? ""}`;
export const remember = (c: Card, r: Recipe) => box.setItem(LAST, JSON.stringify({ ...last(), [c.id]: tool(r) }));
export const used = (c: Card) => { const t = last()[c.id]; return c.recipes.findIndex((r) => tool(r) === t); };
export const pick = (c: Card) => { const u = used(c); return u >= 0 ? u : Math.max(0, best(c)); };

/** 내리기와 지우기는 기기에 적어 두고 보낸다. 인터넷이 끊기거나 앱을 바로 꺼도 다음에 이어 보내므로 다른 기기와 어긋나지 않는다. */
type Todo = { op: "brew" | "del"; id: number; bean: string; at: number; hold?: boolean };   // hold: 아직 되돌릴 수 있는 지우기
const TODO = "bean.todo", todo = (): Todo[] => { try { return JSON.parse(box.getItem(TODO) ?? "[]"); } catch { return []; } }, put = (t: Todo[]) => box.setItem(TODO, JSON.stringify(t));
const same = (a: Todo, b: Todo) => a.op === b.op && a.id === b.id && a.at === b.at;
export function brewed(i: Item) { put([...todo(), { op: "brew", id: i.item, bean: i.card.id, at: Date.now() }]); return flush(); }
export const drop = (i: Item) => put([...todo(), { op: "del", id: i.item, bean: i.card.id, at: Date.now(), hold: true }]);
export const undrop = (i: Item) => put(todo().filter((t) => !(t.op === "del" && t.id === i.item)));
export function dropNow() { put(todo().map(({ hold, ...t }) => t)); return flush(); }
put(todo().map(({ hold, ...t }) => t));   // 지난번에 되돌리지 않고 닫은 지우기는 그대로 지운다
let sending: Promise<void> | null = null;
function flush(): Promise<void> {
  return (sending ??= (async () => { for (let t; (t = todo().find((x) => !x.hold)); ) {
    const at = `/api/shelf/${await ensureShelf()}/${t.id}`, now = t;
    try { await (t.op === "del" ? call(`${at}?bean=${encodeURIComponent(t.bean)}`, { method: "DELETE" }) : call(`${at}/brewed?ago=${Math.round((Date.now() - t.at) / 1000)}`, { method: "POST" })); }
    catch (e) { const s = (e as { status?: number }).status; if (!s || s >= 500 || s === 429) throw e; }   // 잠깐의 문제면 남겨 두고 다음에 다시 보낸다
    put(todo().filter((x) => !same(x, now))); } })().finally(() => { sending = null; }));
}
export const status = () => call<Status>("/api/status");
export const runs = async () => call<RunLog[]>(`/api/runs/${await ensureShelf()}`);
export const suggest = (q: string, signal: AbortSignal) => call<Brief[]>(`/api/suggest?q=${encodeURIComponent(q)}`, { signal });

/** 폰 사진은 커서 서버가 받지 못할 수 있다. 글자를 읽는 데 충분한 크기로 줄여 보낸다. 못 줄이면 그대로 보낸다. */
async function small(f: File): Promise<Blob> {
  if (f.size < 1e6) return f;
  try {
    const im = await createImageBitmap(f), k = Math.min(1, 1600 / Math.max(im.width, im.height)), c = document.createElement("canvas");
    c.width = Math.round(im.width * k); c.height = Math.round(im.height * k); c.getContext("2d")!.drawImage(im, 0, 0, c.width, c.height); im.close();
    return (await new Promise<Blob | null>((ok) => c.toBlob(ok, "image/jpeg", 0.9))) ?? f;
  } catch { return f; }
}

/** 찾는 과정을 한 줄씩 받다가 마지막 결과를 돌려준다. */
export async function find(p: { text?: string; image?: File; askedBack?: boolean; chosen?: string }, onStep: (s: StepEvent) => void, signal: AbortSignal): Promise<Result> {
  const f = new FormData(); f.set("shelf", await ensureShelf());
  if (p.text) f.set("text", p.text); if (p.image) f.set("image", await small(p.image), "bag.jpg"); if (p.askedBack) f.set("asked_back", "true"); if (p.chosen) f.set("chosen", p.chosen);
  let r: Response;
  try { r = await fetch("/api/find", { method: "POST", body: f, signal }); } catch (e) { if (signal.aborted) throw e; throw new Offline("인터넷이 끊겨 새 원두를 찾을 수 없습니다. 저장한 원두는 그대로 볼 수 있습니다."); }
  if (!r.ok || !r.body) throw new Error((await r.json().catch(() => null))?.detail ?? "서버가 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요.");
  const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = "", last: Result | null = null;
  for (;;) {
    const { value, done } = await rd.read(); if (done) break; buf += value;
    for (let i; (i = buf.indexOf("\n\n")) >= 0; buf = buf.slice(i + 2)) { const e = JSON.parse(buf.slice(6, i)); if (e.type === "step") onStep(e); else last = e; }
  }
  if (!last) throw new Error("찾는 중에 연결이 끊겼습니다. 다시 시도해 주세요.");
  return last;
}
