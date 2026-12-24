/** 안드로이드 앱(app/) 안에서 열렸을 때만 있다. 웹뷰에는 음성과 화면 켜 두기가 없어 앱이 대신 한다. */
type App = { say(text: string): void; hush(): void; awake(on: boolean): void; tint(top: string, bottom: string): void };
export const app = (window as { BeanApp?: App }).BeanApp;

export function say(text: string) {
  if (app) return app.say(text);
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.lang = "ko-KR"; u.rate = 1.05; speechSynthesis.speak(u);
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
