import { tr } from "./i18n";
import { useEffect, useRef, useState } from "react";
import { app, apple, demo } from "./device";

/** 업데이트. 웹은 새로 고치면 새 화면이 된다. 앱은 새 화면 파일만 받아 바꾸고(screen), 안드로이드 쪽이 바뀐 때만 새 APK를 받아 덮어 깐다(apk). 어느 쪽도 저장한 것을 지우지 않는다. */
const MINE = import.meta.url.match(/index-[\w-]+\.js/)?.[0];
type Newest = { web: string | null; apk: { code: number; name: string } | null };
type Kind = "screen" | "apk";
/** 안드로이드 브라우저에서만 APK를 받게 한다. 서버에 APK가 없으면 단추도 없다. */
const phone = !app && !demo && /Android/.test(navigator.userAgent) && !matchMedia("(display-mode: standalone)").matches;
let file = false;

async function newer(): Promise<Kind | undefined> {
  if (demo || !navigator.onLine) return;
  try {
    const n: Newest = await (await fetch("/api/app", { cache: "no-store" })).json();
    file = phone && !!n.apk;
    if (MINE && n.web && n.web !== MINE && (!app || app.refresh)) return "screen";
    if (app?.update && n.apk && n.apk.code > app.version!()) return "apk";
  } catch { /* 확인하지 못하면 조용히 넘어간다 */ }
}

/** state: "" 새 버전 없음, ready 있음, doing 받는 중, failed 실패. 켤 때와 돌아올 때 확인하되 10분에 한 번만 묻는다. 나중에를 누르면 다시 켜거나 하루가 지날 때까지 조용히 있는다. */
export function useUpdate() {
  const [state, set] = useState<"" | "ready" | "doing" | "failed">(""), [kind, setKind] = useState<Kind>("screen"), [apk, setApk] = useState(false), quiet = useRef(0);
  useEffect(() => {
    app?.ready?.();
    let at = 0; const look = () => { if (document.hidden || Date.now() - at < 6e5) return; at = Date.now(); newer().then((k) => { setApk(file); if (k && Date.now() > quiet.current) set((s) => { if (s) return s; setKind(k); return "ready"; }); }); };
    look(); const id = setInterval(look, 6e5); document.addEventListener("visibilitychange", look);
    (window as { beanUpdate?: (s: string) => void }).beanUpdate = (s) => s === "reload" ? location.reload() : set(s === "ready" ? "ready" : "failed");   // 앱이 부른다. ready는 사용자가 설치를 그만둔 때
    return () => { clearInterval(id); document.removeEventListener("visibilitychange", look); };
  }, []);
  const text = { "": "", ready: kind === "apk" ? tr`새 앱이 있습니다` : tr`새 버전이 있습니다`, doing: kind === "apk" ? tr`새 앱을 받는 중입니다. 앱이 닫히면 다시 열어 주세요` : tr`새 버전을 받는 중입니다`, failed: tr`업데이트하지 못했습니다` }[state];
  return { state, text, apk, later: () => { quiet.current = Date.now() + 864e5; set(""); }, go: () => { if (!app) return location.reload(); set("doing"); if (kind === "apk") app.update!(); else app.refresh!(); } };
}

/** 브라우저의 뒤로 가기도 앱의 뒤로 가기처럼 연 것부터 하나씩 닫는다. 열려 있는 동안만 방문 기록을 하나 더해 두고, 닫을 것이 없으면 그대로 나간다. */
export function useWebBack(open: boolean) {
  const now = useRef(open); now.current = open;
  const mark = () => { if (now.current && !history.state?.bean) history.pushState({ bean: 1 }, ""); };
  useEffect(() => { if (!app && !demo) mark(); }, [open]);
  useEffect(() => {
    if (app || demo) return;
    const f = (e: PopStateEvent) => { if (e.state?.bean) return; if (!now.current) return history.back(); (window as { beanBack?: () => boolean }).beanBack?.(); setTimeout(mark); };
    addEventListener("popstate", f); return () => removeEventListener("popstate", f);
  }, []);
}

/** 크롬이 주는 '앱으로 설치'. 구글이 서명한 앱으로 깔리므로 APK를 따로 받지 않는다. 이미 깔았거나 할 수 없는 곳에서는 null. */
type Prompt = Event & { prompt(): Promise<unknown> };
let kept: Prompt | null = null; const tell = new Set<() => void>();
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); kept = e as Prompt; tell.forEach((f) => f()); });
addEventListener("appinstalled", () => { kept = null; tell.forEach((f) => f()); });
export function useInstall() {
  const [, redraw] = useState(0); useEffect(() => { const f = () => redraw((n) => n + 1); tell.add(f); return () => void tell.delete(f); }, []);
  return kept && !app && !demo ? () => { const p = kept!; kept = null; tell.forEach((f) => f()); p.prompt(); } : null;
}
/** 아이폰에는 설치 창을 띄울 방법이 없어, 단추를 누르면 하는 법을 보여 준다. inside: 카카오톡 같은 앱 안의 브라우저. 여기서는 홈 화면에 추가할 수 없다. */
export const iphone = apple && !app && !demo && !matchMedia("(display-mode: standalone)").matches && !(navigator as { standalone?: boolean }).standalone;
export const inside = /KAKAOTALK|NAVER|Instagram|FBA[NV]|Line\/|DaumApps|Threads/i.test(navigator.userAgent);
