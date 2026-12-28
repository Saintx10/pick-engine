// Opens instantly and works without a connection: the app from the phone, the picks from the network when there is one.
const V = "nod-8", SHELL = ["/", "/app.css", "/js/boot.js", "/js/app.js", "/js/ui.js", "/js/screens.js", "/js/match.js", "/js/orb.js", "/js/live.js", "/js/icons.js", "/js/names.js", "/js/look.js", "/js/me.js", "/js/climb.js", "/js/guide.js", "/js/lib/number-flow.js", "/js/tailor.js", "/font/wide.woff2", "/font/text.woff2", "/font/text-ext.woff2", "/icon.svg", "/manifest.webmanifest"];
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
