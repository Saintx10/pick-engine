// Network first for today's data, cache as a fallback so the app opens offline.
const C = "blackbox-v23";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(["./", "index.html", "icon.svg", "manifest.webmanifest", "icons/icon-192.png", "lines.js"]))); });
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  e.respondWith(fetch(e.request).then(r => { const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)); return r; })
    .catch(() => caches.match(e.request)));
});
// a half-time call's notification opens the LIVE screen
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(ws => {
    const w = ws[0]; if (w) { w.focus(); w.postMessage?.({show: "live"}); return; }
    return self.clients.openWindow("./#live");
  }));
});
