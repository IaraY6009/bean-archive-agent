/** 안드로이드 앱(app/) 안에서 열렸을 때만 있다. 웹뷰에는 음성과 화면 켜 두기가 없어 앱이 대신 한다. */
type App = { version?(): number; update?(): void; refresh?(): void; ready?(): void; get?(k: string): string | null; put?(k: string, v: string | null): void; say(text: string): void; hush(): void; awake(on: boolean): void; tint(top: string, bottom: string): void };
export const app = (window as { BeanApp?: App }).BeanApp;

/** 발표자료 안에 넣어 시연할 때의 원두함 코드(주소 끝의 #demo=코드). 이 브라우저의 원두함은 건드리지 않는다. */
export const demo = window.parent === window ? undefined : location.hash.match(/^#demo=([A-Z0-9-]+)$/)?.[1];
/** 기기에 적어 두는 곳. 시연 중이거나, 다른 사이트의 격리된 틀이라 저장소가 막혀 있으면 창을 닫을 때까지만 기억한다. */
export const box: Pick<Storage, "getItem" | "setItem" | "removeItem"> = (() => {
  if (!demo) try {
    const s = localStorage; if (!app?.get) return s;
    // 앱에서는 원두함 코드와 장비를 앱 저장소에도 적는다. 화면의 저장소가 비워지거나 앱을 다시 깔아도 되찾는다. 원두 사본은 서버에서 다시 받고, 보내지 못한 기록은 두 번 보내지 않게 뺀다
    const both = (k: string) => ["bean.code", "bean.gear", "bean.last", "bean.voice"].includes(k);
    for (let i = 0; i < s.length; i++) { const k = s.key(i)!; if (both(k)) app.put!(k, s.getItem(k)); }   // 이 기능이 없던 버전에서 올라온 기기
    return { getItem: (k) => s.getItem(k) ?? (both(k) ? app!.get!(k) : null), setItem: (k, v) => { s.setItem(k, v); if (both(k)) app!.put!(k, v); }, removeItem: (k) => { s.removeItem(k); if (both(k)) app!.put!(k, null); } };
  } catch { /* 막혀 있다 */ }
  const m = new Map<string, string>(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v), removeItem: (k) => void m.delete(k) };
})();
/** 시연 중에는 발표자료가 봉투 사진이나 이름을 건네고 단추를 대신 누른다. 여기서 누른 쪽 넘김 키는 발표자료에 돌려준다. */
let given = (_: { image?: File; text?: string }) => {}; export const onGiven = (f: typeof given) => { given = f; };
/** 글자가 꼭 맞는 단추가 나올 때까지 기다렸다가 손가락 표시를 옮겨 누른다. 눌렀는지 발표자료에 알린다. */
async function press({ text, wait = 5000, rest = 0, click = true }: { text: string; wait?: number; rest?: number; click?: boolean }) {
  const nap = (ms: number) => new Promise((r) => setTimeout(r, ms)), look = () => [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === text && b.getClientRects().length);
  const end = Date.now() + wait; let b = look(); while (!b && Date.now() < end) { await nap(150); b = look(); }
  const tell = (what: string) => parent.postMessage({ bean: what, text }, "*"); if (!b) return tell("missed");
  tell("seen"); await nap(rest); b = look(); if (!b) return tell("missed");
  b.scrollIntoView({ block: "nearest" }); const r = b.getBoundingClientRect(), d = document.createElement("i"), x = r.x + r.width / 2, y = r.y + r.height / 2;
  d.style.cssText = `position:fixed;z-index:99;left:${x - 26}px;top:${y - 26}px;width:52px;height:52px;border-radius:50%;background:#c98242cc;border:3px solid #fff;box-shadow:0 4px 16px #0005;pointer-events:none`; document.body.append(d);
  await d.animate([{ transform: "translate(120px,150px)", opacity: 0 }, { transform: "none", opacity: 1, offset: 0.75 }, { transform: "scale(.72)", opacity: 1 }], { duration: 900, easing: "ease-in-out" }).finished; d.remove(); if (click) b.click(); tell("pressed");
}
if (demo) {
  addEventListener("message", (e) => {
    if (e.source !== parent) return; const m = e.data;
    if (m?.bean === "photo" && m.file instanceof Blob) given({ image: new File([m.file], "bag.jpg", { type: "image/jpeg" }) });
    else if (m?.bean === "find") given({ text: String(m.text) }); else if (m?.bean === "press") press(m);
  });
  addEventListener("keydown", (e) => { if (["PageDown", "PageUp", "ArrowRight", "ArrowLeft"].includes(e.key) && !(e.target instanceof HTMLInputElement)) { e.preventDefault(); parent.postMessage({ bean: "key", key: e.key }, "*"); } });
}
export const ready = () => { if (demo) parent.postMessage({ bean: "ready" }, "*"); };

/** 브라우저에 있는 한국어 목소리 중 자연스러운 것을 고른다. 인터넷으로 만드는 목소리는 끊겼을 때 소리가 나지 않으므로 뺀다. 없으면 기본 목소리. */
function korean() {
  const all = speechSynthesis.getVoices().filter((v) => /^ko/i.test(v.lang) && (v.localService || navigator.onLine)), rank = (v: SpeechSynthesisVoice) => (/natural|neural|premium/i.test(v.name) ? 0 : /enhanced|google/i.test(v.name) ? 1 : 2);
  return all.sort((a, b) => rank(a) - rank(b))[0] ?? null;
}
if (!app) window.speechSynthesis?.getVoices();   // 목록은 처음 물은 뒤에야 채워진다
export function say(text: string) {
  if (app) return app.say(text);
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.lang = "ko-KR"; u.voice = korean(); speechSynthesis.speak(u);
}
export const hush = () => (app ? app.hush() : window.speechSynthesis?.cancel());

/** 추출하는 동안 화면이 꺼지지 않게 한다. 돌려주는 함수를 부르면 풀린다. */
export function stayAwake() {
  if (app) { app.awake(true); return () => app!.awake(false); }
  let lock: { release(): Promise<void> } | undefined, over = false;
  (navigator as any).wakeLock?.request("screen").then((l: any) => { lock = l; if (over) l.release(); }).catch(() => {});
  return () => { over = true; lock?.release().catch(() => {}); };
}

/** 휴대폰의 상태 표시줄(위)과 앱의 제스처 막대(아래)까지 화면과 같은 색으로 맞춘다. */
export const PAPER = "#ffffff";
export function tint(top = PAPER, bottom = PAPER) { document.querySelector('meta[name="theme-color"]')?.setAttribute("content", top); app?.tint(top, bottom); }

/** 앱의 뒤로 가기 버튼이 부른다. 처리했으면 true, 더 닫을 것이 없으면 false(앱을 나간다). */
export const onBack = (f: () => boolean) => { (window as { beanBack?: () => boolean }).beanBack = f; };
