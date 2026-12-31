// Opens instantly and works without a connection: the app from the phone, the picks from the network when there is one.
const V = "nod-24", SHELL = ["/", "/app.css", "/js/boot.js", "/js/app.js", "/js/ui.js", "/js/screens.js", "/js/match.js", "/js/orb.js", "/js/live.js", "/js/icons.js", "/js/names.js", "/js/look.js", "/js/me.js", "/js/alerts.js", "/js/build.js", "/js/pulse.js", "/js/climb.js", "/js/nudge.js", "/js/people.js", "/js/group.js", "/js/sound.js", "/js/tunes.js", "/js/island.js", "/js/party.js", "/js/guide.js", "/js/lib/number-flow.js", "/js/tailor.js", "/font/wide.woff2", "/font/text.woff2", "/font/text-ext.woff2", "/icon.svg", "/manifest.webmanifest"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(V).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== V).map((x) => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.endsWith(".apk") || u.pathname.startsWith("/api/")) return;
  e.respondWith((async () => {
    const c = await caches.open(V), key = e.request.mode === "navigate" ? "/" : u.pathname;
    try { const r = await fetch(e.request); if (r.ok && (e.request.mode !== "navigate" || u.pathname === "/")) c.put(key, r.clone()); return r; }      // newest first, so a fix reaches everyone at once
    catch { return (await c.match(key)) || Response.error(); }
  })());
});

// an alert arrives. If Nod is open in front of you it says so inside the app; otherwise the phone does. Quietly at night.
self.addEventListener("push", (e) => e.waitUntil((async () => {
  let x = {}; try { x = e.data.json(); } catch { /* an empty one */ } const { title = "Nod", body = "", url = "/", tag = "nod" } = x, open = await self.clients.matchAll({ type: "window", includeUncontrolled: true }), front = open.find((c) => c.focused && c.visibilityState === "visible");
  if (front) return front.postMessage({ alert: { title, body, url, from: x.from } });
  const h = new Date().getHours(), night = h < 7; return self.registration.showNotification(title, { body, icon: x.icon || "/icon-192.png", ...(x.from ? { actions: [{ action: "open", title: "Answer" }] } : {}), badge: "/badge.png", tag, renotify: !night, silent: night, data: { url } });
})()));
self.addEventListener("notificationclick", (e) => { e.notification.close(); const url = new URL(e.notification.data?.url || "/", location.origin).href; e.waitUntil((async () => { const c = (await self.clients.matchAll({ type: "window", includeUncontrolled: true }))[0]; if (c) { try { await c.focus(); c.postMessage({ go: url }); return; } catch { /* then a new one */ } } await self.clients.openWindow(url); })()); });
self.addEventListener("pushsubscriptionchange", (e) => e.waitUntil((async () => { const old = e.oldSubscription, k = old?.options?.applicationServerKey; if (!k) return; const s = e.newSubscription || await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: k }); await fetch("/api/alerts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sub: s.toJSON(), old: old.endpoint }) }); })()));
