// 화면 파일을 기기에 보관해 인터넷이 끊겨도 원두함과 타이머가 열린다. API 응답은 보관하지 않는다.
const C = "bean-v6";
self.addEventListener("install", (e) => e.waitUntil(caches.open(C).then((c) => c.addAll(["/", "/icon.svg"])).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== C).map((x) => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || /^\/(api|app)\//.test(u.pathname)) return;
  const page = e.request.mode === "navigate";
  e.respondWith(fetch(e.request).then((r) => { if (r.ok) { const k = r.clone(); caches.open(C).then((c) => c.put(page ? "/" : e.request, k)); } return r; }).catch(() => caches.match(page ? "/" : e.request)));
});
