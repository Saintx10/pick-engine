// BLACKBOX shell (Revamp 2): the frame, the data, the router, the sheet, toasts, alerts. Each screen registers
// itself in VIEWS (a place on the dock) or SHEETS (a file opened over everything); taps are `data-*` delegated.
'use strict';
const VIEWS = {}, SHEETS = {}, ACT = {};
const PLACES = [["today", "Today", '<path d="M3 7V4h3M21 7V4h-3M3 17v3h3M21 17v3h-3"/><circle cx="12" cy="12" r="3.5"/>'],
  ["matches", "Matches", '<path d="M5 4h11l3 3v13H5Z"/><path d="M9 10h6M9 14h6M9 18h3"/>'],
  ["live", "Live", '<path d="M13 2 5 14h6l-1 8 8-12h-6Z"/>'],
  ["slips", "Slips", '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2Z"/><path d="M9 8h6M9 12h6"/>'],
  ["finch", "Finch", '<path d="M4 20h16M7 16v-4M12 16V6M17 16v-7"/>']];
const MARK = `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M2 9V2h7M30 9V2h-7M2 23v7h7M30 23v7h-7" fill="none" stroke="var(--amber)" stroke-width="2.6"/>
  <circle cx="16" cy="16" r="7.5" fill="var(--seal)"/><path d="M17.6 10.5 13 17h3.2l-1 4.6 4.8-6.8h-3.3Z" fill="#fff"/></svg>`;
document.body.insertAdjacentHTML("afterbegin", `<header class="top"><button class="mark" data-go="today" aria-label="Blackbox">${MARK}BLACKBOX</button>
  <div class="r"><button class="chip" id="livechip" data-go="live"><i></i>LIVE</button><button class="chip" data-sheet="watch" aria-label="The watch: agents and settings">WATCH</button></div></header>
  <main>${PLACES.map(([k]) => `<section class="view" id="v-${k}"></section>`).join("")}</main>
  <nav class="dock" aria-label="Main">${PLACES.map(([k, t, p]) => `<button data-go="${k}"><svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>${t}${k === "live" ? '<i class="dot" id="livedot"></i>' : ""}</button>`).join("")}</nav>
  <div class="sheet" id="sheet" role="dialog" aria-modal="true"></div><div class="toast" id="toast" role="status"></div>`);

// ------------------------------------------------------------ the data: the day (api/tickets) and every match (api/fixtures)
let FX = null, fxAt = 0, DOWN = false, screen = "today";
async function load() {
  const got = await get("api/tickets");
  if (got?.board || got?.days) T = got; DOWN = !T;
  react(); keepResults(); render();
  if (T) hello();
  loadFx();
}
async function loadFx(force) {
  const live = (FX?.leagues || []).some(l => l.fixtures.some(f => f.state === "in"));
  if (!force && FX && Date.now() - fxAt < (live ? 60e3 : 300e3)) return;
  fxAt = Date.now();
  const parts = (await Promise.all([0, 1].map(i => get("api/fixtures?part=" + i)))).filter(x => x?.leagues);
  if (!parts.length) return;
  const got = parts.flatMap(x => x.leagues), have = new Set(got.map(l => l.slug));
  const kept = parts.some(x => x.partial) && FX?.date === parts[0].date ? FX.leagues.filter(l => !have.has(l.slug)) : [];
  FX = {date: parts[0].date, leagues: [...got, ...kept]};
  render();
}
const fxAll = () => (FX?.leagues || []).flatMap(l => l.fixtures.map(f => ({...f, league: l.name, slug: l.slug})));
const pickOf = id => allPicks().find(p => String(p.fixture_id) === String(id));
const playing = () => allPicks().some(p => st(p) === "in") || fxAll().some(f => f.state === "in");
setInterval(() => { if (document.visibilityState === "visible") load(); }, 30e3);
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && load());

// ------------------------------------------------------------ what just happened: goals, landed, fell (lightning on a landing)
let PREV = null;
const STRUCK = new Set();
function react() {
  const now = {};
  for (const p of allPicks()) now[p.fixture_id] = {score: scoreNow(p), how: how(p), st: st(p)};
  if (PREV) for (const p of allPicks()) {
    const a = PREV[p.fixture_id], b = now[p.fixture_id]; if (!a) continue;
    const mine = held().has(legKey(p.fixture_id, p.id));
    if (b.st === "in" && b.score && a.score !== b.score) toast(`GOAL${minute(p) ? " " + minute(p) : ""} · ${p.home} ${b.score} ${p.away}`, "", mine);
    if (["win", "lose"].includes(b.how) && a.how !== b.how && b.st !== "in") {
      toast(`${b.how === "win" ? "LANDED" : "FELL"} · ${said(p)}`, b.how, mine);
      if (b.how === "win") STRUCK.add(String(p.fixture_id));
    }
  }
  PREV = now;
}
const held = () => new Set([...slip(), ...todayLocks().flatMap(x => x.legs.map(l => l.key))]);
let toastT = 0;
function toast(text, kind = "", loud = false) {
  const el = $("#toast"); el.textContent = text; el.className = "toast on " + kind;
  if (loud) buzz([30, 40, 30]);
  clearTimeout(toastT); toastT = setTimeout(() => el.className = "toast " + kind, 3200);
}

// ------------------------------------------------------------ drawing
function render() {
  for (const [k] of PLACES) $("#v-" + k).classList.toggle("on", k === screen);
  document.querySelectorAll(".dock button").forEach(b => b.classList.toggle("on", b.dataset.go === screen));
  const live = playing(); $("#livechip").classList.toggle("on", live); $("#livedot").classList.toggle("on", live);
  const v = VIEWS[screen], el = $("#v-" + screen);
  if (v) el.innerHTML = DOWN && !T ? `<div class="empty"><b>The line is quiet.</b>Blackbox can't reach the Machine. <br><br><button class="btn" data-act="retry">Try again</button></div>` : v.render(el) || el.innerHTML;
  for (const id of STRUCK) document.querySelectorAll(`[data-m="${id}"]`).forEach(c => { c.classList.add("struck"); setTimeout(() => c.classList.remove("struck"), 1600); });
  STRUCK.clear();
  const s = $("#sheet"); if (s.classList.contains("on") && SHEETS[s.dataset.sheet]?.live) drawSheet();
}
function go(to) {
  if (!VIEWS[to]) return;
  screen = to; history.replaceState(null, "", "#" + to); render(); scrollTo({top: 0}); VIEWS[to].open?.();
}
function openSheet(name, arg = "") {
  const s = $("#sheet"); s.dataset.sheet = name; s.dataset.arg = arg; drawSheet(); s.scrollTop = 0;
  requestAnimationFrame(() => s.classList.add("on")); document.body.style.overflow = "hidden";
  history.pushState({sheet: name}, "", location.hash);
}
function closeSheet() { const s = $("#sheet"); s.classList.remove("on"); document.body.style.overflow = ""; s.dataset.sheet = ""; }
window.addEventListener("popstate", () => $("#sheet").classList.contains("on") && closeSheet());
function drawSheet() {
  const s = $("#sheet"), S = SHEETS[s.dataset.sheet]; if (!S) return;
  const y = s.scrollTop;
  s.innerHTML = `<div class="bar"><span class="lab">${esc(S.title?.(s.dataset.arg) || "")}</span><button class="x" data-act="close" aria-label="Close">×</button></div><div class="in">${S.render(s.dataset.arg)}</div>`;
  s.scrollTop = y;
}

// ------------------------------------------------------------ taps
ACT.close = () => history.back();
ACT.retry = () => load();
ACT.add = k => {                                          // a pick on or off the slip
  const s = slip(), on = s.includes(k);
  saveSlip(on ? s.filter(x => x !== k) : [...s, k]); buzz();
  toast(on ? "Off your slip" : `On your slip · ${slip().length} ${slip().length === 1 ? "pick" : "picks"}`);
  render(); if ($("#sheet").classList.contains("on")) drawSheet();
};
document.addEventListener("click", e => {
  const b = e.target.closest("[data-go],[data-act],[data-m],[data-fx],[data-sheet],[data-add]"); if (!b) return;
  if (b.dataset.go) return go(b.dataset.go);
  if (b.dataset.m) return openSheet("match", b.dataset.m);
  if (b.dataset.fx) return openSheet("match", "fx:" + b.dataset.fx);
  if (b.dataset.sheet) return openSheet(b.dataset.sheet, b.dataset.arg || "");
  if (b.dataset.add) return ACT.add(b.dataset.add);
  const [k, ...v] = b.dataset.act.split(":"); ACT[k]?.(v.join(":"), b, e);
});
const isOn = k => slip().includes(k);
const addBtn = k => `<button class="add ${isOn(k) ? "on" : ""}" data-add="${esc(k)}" aria-pressed="${isOn(k)}" aria-label="${isOn(k) ? "Take off your slip" : "Add to your slip"}">${isOn(k) ? "✓" : "+"}</button>`;

// ------------------------------------------------------------ sharing, alerts, hello
async function share(text, url) {
  try { if (navigator.share) return await navigator.share({text, url}); } catch { return; }
  try { await navigator.clipboard.writeText(url ? text + "\n" + url : text); toast("Copied"); } catch { toast("Couldn't copy on this phone"); }
}
const standalone = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
function hello() {
  if (store.get("bb-hi") === lagosDay()) return; store.set("bb-hi", lagosDay());
  const ua = navigator.userAgent, kind = NATIVE ? "app" : /android/i.test(ua) ? "android" : /iphone|ipad/i.test(ua) ? "iphone" : "computer";
  fetch("api/hello", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: String(devId()), kind, home: standalone()})}).catch(() => {});
}
const b64 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - s.length % 4) % 4)), c => c.charCodeAt(0));
async function alertsOn() {
  if (NATIVE?.alerts) { NATIVE.alerts(true); store.set("bb-alerts", "1"); return true; }
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) return false;
  if (await Notification.requestPermission() !== "granted") return false;
  const key = (await get("api/push"))?.key; if (!key) return false;
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription() || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: b64(key)});
  const r = await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId()), keys: sub.toJSON().keys})}).catch(() => null);
  if (r?.ok) store.set("bb-alerts", "1");
  return !!r?.ok;
}
async function alertsOff() {
  if (NATIVE?.alerts) NATIVE.alerts(false);
  const sub = await (await navigator.serviceWorker?.ready)?.pushManager?.getSubscription();
  if (sub) { await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId()), off: true})}).catch(() => {}); await sub.unsubscribe(); }
  store.set("bb-alerts", "");
}

// ------------------------------------------------------------ start
navigator.serviceWorker?.register("sw.js").catch(() => {});
navigator.serviceWorker?.addEventListener("message", e => e.data?.show && go(e.data.show));
addEventListener("DOMContentLoaded", () => {
  const h = location.hash.slice(1);
  if (h.startsWith("s=")) { screen = "slips"; SLIPLINK = readSlipLink(location.hash); }
  else if (VIEWS[h]) screen = h;
  history.replaceState(null, "", "#" + screen);
  render(); load();
});
let SLIPLINK = null;                                      // a slip sent with a link (slips.js shows it)
