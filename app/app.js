// Blackbox (Orbit, 22 Dec 2026): the data loop, navigation, sheets, motion and the shared parts every
// view draws with. Views register in VIEWS (today, matches, live, build, finch) and in SHEETS (match, core, ...).
'use strict';
const VIEWS = {}, SHEETS = {}, ACT = {};
const TABS = ["today", "matches", "live", "build", "finch"];
let screen = "today", FX = null, fxAt = 0, friend = null;
const NAME = () => store.get("bb-name") || "";

// ------------------------------------------------------------ usage (anonymous: this phone's random number)
const track = (ev, k = "") => {
  try {
    const body = JSON.stringify({id: String(devId()), ev, k: String(k).slice(0, 40)});
    if (!navigator.sendBeacon?.("api/e", new Blob([body], {type: "application/json"})))
      fetch("api/e", {method: "POST", headers: {"Content-Type": "application/json"}, body, keepalive: true}).catch(() => {});
  } catch {}
};
window.addEventListener("error", e => track("error", String(e.message || "").slice(0, 40)));

// ------------------------------------------------------------ shared parts
const n = (k, one, many = one + (/[a-z]/.test(one) ? "s" : "S")) => `${k} ${k === 1 ? one : many}`;
const tot = legs => legs.reduce((a, l) => a * (l.odds || 1), 1);
const nice = w => { w = String(w ?? ""); return w === w.toUpperCase() && w.length > 2 ? w[0] + w.slice(1).toLowerCase() : w; };   // "GOING WELL" as people write it
const title = w => String(w ?? "").toLowerCase().replace(/\b[a-z]/g, c => c.toUpperCase());
// the club directory (machine/clubs.py): every club's crest, colours and league, for whatever today's lists don't carry
let CLUBS = {leagues: {}, comps: {}, clubs: {}};
fetch("clubs.json").then(r => r.ok ? r.json() : null).then(d => { if (d?.clubs) { CLUBS = d; LOGOS.t = undefined; LOGOS.hue = null; render(); } }).catch(() => {});
const ESPN = "https://a.espncdn.com", picPath = id => !id ? "" : id[0] === "/" ? id : `/i/teamlogos/soccer/500/${id}.png`;
const plainName = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const LOGOS = {t: undefined, fx: null, m: new Map(), dir: null, hue: null};
function clubRow(nm) {
  if (!LOGOS.hue) {
    LOGOS.hue = new Map();
    for (const [k, v] of Object.entries(CLUBS.clubs)) for (const x of [k, v[3]]) { const p = plainName(x); if (p && (!LOGOS.hue.has(p) || (!LOGOS.hue.get(p)[0] && v[0]))) LOGOS.hue.set(p, v); }
  }
  return CLUBS.clubs[nm] || LOGOS.hue.get(plainName(nm)) || null;
}
const fromEspn = u => String(u || "").startsWith(ESPN + "/") ? u : "";    // the only picture host the page may load from
function logoOf(nm) {
  if (!nm) return "";
  if (LOGOS.t !== T || LOGOS.fx !== FX) {
    const m = new Map(), put = (k, u) => { if (k && fromEspn(u) && !m.has(k)) m.set(k, u); };
    for (const p of allPicks()) { put(p.home, p.home_logo); put(p.away, p.away_logo); }
    for (const l of FX?.leagues || []) for (const f of l.fixtures || []) { put(f.home?.name, f.home?.logo); put(f.away?.name, f.away?.logo); }
    Object.assign(LOGOS, {t: T, fx: FX, m});
  }
  const row = LOGOS.m.get(nm) ? null : clubRow(nm);
  return LOGOS.m.get(nm) || (row?.[0] ? ESPN + picPath(row[0]) : "");
}
// ------------------------------------------------------------ colours: a club's own, and an ink that reads on it
const rgb = h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
const lum = h => { const [r, g, b] = rgb(h).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const inkOn = h => 1.05 / (lum(h) + .05) >= (lum(h) + .05) / .0633 ? "#fff" : "#141a21";
const far = (a, b) => { const x = rgb(a), y = rgb(b); return Math.hypot(...x.map((v, i) => v - y[i])); };
const SPARE = ["7a2e3a", "24507a", "6b5a1e", "4a3a78", "1f6a63", "8a4a1c"];      // a club with no colour on file always gets the same one
const spare = nm => SPARE[[...String(nm || "")].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % SPARE.length];
const hasHue = h => { const x = rgb(h); return Math.max(...x) - Math.min(...x) > 40; };
function huesOf(nm) {
  const r = clubRow(nm), c = [r?.[1], r?.[2]].filter(x => /^[0-9a-f]{6}$/.test(x || ""));
  if (c.length === 2 && !hasHue(c[0]) && hasHue(c[1])) c.reverse();      // black or white first tells two clubs apart less well
  return c.length ? c : [spare(nm)];
}
// a club's colour as a thin line on this ground: moved toward the ink until it can be seen
const hex = c => c.map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
function seen(h) {
  const lit = document.documentElement.dataset.theme === "light", bg = lum(GROUND[lit ? "light" : "dark"].slice(1)), ink = lit ? [20, 26, 33] : [232, 237, 240];
  let c = rgb(h); for (let i = 0; i < 14; i++) { const l = lum(hex(c)), r = (Math.max(l, bg) + .05) / (Math.min(l, bg) + .05); if (r >= 2.4) break; c = c.map((v, j) => v + (ink[j] - v) * .12); }
  return hex(c);
}
function pairHues(h, a) {
  const H = seen(huesOf(h)[0]), all = [...huesOf(a), spare(a), "8f9ba6"].map(seen);
  return [H, all.find(c => far(c, H) > 95) || all.at(-1)];
}
function kit(h, a) {     // both clubs' colours; the away side changes shirt when they clash
  const [H, A] = pairHues(h, a); return `--h:#${H};--a:#${A}`;
}
const initial = nm => esc((String(nm || "").trim()[0] || "?").toUpperCase());
const letter = (nm, size) => { const c = huesOf(nm)[0]; return `<span class="cr ph ${size}" style="--c:#${c};--ci:${inkOn(c)}" aria-hidden="true">${initial(nm)}</span>`; };
const small = (u, px) => { const p = u.slice(ESPN.length); return p.startsWith("/i/") ? `${ESPN}/combiner/i?img=${p}&w=${px}&h=${px}` : u; };   // 8 KB, not 40
const NODARK = new Set();       // clubs with no crest drawn for a dark ground
const DEAD = new Set();         // pictures that would not load, so a redraw doesn't flicker through them again
function crestS(u, nm, size = "") {
  u = fromEspn(u) || logoOf(nm);
  if (!u || DEAD.has(u)) return letter(nm, size);
  const px = size[0] === "l" ? 168 : 72, night = document.documentElement.dataset.theme === "dark" && u.includes("/soccer/500/") && !NODARK.has(u);
  return `<img class="cr ${size}" src="${esc(small(night ? u.replace("/500/", "/500-dark/") : u, px))}" data-night="${night ? 1 : ""}" data-px="${px}" data-full="${esc(u)}" data-nm="${esc(nm)}" data-size="${size}" alt="" loading="lazy" decoding="async">`;
}
// a picture that fails: the everyday crest, the full-size one, then the club's letter on its own colour
document.addEventListener("error", e => {
  const i = e.target; if (!(i instanceof HTMLImageElement)) return;
  if (i.dataset.lg != null) return i.remove();
  if (!i.classList.contains("cr")) return;
  if (i.dataset.night) { NODARK.add(i.dataset.full); i.dataset.night = ""; i.src = small(i.dataset.full, i.dataset.px); return; }
  if (i.dataset.full && i.getAttribute("src") !== i.dataset.full) { i.src = i.dataset.full; return; }
  if (navigator.onLine) DEAD.add(i.dataset.full);
  i.outerHTML = letter(i.dataset.nm, i.dataset.size);
}, true);
const league = (name, slug) => { const id = CLUBS.leagues[slug || CLUBS.comps[name]]?.[1];
  return `<span class="lg">${id ? `<img data-lg src="${ESPN}/combiner/i?img=/i/leaguelogos/soccer/500/${esc(id)}.png&w=52&h=52" alt="" loading="lazy">` : ""}<span>${esc(name || "")}</span></span>`; };
const pair = (h, a, hl, al) => `<span class="pair">${crestS(hl, h)}${crestS(al, a)}</span>`;
const stTag = l => { const s = st(l), h = how(l);
  return s === "in" ? `<span class="st live">${esc(minute(l) || nice(word(l)))}</span>` : s ? `<span class="st ${h}">${nice(word(l))}</span>` : ""; };
// how the pick itself is going (the clock sits with the teams)
const goingTag = l => { const s = st(l); return s ? `<span class="st ${how(l) || (s === "in" ? "live" : "")}">${nice(word(l))}</span>` : ""; };
const pillG = g => `<span class="st ${g.cls === "in" ? "live" : g.cls}">${nice(g.word)}</span>`;
const addBtn = (fid, id) => { const k = legKey(fid, id), on = slip().includes(k);
  return `<button class="add ${on ? "in" : ""}" data-add="${esc(k)}" aria-pressed="${on}" aria-label="${on ? "Remove from" : "Add to"} my slip"><span>+</span></button>`; };
// arcs [[share 0..1, class]] around a centre
function ring(arcs, inner, size = 220) {
  const r = size / 2 - 8, c = 2 * Math.PI * r; let at = 0;
  const seg = arcs.filter(([v]) => v > 0).map(([v, cls]) => { const len = Math.max(0, v * c - 4), s = `<circle class="${cls}" cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-dasharray="${len} ${c}" stroke-dashoffset="${-at}"/>`; at += v * c; return s; }).join("");
  return `<div class="ring" style="width:${size}px;height:${size}px"><svg viewBox="0 0 ${size} ${size}"><circle class="bg" cx="${size / 2}" cy="${size / 2}" r="${r}"/>${seg}</svg><div class="in">${inner}</div></div>`;
}
// a match, face to face: a crest on each side of a ring drawn in both clubs' colours, the clock or the score inside
const arc = (a, b, c) => { const p = t => `${125 + 122 * Math.sin(t * Math.PI / 180)} ${125 - 122 * Math.cos(t * Math.PI / 180)}`; return `<path d="M${p(a)}A122 122 0 0 1 ${p(b)}" style="stroke:var(--${c})"/>`; };
function banner(h, a, hl, al, mid, sub) {
  return `<div class="face" style="${kit(h, a)}"><svg viewBox="0 0 250 250" aria-hidden="true">${arc(4, 66, "a")}${arc(114, 176, "a")}${arc(184, 246, "h")}${arc(294, 356, "h")}</svg>
    ${crestS(hl, h, "l")}${crestS(al, a, "l r")}<div class="mid">${mid}${sub}</div></div><p class="names"><span>${esc(h)}</span><span>${esc(a)}</span></p>`;
}
// a match in a list: m = {home, away, hl, al, score, at, live, over}, then whatever sits under it
function matchCard(m, attr, cls = "", under = "") {
  const [x, y] = /^\s*\d+\s*-\s*\d+/.test(m.score || "") ? m.score.split("-").map(v => parseInt(v)) : [null, null];
  const side = (nm, l, g, o) => `<span class="tm ${m.over && g < o ? "lost" : ""}">${crestS(l, nm)}<span>${esc(nm)}</span>${g != null ? `<b>${g}</b>` : ""}</span>`;
  return `<article class="mc ${cls}" ${attr} style="${kit(m.home, m.away)}"><button class="top1"><span class="teams">${side(m.home, m.hl, x, y)}${side(m.away, m.al, y, x)}</span>
    <span class="at ${m.live ? "sig" : ""}">${esc(m.at || "")}</span></button>${under}</article>`;
}
const pickStrip = (p, add = true) => `<div class="pk"><span class="what">${esc(said(p))}${p.book ? `<small>${esc(p.book)}</small>` : p.odds ? `<small class="own">The Machine's own price</small>` : ""}</span>${goingTag(p)}<span class="odds">${odd(p.odds)}</span>${add && st(p) === "" && p.id ? addBtn(p.fixture_id, p.id) : ""}</div>`;
// a pick: the match, then what to play and its price. Tap opens it; + or a swipe right adds it.
function pickCap(p) {
  const s = st(p), playing = s === "in" || p.state === "in", k = legKey(p.fixture_id, p.id), sc = s !== "" ? p.score || p.final_score : "";
  const cls = [playing ? "live" : "", CHANGED.has(String(p.fixture_id)) ? "flash" : "", slip().includes(k) ? "held" : ""].join(" ");
  return matchCard({home: p.home, away: p.away, hl: p.home_logo, al: p.away_logo, score: sc, live: playing, over: !playing && sc, at: playing ? minute(p) || "Live" : s !== "" ? "FT" : hhmm(p.kickoff)},
    `data-match="${esc(p.fixture_id)}" ${s === "" && p.id ? `data-swipe="${esc(k)}"` : ""}`, cls, pickStrip(p));
}
const picksList = ps => `<div class="list">${ps.map(pickCap).join("")}</div>`;
const scan = (k = 3) => `<div class="scan"></div>`.repeat(k);
const sec = (a, b = "") => `<div class="sec"><h2>${a}</h2><span class="t">${b}</span></div>`;
// the first load failed: say so, with a way on
let DOWN = false;
const waiting = k => DOWN ? `<div class="empty"><p>Today's matches didn't load. Check your connection, then try again.</p><button class="btn go wide" data-act="retry" style="margin-top:14px">Try again</button></div>` : scan(k);
ACT.retry = () => { DOWN = false; render(); load(); };
// numbers that move: a changed figure counts to its new value
function countUp(root = document) {
  for (const el of root.querySelectorAll("[data-count]")) {
    const to = parseFloat(el.dataset.count), from = parseFloat(el.dataset.was ?? to), d = el.dataset.dec | 0;
    if (from === to || matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = to.toFixed(d); continue; }
    const t0 = performance.now(), step = t => { const k = Math.min(1, (t - t0) / 600), e = 1 - (1 - k) ** 3; el.textContent = (from + (to - from) * e).toFixed(d); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
}
const COUNTS = {};
const counter = (key, v, dec = 0) => { const was = COUNTS[key]; COUNTS[key] = v; return `<span class="num" data-count="${v}" data-dec="${dec}" ${was != null ? `data-was="${was}"` : ""}>${Number(v).toFixed(dec)}</span>`; };

// ------------------------------------------------------------ the data
async function load() {
  const got = await get("api/tickets"); T = got?.board || got?.days ? got : T; DOWN = !T;
  react(); render();
  if (T) { alertNew(); sayHello(); if (friend && !friend.shown) { friend.shown = true; openSheet("friend"); } }
  loadFx();
}
async function loadFx() {
  const live = (FX?.leagues || []).some(l => l.fixtures.some(f => f.state === "in"));
  if (FX && Date.now() - fxAt < (live || FX.down ? 60e3 : 300e3)) return;
  fxAt = Date.now();
  const parts = (await Promise.all([0, 1].map(i => get("api/fixtures?part=" + i)))).filter(x => x?.leagues);
  if (!parts.length) return;
  // a league that could not be read this time keeps the games it showed before
  const got = parts.flatMap(x => x.leagues), have = new Set(got.map(l => l.slug));
  const kept = parts.some(x => x.partial) && FX?.date === parts[0].date ? FX.leagues.filter(l => !have.has(l.slug)) : [];
  if (parts.some(x => x.partial)) fxAt = Date.now() - 250e3;
  FX = {date: parts[0].date, leagues: [...got, ...kept], down: parts.every(x => x.error)};
  render();
}
const fxAll = () => (FX?.leagues || []).flatMap(l => l.fixtures.map(f => ({...f, league: l.name, slug: l.slug})));
const fxScore = f => f.state !== "pre" && f.home.score != null && f.away.score != null ? `${f.home.score}-${f.away.score}` : "";
const fxBoard = f => allPicks().find(p => String(p.fixture_id) === f.id);
function sayHello() {
  const day = new Date(Date.now() + 3600e3).toISOString().slice(0, 10);
  if (store.get("bb-hi") === day) return; store.set("bb-hi", day);
  const ua = navigator.userAgent, kind = NATIVE ? "app" : /android/i.test(ua) ? "android" : /iphone|ipad/i.test(ua) ? "iphone" : "computer";
  fetch("api/hello", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: String(devId()), kind, home: standalone()})}).catch(() => {});
}
// what just happened (this phone, this session): goals, landed, fell, turning; loud when it is on your slip
const FEED = [];
const held = () => new Set([...slip(), ...todayLocks().flatMap(x => x.legs.map(l => l.key))]);
const holds = p => { const h = held(); return h.has(legKey(p.fixture_id, p.id)) || (p.more || []).some(m => h.has(legKey(p.fixture_id, m.id))); };
let PREV = null;
const CHANGED = new Set();
function react() {
  const now = {}; CHANGED.clear();
  for (const p of allPicks()) now[p.fixture_id] = {score: p.score || p.final_score || "", st: st(p), how: how(p)};
  if (PREV) for (const p of allPicks()) {
    const a = PREV[p.fixture_id], b = now[p.fixture_id]; if (!a) continue;
    if (a.score !== b.score || a.how !== b.how) CHANGED.add(String(p.fixture_id));
    const mine = holds(p), at = minute(p) ? " · " + minute(p) : "";
    if (b.score && a.score !== b.score && b.st === "in") event(`GOAL${at}`, `${p.home} ${b.score} ${p.away}`, "live", mine);
    if (["win", "lose", "void"].includes(b.how) && a.how !== b.how && (b.st !== "in" || p.result))
      event(b.how === "win" ? "LANDED" : b.how === "lose" ? "FELL" : "VOID", `${said(p)} · ${p.home} v ${p.away}`, b.how, mine);
    else if (b.st === "in" && a.st === "in" && a.how !== b.how && b.how) event(b.how === "win" ? "GOING WELL" : "GOING BADLY", `${said(p)} · ${p.home} ${b.score} ${p.away}`, b.how, mine);
  }
  PREV = now;
}
function event(head, line, cls, loud) {
  FEED.unshift({head, line, cls, at: Date.now()}); FEED.length = Math.min(FEED.length, 20);
  if (loud) { toast(`${nice(head)}: ${line}`); try { navigator.vibrate?.(cls === "lose" ? [60] : [20, 40, 20]); } catch {} }
}
// ------------------------------------------------------------ alerts
const pushReady = () => "Notification" in window && "serviceWorker" in navigator && "PushManager" in window;
const pushIsOn = () => pushReady() && Notification.permission === "granted" && store.get("bb-push") === "1";
async function pushOn() {
  try {
    if (await Notification.requestPermission() !== "granted") return render();
    const reg = await navigator.serviceWorker.ready, {key} = await (await fetch("api/push")).json();
    const raw = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
    const sub = (await reg.pushManager.getSubscription()) || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: raw});
    const r = await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId())})});
    if ((await r.json()).ok) { store.set("bb-push", "1"); track("push_on"); toast("Alerts are on"); }
  } catch {}
  render();
}
// once a day the phone tells the server its address again, so a sealed address can heal
async function repush() {
  try {
    const day = new Date().toISOString().slice(0, 10);
    if (store.get("bb-push") !== "1" || store.get("bb-repush") === day || Notification.permission !== "granted") return;
    const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription(); if (!sub) return store.set("bb-push", "0");
    const r = await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId())})});
    if ((await r.json()).ok) store.set("bb-repush", day);
  } catch {}
}
// a new live call while the app is open: a buzz, and a notification where push isn't on
function alertNew() {
  const key = "bb-ht-" + boardDate(), had = new Set(JSON.parse(store.get(key) || "null") || []), first = store.get(key) === null;
  const id = c => c.fixture_id + "@" + c.at, fresh = htOpen().filter(c => !had.has(id(c)));
  if (!fresh.length) return;
  fresh.forEach(c => had.add(id(c))); store.set(key, JSON.stringify([...had]));
  if (first && !alertNew.seen) { alertNew.seen = true; return; }
  try { navigator.vibrate?.([30, 60, 30]); } catch {}
  if (!("Notification" in window) || Notification.permission !== "granted" || store.get("bb-push") === "1") return;
  for (const c of fresh.slice(0, 3))
    navigator.serviceWorker?.ready.then(r => r.showNotification(`${c.at === "HT" ? "Half time" : c.at}: ${c.home} ${c.ht} ${c.away}`,
      {body: `${c.options[0].label} · ${odd(c.options[0].odds)}. ${c.read}`, tag: "ht-" + c.fixture_id + "-" + c.at, icon: "icons/icon-192.png", data: {url: "#live"}})).catch(() => {});
}
// ------------------------------------------------------------ slips: lock, remember, share
async function remember(keys, locked) {
  try {
    const legs = keys.map(findLeg).filter(Boolean);
    const r = await fetch("api/slip", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id: String(devId()), day: boardDate(), keys, locked, total: tot(legs)})}).then(x => x.json());
    return r?.code || null;
  } catch { return null; }
}
function lockNow(entries, how_) {
  lockSlip(entries); track("slip_lock", how_);
  const x = locks().at(-1); toast("Locked. Followed live from now.");
  remember(x.legs.map(l => l.key), true).then(code => { if (!code) return; const a = locks(), y = a.find(z => z.id === x.id); if (y) { y.code = code; saveLocks(a); } });
}
async function shareKeys(text, keys, date, code) {
  code = code || (date === boardDate() ? await remember(keys, false) : null);
  share(text, code ? SITE() + "#c=" + code : slipLink(keys, date));
}
function toggleLeg(k) {
  const s = slip(), i = s.indexOf(k);
  i >= 0 ? s.splice(i, 1) : (s.push(k), track("slip_add"));
  saveSlip(s); buzz(); toast(i >= 0 ? "Taken off your slip" : "On your slip"); render();
}
// a destructive or final tap asks twice
function armed(btn) {
  if (btn.dataset.arm === "1") return true;
  btn.dataset.arm = "1"; const was = btn.textContent; btn.textContent = "Tap again";
  setTimeout(() => { if (btn.isConnected) { btn.dataset.arm = ""; btn.textContent = was; } }, 3000);
  return false;
}
// ------------------------------------------------------------ copy, share, toast
function clip(text) {
  const old = () => { try { const a = document.createElement("textarea"); a.value = text; a.setAttribute("readonly", ""); a.style.cssText = "position:fixed;opacity:0";
    document.body.appendChild(a); a.select(); const ok = document.execCommand("copy"); a.remove(); return ok; } catch { return false; } };
  try {
    if (NATIVE?.copy) { NATIVE.copy(text); return Promise.resolve(true); }
    if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text).then(() => true, () => old());
  } catch {}
  return Promise.resolve(old());
}
const copy = text => clip(text).then(ok => toast(ok ? "Copied" : "Couldn't copy. Try again."));
function toast(msg) {
  let el = $("#toast"); if (!el) { el = document.createElement("div"); el.id = "toast"; el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
  el.textContent = msg; el.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("on"), 1900);
}
function share(text, url = SITE()) {
  track("share");
  if (navigator.share) { navigator.share({title: "Blackbox", text, url}).catch(() => {}); return; }
  copy(text + "\n" + url);
}
// ------------------------------------------------------------ the person
const isIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const isAndroid = () => /android/i.test(navigator.userAgent);
const standalone = () => !!(navigator.standalone || window.matchMedia?.("(display-mode: standalone)").matches);
function askName() {
  const el = document.createElement("div"); el.className = "hello"; el.id = "hello";
  el.innerHTML = `<span class="word"><i></i>Blackbox</span><h2>${NAME() ? "What should we call you now?" : "What should we call you?"}</h2>
    <input class="field" id="nm" maxlength="24" autocomplete="given-name" placeholder="Your name" value="${esc(NAME())}">
    <p class="dim" style="font-size:14px">It stays on this phone.</p><button class="btn go wide" id="nmok" ${NAME() ? "" : "disabled"}>Continue</button>${NAME() ? "" : `<button class="btn wide" id="nmno">Skip</button>`}`;
  document.body.appendChild(el);
  const i = $("#nm"), ok = $("#nmok");
  i.addEventListener("input", () => ok.disabled = !i.value.trim());
  const save = () => { const v = i.value.trim().replace(/\s+/g, " "); if (!v) return; store.set("bb-name", v); el.remove(); render(); };
  $("#nmno")?.addEventListener("click", () => { store.set("bb-noname", "1"); el.remove(); });
  ok.addEventListener("click", save); i.addEventListener("keydown", e => e.key === "Enter" && save());
  setTimeout(() => i.focus(), 250);
}
// light or dark (system by default), and this phone's signal colour
const theme = () => ["light", "dark"].includes(store.get("bb-theme")) ? store.get("bb-theme") : "system";
const sysLight = window.matchMedia ? matchMedia("(prefers-color-scheme: light)") : null;
function applyTheme() {
  const t = theme(), light = t === "light" || (t === "system" && !!sysLight?.matches);
  document.documentElement.dataset.theme = light ? "light" : "dark";
  $('meta[name="theme-color"]').content = GROUND[light ? "light" : "dark"];
}
function setTheme(t) { store.set("bb-theme", t); applyTheme(); track("theme", t); render(); }
sysLight?.addEventListener?.("change", () => { if (theme() === "system") { applyTheme(); render(); } });
const SIGNALS = {ember: "#ffb45e", ion: "#7fd0ff", aurora: "#b9e86a", nova: "#d3b8ff"};
const signal = () => document.documentElement.dataset.signal in SIGNALS ? document.documentElement.dataset.signal : "ember";
function setSignal(k) { if (!(k in SIGNALS)) return; store.set("bb-signal", k); document.documentElement.dataset.signal = k; track("signal", k); render(); }

// ------------------------------------------------------------ drawing and moving
function render() {
  const open = htOpen().length, live = allPicks().some(p => st(p) === "in");
  const lp = $("#livepill"); lp.classList.toggle("on", live || open > 0); lp.querySelector("span").textContent = open ? n(open, "call") : "Live";
  $("#livedot").classList.toggle("on", open > 0);
  keepResults(); planTick(); planBuild();
  const el = $("#v-" + screen), typing = screen === "today" && Orbit.held() || el.contains(document.activeElement) && document.activeElement.tagName === "INPUT";
  if (!typing) { keepFolds(el, () => (VIEWS[screen] || {render: e => e.innerHTML = scan(4)}).render(el)); countUp(el); }
  const sh = $("#sheet"); if (sh?.dataset.sheet && SHEETS[sh.dataset.sheet]?.live && !(sh.contains(document.activeElement) && document.activeElement.matches("input,textarea"))) drawSheet(sh);
  const legs = slip().map(findLeg).filter(Boolean), L = todayLocks().length;
  $("#slipcap").classList.toggle("on", (legs.length > 0 || L > 0) && screen !== "build");
  $("#slipw").textContent = legs.length ? `My slip, ${n(legs.length, "pick")}` : "My slips";
  $("#slipn").textContent = legs.length ? odd(tot(legs)) : L ? n(L, "locked", "locked") : "";
  $("#offline").classList.toggle("on", !navigator.onLine);
}
function go(t, back) {
  if (!TABS.includes(t)) return;
  if (t === screen) { if (back) return; window.scrollTo({top: 0, behavior: "smooth"}); return; }
  if (!back) history.pushState({screen: t}, "");
  const swap = () => {
    screen = t; track("tab", t);
    $$(".view").forEach(x => x.classList.toggle("on", x.id === "v-" + t));
    $("#dock").style.setProperty("--i", TABS.indexOf(t)); $$("#dock [data-go]").forEach(x => x.classList.toggle("on", x.dataset.go === t));
    render(); window.scrollTo(0, 0);
  };
  if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches && !document.hidden) document.startViewTransition(swap);
  else swap();
}
// sheets: one at a time, opening like an iris from the last tap; arg is what it shows (a match id, ...)
const TAP = {x: innerWidth / 2, y: innerHeight / 2};
document.addEventListener("pointerdown", e => { TAP.x = e.clientX; TAP.y = e.clientY; }, {capture: true, passive: true});
function openSheet(name, arg) {
  const had = !!$("#sheet"), from = document.activeElement; closeSheet(true);
  const el = document.createElement("div"); el.className = "sheet"; el.id = "sheet"; el.dataset.sheet = name; el.dataset.arg = arg ?? "";
  el.innerHTML = `<div class="body" role="dialog" aria-modal="true" aria-label="${{match: "Match", core: "Settings and about", ticket: "Ticket", friend: "A slip for you", ios: "Install"}[name] || ""}"><div class="bar"><button class="x" data-close aria-label="Close">×</button></div><div class="in"></div></div>`;
  el.style.setProperty("--x", TAP.x + "px"); el.style.setProperty("--y", TAP.y + "px");
  document.body.appendChild(el); document.body.style.overflow = "hidden"; el.from = from; el.querySelector(".x").focus({preventScroll: true});
  drawSheet(el); track("sheet", name);
  requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("on")));
  history[had && history.state?.sheet ? "replaceState" : "pushState"]({screen, sheet: 1}, "");
}
// a redraw keeps every fold the way the person left it (same folds in the same places)
function keepFolds(el, draw) {
  const was = $$("details", el).map(d => d.open); draw(); const now = $$("details", el);
  if (was.length && now.length === was.length) now.forEach((d, i) => d.open = was[i]);
}
function drawSheet(el) { const S = SHEETS[el.dataset.sheet], body = el.querySelector(".in"); if (!S) return; const y = el.firstChild.scrollTop, bars = $$(".chips", body).map(c => c.scrollLeft); keepFolds(body, () => S.render(body, el.dataset.arg)); countUp(body); el.firstChild.scrollTop = y; $$(".chips", body).forEach((c, i) => c.scrollLeft = bars[i] || 0); }
function closeSheet(quick) {
  const el = $("#sheet"); if (!el) return;
  document.body.style.overflow = ""; if (el.from?.isConnected) el.from.focus({preventScroll: true});
  if (quick) return el.remove();
  el.id = ""; el.classList.remove("on"); el.querySelector(".body").style.transform = ""; setTimeout(() => el.remove(), 500);
}
const closeOrBack = () => history.state?.sheet ? history.back() : closeSheet();
window.addEventListener("popstate", e => {
  if ($("#sheet")) { closeSheet(); if (e.state?.sheet) return; }
  go(e.state?.screen || "today", true);
});

// ------------------------------------------------------------ taps: one listener; views add their own actions to ACT
document.addEventListener("click", e => {
  const on = s => e.target.closest(s); let el;
  if ((el = on("[data-add]"))) return toggleLeg(el.dataset.add);
  if (e.target.id === "sheet" || on("[data-close]")) return closeOrBack();
  if ((el = on("[data-go]"))) { buzz(); closeSheet(true); return go(el.dataset.go); }
  if ((el = on("[data-match]"))) { buzz(); return openSheet("match", el.dataset.match); }
  if ((el = on("[data-fx]"))) { buzz(); const f = fxAll().find(x => x.id === el.dataset.fx); return openSheet("match", f && fxBoard(f) ? fxBoard(f).fixture_id : "fx:" + el.dataset.fx); }
  if (on("[data-core]")) { buzz(); return openSheet("core"); }
  if (on("[data-notify]")) { buzz(); return pushOn(); }
  if (on("[data-name]")) return askName();
  if ((el = on("[data-theme-set]"))) { buzz(); return setTheme(el.dataset.themeSet); }
  if ((el = on("[data-signal-set]"))) { buzz(); return setSignal(el.dataset.signalSet); }
  if ((el = on("[data-act]"))) { buzz(); const [a, ...r] = el.dataset.act.split(":"), v = r.join(":"); return ACT[a]?.(v, el, e); }
});
document.addEventListener("input", e => { ACT.input?.(e.target); planType(e.target); });
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#sheet")) return closeOrBack(); if (e.key === "Enter" && e.target.dataset.enter) ACT[e.target.dataset.enter]?.(e.target.value, e.target); });
document.addEventListener("change", e => { if (e.target.dataset.change) ACT[e.target.dataset.change]?.(e.target.value, e.target); });

// touch: pull to refresh; swipe between places; swipe a pick right to add it
let tx = null;
document.addEventListener("touchstart", e => { const p = e.touches[0], cap = e.target.closest("[data-swipe]");
  tx = {x: p.clientX, y: p.clientY, top: window.scrollY <= 0 && !$("#sheet"), cap, free: !$("#sheet") && !e.target.closest(".chips,.seg,input,.dock,.hello,.orbit"),
    sheet: e.target.closest(".sheet .bar") && $("#sheet .body")}; }, {passive: true});
document.addEventListener("touchmove", e => {
  if (!tx) return;
  const p = e.touches[0], dx = p.clientX - tx.x, dy = p.clientY - tx.y;
  if (tx.sheet) { tx.sheet.style.transition = "none"; tx.sheet.style.transform = `translateY(${Math.max(0, dy)}px)`; return; }
  if (tx.cap && Math.abs(dx) > Math.abs(dy) && dx > 0) { tx.swiping = true; tx.cap.classList.add("swipe"); tx.cap.style.transform = `translateX(${Math.min(dx, 110) * .7}px)`; return; }
  if (!NATIVE && tx.top && tx.free && dy > 0 && Math.abs(dx) < 40) {
    let r = $("#pull"); if (!r) { r = document.createElement("div"); r.id = "pull"; r.className = "pull"; document.body.appendChild(r); }
    const k = Math.min(dy, 120); r.style.opacity = Math.min(1, k / 90); r.style.transform = `translateY(${k * .5}px) rotate(${k * 3}deg)`; tx.pull = dy;
  }
}, {passive: true});
document.addEventListener("touchend", e => {
  if (!tx) return;
  const p = e.changedTouches[0], dx = p.clientX - tx.x, dy = p.clientY - tx.y, was = tx; tx = null;
  if (was.sheet) { was.sheet.style.transition = ""; was.sheet.style.transform = ""; if (dy > 90) closeOrBack(); return; }
  if (was.swiping) { const c = was.cap; c.classList.remove("swipe"); c.style.transform = ""; if (dx > 90) { store.set("bb-swiped", "1"); toggleLeg(c.dataset.swipe); } return; }
  const r = $("#pull");
  if (r) { if (was.pull > 90) { r.classList.add("go"); buzz(); fxAt = 0; Promise.all([load(), loadFx()]).finally(() => { r.remove(); toast("Up to date"); }); } else r.remove(); return; }
  if (was.free && Math.abs(dx) > 80 && Math.abs(dy) < 50 && !was.cap) { const i = TABS.indexOf(screen) + (dx < 0 ? 1 : -1); if (i >= 0 && i < TABS.length) { buzz(); go(TABS[i]); } }
}, {passive: true});

// ------------------------------------------------------------ start (after every view file has registered)
window.show = t => { const to = {picks: "matches", tickets: "today", plan: "build", slip: "build", history: "build", about: "core", me: "core", core: "core"}[t] || t;
  to === "core" ? openSheet("core") : go(TABS.includes(to) ? to : "today"); };
document.addEventListener("DOMContentLoaded", () => {
  history.replaceState({screen: "today"}, "");
  if (location.hash.startsWith("#s=")) { friend = readSlipLink(location.hash); history.replaceState({screen: "today"}, "", SITE()); }
  else if (/^#c=[A-Za-z0-9]{4,12}$/.test(location.hash)) {
    const c = location.hash.slice(3); history.replaceState({screen: "today"}, "", SITE());
    get("api/slip?c=" + c).then(r => { if (!r?.keys?.length) return toast("That slip link has expired."); friend = {keys: r.keys, date: r.day}; if (T) { friend.shown = true; openSheet("friend"); } });
  }
  else if (location.hash.length > 1) show(location.hash.slice(1));
  render(); if (!NAME() && !store.get("bb-noname")) askName();
  track("open", NATIVE ? "app" : standalone() ? "home" : "web");
  load(); repush();
  setTimeout(() => Mem.ready(), 4000);       // THE MEMORY: downloaded once to this phone, then only what changed
  let last = Date.now();
  setInterval(() => { const live = allPicks().some(p => st(p) === "in");
    if (!document.hidden && Date.now() - last >= (live ? 20e3 : 60e3)) { last = Date.now(); load(); } }, 5e3);
  for (const ev of ["online", "offline"]) window.addEventListener(ev, () => { render(); if (navigator.onLine) load(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { last = Date.now(); load(); } });
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
  navigator.serviceWorker?.addEventListener?.("message", e => { if (e.data?.show) show(e.data.show); });
});
