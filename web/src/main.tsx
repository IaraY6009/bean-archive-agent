import { createRoot } from "react-dom/client";
import "./style.css";
import { App } from "./App";
import { app } from "./device";
createRoot(document.getElementById("root")!).render(<App />);
if (!app && parent === window) navigator.storage?.persist?.().catch(() => {});   // 기기 용량이 모자라도 원두함 코드를 지우지 말아 달라고 청한다
if (import.meta.env.PROD && !app && parent === window) addEventListener("load", () => navigator.serviceWorker?.register("/sw.js").catch(() => {}));
