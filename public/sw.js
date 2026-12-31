// OPENS FROM THE PHONE, never from the internet: the whole app is kept here and shown at once. The picks come from the network when there is one, and the last
// ones known are shown until they do (app.js, load). A new version is fetched in the background, whole or not at all, and is there the next time.
const V = "nod-dev", SHELL = ["/", "/app.css", "/icon.svg", "/manifest.webmanifest"];                     // build.mjs writes the release's own mark here, and every file of the app
const whole = async () => { const c = await caches.open(V); await c.addAll(SHELL.map((u) => new Request(u, { cache: "reload" }))); if (V === "nod-dev") return; const m = V.slice(4); for (const u of ["/js/app.js", "/app.css"]) if (!(await (await c.match(u)).text()).includes(m)) { await caches.delete(V); throw new Error("half of it is still the old one"); } };
self.addEventListener("install", (e) => e.waitUntil(whole().then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== V && x !== "nod-days").map((x) => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url), page = e.request.mode === "navigate"; if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.endsWith(".apk") || u.pathname.startsWith("/api/")) return;
  const key = page ? "/" : u.pathname, day = u.pathname.endsWith(".json");
  e.respondWith((async () => {
    const c = await caches.open(day ? "nod-days" : V); if (!day && V !== "nod-dev") { const kept = await c.match(key); if (kept) return kept; }
    try { const r = await fetch(e.request); if (r.ok && (!page || u.pathname === "/")) c.put(key, r.clone()); return r; } catch { return (await c.match(key)) || Response.error(); }
  })());
});

// an alert arrives. If Nod is open in front of you it says so inside the app; otherwise the phone does. Quietly at night.
self.addEventListener("push", (e) => e.waitUntil((async () => {
  let x = {}; try { x = e.data.json(); } catch { /* an empty one */ } const { title = "Nod", body = "", url = "/", tag = "nod" } = x, open = await self.clients.matchAll({ type: "window", includeUncontrolled: true }), front = open.find((c) => c.focused && c.visibilityState === "visible");
  if (front) return front.postMessage({ alert: { title, body, url, from: x.from } });
  const h = new Date().getHours(), night = h < 7; return self.registration.showNotification(title, { body, icon: x.icon || "/icon-192.png", ...(x.from ? { actions: [{ action: "open", title: "Answer" }] } : {}), badge: "/badge.png", tag, renotify: !night, silent: night, data: { url, i: x.i } });
})()));
self.addEventListener("notificationclick", (e) => { e.notification.close(); const i = e.notification.data?.i; if (i) e.waitUntil(fetch("/api/tap", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: i }) }).catch(() => {})); const url = new URL(e.notification.data?.url || "/", location.origin).href; e.waitUntil((async () => { const c = (await self.clients.matchAll({ type: "window", includeUncontrolled: true }))[0]; if (c) { try { await c.focus(); c.postMessage({ go: url }); return; } catch { /* then a new one */ } } await self.clients.openWindow(url); })()); });
self.addEventListener("pushsubscriptionchange", (e) => e.waitUntil((async () => { const old = e.oldSubscription, k = old?.options?.applicationServerKey; if (!k) return; const s = e.newSubscription || await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: k }); await fetch("/api/alerts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sub: s.toJSON(), old: old.endpoint }) }); })()));
