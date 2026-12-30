import { d, en, tr } from "./i18n";
import type { Brief, Card, Item, Log, Look, Recipe, Result, StepEvent, Word } from "./types";
import { key } from "./mine";
import { app, box, demo } from "./device";
import { best, gear, setGear } from "./gear";
import { GRINDERS } from "./grind";
const CODE = "bean.code", COPY = "bean.items";
if (demo) box.setItem(CODE, demo);
class Offline extends Error {}

/** 서버가 한국어로 준 까닭. */
const said = (x: { detail?: unknown } | null) => (typeof x?.detail === "string" ? d(x.detail) : undefined);
async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try { r = await fetch(url, init); } catch { throw new Offline(tr`인터넷이 끊겨 있습니다. 저장한 원두는 그대로 볼 수 있습니다.`); }
  if (!r.ok) throw Object.assign(new Error(said(await r.json().catch(() => null)) ?? tr`서버가 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요.`), { status: r.status });
  return r.json();
}
/** 너무 오래 걸리면 그만 기다린다. 서버는 AI를 8초까지만 기다리므로 그보다 넉넉하게 둔다. */
const within = (s: number) => { const c = new AbortController(); setTimeout(() => c.abort(), s * 1000); return c.signal; };
export const code = () => box.getItem(CODE);
const setCode = (c: string) => box.setItem(CODE, c);
export const copy = (): Item[] => { try { return JSON.parse(box.getItem(COPY) ?? "[]"); } catch { return []; } };
export const keep = (items: Item[]) => box.setItem(COPY, JSON.stringify(items));
/** 사파리는 한동안 안 연 사이트의 저장소를 지운다. 서버가 준 쿠키에 코드를 한 벌 두고, 저장소가 비었으면 거기서 되찾는다. 앱과 시연은 쓰지 않는다. */
const web = !app && !demo; let kept = "";
const hold = async () => { const c = code(); if (!web || !c || kept === c) return; await call("/api/keep", { method: "POST", body: form({ shelf: c }) }); kept = c; };
const found = async () => { if (!web) return null; const r = await call<{ code: string | null }>("/api/keep").catch((e) => { if (e instanceof Offline) throw e; return null; }); return r?.code ? { code: r.code } : null; };
const forget = async () => { kept = ""; if (web) await call("/api/keep", { method: "DELETE" }).catch(() => {}); };
let making: Promise<string> | null = null;   // 첫 화면과 첫 검색이 동시에 원두함을 두 개 만들지 않게 한 요청을 함께 기다린다
async function ensureShelf() {
  const c = code(); if (c) return c;
  making ??= found().then((k) => k ?? call<{ code: string }>("/api/shelf", { method: "POST" })).then((r) => { const now = code() ?? r.code; setCode(now); return now; }).finally(() => { making = null; });
  return making;
}
/** 서버의 원두함을 읽는다. 아직 보내지 못한 기록이 있으면 먼저 보내고, 지우는 중인 원두는 뺀다. */
export async function peek() {
  const c = await ensureShelf(); await flush().catch(() => {}); backup().catch(() => {}); hold().catch(() => {}); const all = await call<Item[]>(`/api/shelf/${c}`), off = todo().filter((t) => t.op === "del");
  return all.filter((i) => !off.some((t) => t.id === i.item && t.bean === i.card.id));
}
/** 이 기기의 코드가 서버에 없을 때(서버를 새로 깔았을 때) 사용자가 고르면 새 원두함으로 시작한다. 옛 코드는 적어 둔다. */
export async function renew() { await forget(); box.setItem("bean.old", code() ?? ""); box.removeItem(CODE); box.removeItem(TODO); box.removeItem(SAVED); return loadShelf(); }
/** 이 기기에 저장한 원두도, 아직 보내지 못한 기록도 없는가. 오래 비어 있던 원두함은 서버가 정리하므로(server/store.py의 tidy) 이때는 묻지 않고 새로 만든다. */
export const blank = () => !copy().length && !todo().length;
export const lost = (e: unknown) => (e as { status?: number }).status === 404;
export async function loadShelf() { const items = await peek(); keep(items); return items; }
export const link = async () => call<{ pin: string; seconds: number }>("/api/link", { method: "POST", body: form({ shelf: await ensureShelf() }) });
export const isLinked = async () => (await call<{ linked: boolean }>(`/api/shelf/${await ensureShelf()}/linked`)).linked;
export const linked = (pin: string) => call<{ used: boolean }>(`/api/link/${pin}`);
/** 다른 기기의 번호(또는 보안 코드)로 두 원두함을 하나로 합친다. 새 폰으로 옮기는 번호면 장비와 설정(kit)도 받는다. */
export const join = (key: string) => enter("/api/join", { key });
async function enter(url: string, how: Record<string, string>) { const c = await ensureShelf(); await dropNow(); const r = await call<{ code: string; items: Item[]; kit?: Kit }>(url, { method: "POST", body: form({ ...how, shelf: c }) }); setCode(r.code); keep(r.items); if (r.kit) unpack(r.kit); return { items: r.items, moved: !!r.kit }; }

/** 새 폰으로 옮기기. 서버에 없고 이 기기에만 있는 것(장비, 마지막에 쓴 도구, 음성)을 번호와 함께 맡긴다. */
type Kit = { grinder: string | null; tools: string[]; dose?: number | null; basket?: number | null; paper?: string | null; last: Record<string, string>; voice: string | null };
export const VOICE = "bean.voice";
export async function move() { const c = await ensureShelf(); await dropNow(); return call<{ pin: string; seconds: number }>("/api/move", { method: "POST", body: form({ shelf: c, kit: packed() }) }); }
const packed = () => JSON.stringify({ ...gear(), last: last(), voice: box.getItem(VOICE) } satisfies Kit), NONE = JSON.stringify({ grinder: null, tools: [], last: {}, voice: null } satisfies Kit);
/** 폰을 잃어버려도 장비와 설정이 돌아오게, 바뀔 때마다 서버에 사본을 둔다. 아무것도 고르지 않은 기기는 보내지 않는다. */
const SAVED = "bean.saved";
async function backup() { const k = packed(); if (k === (box.getItem(SAVED) ?? NONE)) return; await call(`/api/shelf/${await ensureShelf()}/kit`, { method: "POST", body: form({ kit: k }) }); box.setItem(SAVED, k); }
/** 폰을 잃어버렸을 때를 위한 아이디와 비밀번호. 정하고, 확인하고, 새 폰에서 되찾는다. */
export const guarded = async () => (await call<{ who: string | null }>(`/api/shelf/${await ensureShelf()}/guard`)).who;
/** 폰이 고장 나면 되찾을 길이 없는 사람에게만 분실 대비를 권한다. 첫 원두를 저장했을 때와 다섯 개가 넘었을 때, 많아야 두 번이다. */
const ASKED = "bean.asked", times = () => Number(box.getItem(ASKED) ?? 0);
export const unsafe = async (n: number) => !demo && n > 0 && times() < (n >= 5 ? 2 : 1) && !(await isLinked()) && !(await guarded());
export const asked = (n: number) => box.setItem(ASKED, n >= 5 ? "2" : "1");
export const guard = async (who: string, word: string) => (await call<{ who: string }>("/api/guard", { method: "POST", body: form({ shelf: await ensureShelf(), who, word }) })).who;
/** 틀린 정보 알리기. 누가 보냈는지는 서버에 남지 않는다. */
export const report = async (bean: string, recipe: string, kind: string, words: string) => call<{ ok: boolean }>("/api/report", { method: "POST", body: form({ shelf: await ensureShelf(), bean, recipe, kind, words }) });
export const recover = async (who: string, word: string) => enter("/api/recover", { who, word });
function unpack(k: Kit) {
  if (k.grinder || k.tools.length) setGear({ grinder: k.grinder, tools: k.tools, dose: k.dose, basket: k.basket, paper: k.paper });
  box.setItem(LAST, JSON.stringify({ ...last(), ...k.last })); if (k.voice) box.setItem(VOICE, k.voice);
  box.setItem(SAVED, packed());   // 방금 받은 것을 되돌려 보내지 않는다
}
/** 옮긴 뒤 옛 폰을 비운다. 서버의 원두는 지우지 않는다. 보내지 못한 기록이 있으면 먼저 보내고, 못 보내면 비우지 않는다. */
export async function leave(pin: string) {
  await dropNow(); await call("/api/moved", { method: "POST", body: form({ pin, shelf: await ensureShelf() }) }).catch((e) => { if (e instanceof Offline) throw e; });
  for (const k of [CODE, COPY, TODO, LAST, VOICE, SAVED, ASKED, "bean.gear", "bean.old"]) box.removeItem(k); await forget(); location.reload();
}
const form = (o: Record<string, string>) => { const f = new FormData(); for (const k in o) f.set(k, o[k]); return f; };

/** 원두마다 마지막에 쓴 도구를 이 기기에 기억한다. 기억이 없으면 내 도구에 맞는 것, 그것도 없으면 로스터가 앞세운 첫 번째다. */
const LAST = "bean.last", last = (): Record<string, string> => { try { return JSON.parse(box.getItem(LAST) ?? "{}"); } catch { return {}; } };
export const remember = (c: Card, r: Recipe) => box.setItem(LAST, JSON.stringify({ ...last(), [c.id]: key(r) }));
export const used = (c: Card) => { const t = last()[c.id]; return c.recipes.findIndex((r) => key(r) === t); };
export const pick = (c: Card) => { const u = used(c); return u >= 0 ? u : Math.max(0, best(c)); };

/** 내리기와 지우기는 기기에 적어 두고 보낸다. 인터넷이 끊기거나 앱을 바로 꺼도 다음에 이어 보내므로 다른 기기와 어긋나지 않는다. */
type Todo = { op: "brew" | "del" | "roasted" | "left" | "taste" | "log" | "mine" | "jot"; id: number; bean: string; at: number; dose?: number; hold?: boolean; say?: Record<string, string> };   // dose: 내리는 데 쓴 원두, hold: 아직 되돌릴 수 있는 지우기, say: 서버에 보낼 내용
const TODO = "bean.todo", todo = (): Todo[] => { try { return JSON.parse(box.getItem(TODO) ?? "[]"); } catch { return []; } }, put = (t: Todo[]) => box.setItem(TODO, JSON.stringify(t));
const same = (a: Todo, b: Todo) => a.op === b.op && a.id === b.id && a.at === b.at && JSON.stringify(a.say) === JSON.stringify(b.say);
const write = (op: "roasted" | "left" | "taste" | "log" | "mine", i: Item, say: Record<string, string>) => { put([...todo(), { op, id: i.item, bean: i.card.id, at: Date.now(), say }]); return flush(); };
export const setRoasted = (i: Item, on: string) => write("roasted", i, { on });
/** 남은 원두(g). null이면 지운다. */
export const setLeft = (i: Item, g: number | null) => write("left", i, { g: g == null ? "" : String(g) });
/** at은 내린 시각. 같은 시각으로 다시 보내면 앞의 것을 바꾼다. */
export const setTaste = (i: Item, at: number, word: Word | "", tool: string) => write("taste", i, { at: String(at), word, tool });
/** 한 번 내린 기록. 맛과 같은 시각으로 보내 하나로 묶는다. */
export const setLog = (i: Item, { at, ...data }: Log) => write("log", i, { at: String(at), data: JSON.stringify(data) });
/** 간 원두나 다 내린 뒤의 가루 사진을 읽는다. 사진은 서버에 남지 않는다. */
export const look = async (f: File) => { const b = new FormData(); b.set("shelf", await ensureShelf()); b.set("image", await small(f), "look.jpg"); const { kind, sharp, ...look } = await call<{ kind: "ground" | "bed" | "other"; sharp: boolean } & Look>("/api/look", { method: "POST", body: b, signal: within(40) }); return { kind, sharp, look: look as Look }; };
/** 레시피의 메모. 적는 동안 여러 번 저장되므로, 아직 보내지 못한 같은 메모는 새 글로 바꾼다. */
export function setJot(i: Item, recipe: string, words: string) { put([...todo().filter((t) => !(t.op === "jot" && t.bean === i.card.id && t.say?.recipe === recipe)), { op: "jot", id: i.item, bean: i.card.id, at: Date.now(), say: { recipe, words } }]); return flush(); }
export const setMine = (i: Item, recipes: Recipe[]) => write("mine", i, { recipes: JSON.stringify(recipes) });
/** 내 장비로 내리는 레시피를 추천받는다. 원두함에 없는 원두(name)는 추천한 레시피와 함께 담긴다. 이미 받은 것(skip)은 빼고 준다. */
type Advice = { recipe: Recipe & { id: string }; why: string; ai: boolean; left: number; item?: number };
export const advise = async (p: { bean?: string; name?: string; before?: unknown; skip?: string[] }, g = gear()) => call<Advice>("/api/advise", { method: "POST", signal: within(25), body: form({ shelf: await ensureShelf(), gear: JSON.stringify(g.tools), ...(en && { lang: "en" }), skip: JSON.stringify(p.skip ?? []), ...(p.bean && { bean: p.bean }), ...(p.name && { name: p.name.slice(0, 80) }), ...(g.dose && { dose: String(g.dose) }), ...(!!p.before && { before: JSON.stringify(p.before) }) }) });
/** 보고 있는 레시피를 어떻게 맞출지 묻는다. 무엇을 바꿀지만 오고 숫자는 tune.ts가 셈한다. tool은 방식이 다른 도구로 옮길 때만 보낸다. */
type Tuned = { way: (Recipe & { id: string }) | null; moves: string[]; why: string | null; ai: boolean };
export const tune = async (i: Item, r: Recipe, can: string[], tool: string | null, g = gear()) => call<Tuned>("/api/tune", { method: "POST", signal: within(20), body: form({ shelf: await ensureShelf(), bean: i.card.id, recipe: JSON.stringify({ ...r, base: r.base || "-", at: r.at || 1, own: true, why: undefined, source: undefined }), can: JSON.stringify(can), ...(tool && { tool }), ...(g.grinder && { grinder: GRINDERS.find((x) => x.id === g.grinder)?.name ?? "" }), ...(g.dose && r.method === "filter" && { dose: String(g.dose) }) }) });
export function brewed(i: Item, dose: number | null) { put([...todo(), { op: "brew", id: i.item, bean: i.card.id, at: Date.now(), ...(dose && { dose }) }]); return flush(); }
export const drop = (i: Item) => put([...todo(), { op: "del", id: i.item, bean: i.card.id, at: Date.now(), hold: true }]);
export const undrop = (i: Item) => put(todo().filter((t) => !(t.op === "del" && t.id === i.item)));
export function dropNow() { put(todo().map(({ hold, ...t }) => t)); return flush(); }
put(todo().map(({ hold, ...t }) => t));   // 지난번에 되돌리지 않고 닫은 지우기는 그대로 지운다
let sending: Promise<void> | null = null;
function flush(): Promise<void> {
  return (sending ??= (async () => { for (let t; (t = todo().find((x) => !x.hold)); ) {
    const at = `/api/shelf/${await ensureShelf()}/${t.id}`, now = t;
    try { await (t.say ? call(`/api/shelf/${await ensureShelf()}/${t.op}`, { method: "POST", body: form({ bean: t.bean, ...t.say }) }) : t.op === "del" ? call(`${at}?bean=${encodeURIComponent(t.bean)}`, { method: "DELETE" }) : call(`${at}/brewed?ago=${Math.round((Date.now() - t.at) / 1000)}&dose=${t.dose ?? 0}`, { method: "POST" })); }
    catch (e) { const s = (e as { status?: number }).status; if (!s || s >= 500 || s === 429) throw e; }   // 잠깐의 문제면 남겨 두고 다음에 다시 보낸다
    put(todo().filter((x) => !same(x, now))); } })().finally(() => { sending = null; }));
}
/** 잠든 서버를 첫 검색 전에 깨운다. */
export const wake = () => call("/api/status");
export const suggest = (q: string, signal: AbortSignal) => call<Brief[]>(`/api/suggest?q=${encodeURIComponent(q)}`, { signal });

/** 파일을 바로 풀지 못하는 브라우저에서는 그림으로 띄워 푼다. */
async function drawn(f: File) { const im = new Image(), u = URL.createObjectURL(f); im.src = u; try { await im.decode(); return im; } finally { URL.revokeObjectURL(u); } }
/** 폰 사진은 커서 서버가 받지 못할 수 있다. 글자를 읽는 데 충분한 크기로 줄여 보낸다. 못 줄이면 그대로 보낸다. */
async function small(f: File): Promise<Blob> {
  if (f.size < 1e6 && /jpe?g|png|webp/.test(f.type)) return f;   // 아이폰의 HEIC는 작아도 JPEG로 바꾼다
  try {
    const im = await createImageBitmap(f).catch(() => drawn(f)), k = Math.min(1, 1600 / Math.max(im.width, im.height)), c = document.createElement("canvas");
    c.width = Math.round(im.width * k); c.height = Math.round(im.height * k); c.getContext("2d")!.drawImage(im, 0, 0, c.width, c.height); if ("close" in im) im.close();
    return (await new Promise<Blob | null>((ok) => c.toBlob(ok, "image/jpeg", 0.9))) ?? f;
  } catch { return f; }
}

/** 찾는 과정을 한 줄씩 받다가 마지막 결과를 돌려준다. */
export async function find(p: { text?: string; image?: File; askedBack?: boolean; chosen?: string; roasted?: string; before?: unknown }, onStep: (s: StepEvent) => void, signal: AbortSignal): Promise<Result> {
  const f = new FormData(); f.set("shelf", await ensureShelf());
  if (p.text) f.set("text", p.text); if (p.image) f.set("image", await small(p.image), "bag.jpg"); if (p.askedBack) f.set("asked_back", "true"); if (p.chosen) f.set("chosen", p.chosen); if (p.roasted) f.set("roasted", p.roasted); if (p.before) f.set("before", JSON.stringify(p.before));
  let r: Response;
  try { r = await fetch("/api/find", { method: "POST", body: f, signal }); } catch (e) { if (signal.aborted) throw e; throw new Offline(tr`인터넷이 끊겨 새 원두를 찾을 수 없습니다. 저장한 원두는 그대로 볼 수 있습니다.`); }
  if (!r.ok || !r.body) throw new Error(said(await r.json().catch(() => null)) ?? tr`서버가 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요.`);
  const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = "", last: Result | null = null;
  for (;;) {
    const { value, done } = await rd.read(); if (done) break; buf += value;
    for (let i; (i = buf.indexOf("\n\n")) >= 0; buf = buf.slice(i + 2)) { const e = JSON.parse(buf.slice(6, i)); if (e.type === "step") onStep(e); else last = e; }
  }
  if (!last) throw new Error(tr`찾는 중에 연결이 끊겼습니다. 다시 시도해 주세요.`);
  return last;
}
