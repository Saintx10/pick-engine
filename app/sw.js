// Network first for today's data, cache as a fallback so the app opens offline.
const C = "blackbox-v58";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(["./", "index.html", "theme.js", "shell.js", "art.js", "core.js", "memory.js", "plan.js", "finch.js", "app.js", "today.js", "matches.js", "match.js", "live.js", "build.js", "mind.js", "clubs.json", "fonts/grotesk-latin.woff2", "icon.svg", "manifest.webmanifest", "icons/icon-192.png", "icons/apple-180.png"]))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C && k !== "bb-memory").map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url), path = u.pathname;
  // another site's files (ESPN's crests) are the browser's own business. Fetched from here they fall under this
  // script's connect-src 'self' and are refused, which is why no club showed its crest until 22 Dec 2026.
  if (u.origin !== self.location.origin) return;
  if (e.request.method !== "GET" || path.startsWith("/admin") || path.startsWith("/memory/")) return;   // memory.js keeps those
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)).catch(() => {}); } return r; })
    .catch(async () => (await caches.match(e.request, {ignoreSearch: e.request.mode === "navigate"})) || (e.request.mode === "navigate" && await caches.match("index.html")) || Response.error()));
});
// an alert from THE MACHINE: the phone wakes, asks for the newest live call and shows it
self.addEventListener("push", e => {
  const show = (title, body, tag) => self.registration.showNotification(title, {body, tag, icon: "icons/icon-192.png", badge: "icons/icon-192.png", data: {url: "#live"}});
  e.waitUntil(fetch("api/calls", {cache: "no-store"}).then(r => r.json()).then(d => {
    const c = d.calls?.[0];
    if (!c && d.note) return self.registration.showNotification(d.note.title, {body: d.note.body, tag: "note", icon: "icons/icon-192.png", badge: "icons/icon-192.png", data: {url: "#today"}});
    if (!c) return show("Blackbox live", "THE MACHINE has a new live call.", "live");
    return show(`${c.at === "HT" ? "Half time" : c.at} · ${c.home} ${c.score} ${c.away}`, `${c.label} · ${c.odds.toFixed(2)}. Play it. ${c.read}`, `live-${c.home}-${c.at}`);
  }).catch(() => show("Blackbox live", "THE MACHINE has a new live call.", "live")));
});
// a live call's notification opens the LIVE screen
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(ws => {
    const to = e.notification.data?.url === "#today" ? "today" : "live", w = ws[0];
    if (w) { w.focus(); w.postMessage?.({show: to}); return; }
    return self.clients.openWindow("./#" + to);
  }));
});
