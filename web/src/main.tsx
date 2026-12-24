import { createRoot } from "react-dom/client";
import "./style.css";
import { App } from "./App";
import { app } from "./device";
createRoot(document.getElementById("root")!).render(<App />);
if ("serviceWorker" in navigator && import.meta.env.PROD && !app) addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
