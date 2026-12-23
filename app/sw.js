// Network first, the phone's copy when offline. Another site's files (ESPN's crests) are left to the browser.
const C = "blackbox-v60";
const SHELL = ["./", "index.html", "style.css", "lib.js", "memory.js", "app.js", "today.js", "match.js", "matches.js", "live.js", "plan.js", "slips.js", "finch.js", "watch.js",
  "clubs.json",
  "fonts/grotesk-latin.woff2", "fonts/grotesk-latin-ext.woff2", "icon.svg", "manifest.webmanifest", "icons/icon-192.png", "icons/apple-180.png"];
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(SHELL))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C && k !== "bb-memory").map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (u.origin !== self.location.origin || e.request.method !== "GET" || u.pathname.startsWith("/admin") || u.pathname.startsWith("/memory/")) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)).catch(() => {}); } return r; })
    .catch(async () => (await caches.match(e.request, {ignoreSearch: e.request.mode === "navigate"})) || (e.request.mode === "navigate" && await caches.match("index.html")) || Response.error()));
});
// an alert: the phone wakes, asks for the newest live call (or the morning note) and shows it
self.addEventListener("push", e => {
  const show = (title, body, tag, url = "#live") => self.registration.showNotification(title, {body, tag, icon: "icons/icon-192.png", badge: "icons/icon-192.png", data: {url}});
  e.waitUntil(fetch("api/calls", {cache: "no-store"}).then(r => r.json()).then(d => {
    const c = d.calls?.[0];
    if (!c && d.note) return show(d.note.title, d.note.body, "note", "#today");
    if (!c) return show("Blackbox live", "The Machine has a new live call.", "live");
    return show(`${c.at === "HT" ? "Half time" : c.at} · ${c.home} ${c.score} ${c.away}`, `${c.label} at ${c.odds.toFixed(2)}. ${c.read}`, `live-${c.home}-${c.at}`);
  }).catch(() => show("Blackbox live", "The Machine has a new live call.", "live")));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const to = e.notification.data?.url === "#today" ? "today" : "live";
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(ws => ws[0] ? (ws[0].focus(), ws[0].postMessage?.({show: to})) : self.clients.openWindow("./#" + to)));
});
