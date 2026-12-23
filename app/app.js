// BLACKBOX shell (Revamp 2): the frame, the data, the router, the sheet, toasts, alerts. Each screen registers
// itself in VIEWS (a place on the dock) or SHEETS (a file opened over everything); taps, typing and sending are `data-*` delegated.
'use strict';
const VIEWS = {}, SHEETS = {}, ACT = {}, TYPE = {};
const PLACES = [["today", "Today", '<path d="M3 7V4h3M21 7V4h-3M3 17v3h3M21 17v3h-3"/><circle cx="12" cy="12" r="3.5"/>'],
  ["matches", "Matches", '<path d="M5 4h11l3 3v13H5Z"/><path d="M9 10h6M9 14h6M9 18h3"/>'],
  ["live", "Live", '<path d="M13 2 5 14h6l-1 8 8-12h-6Z"/>'],
  ["slips", "Slips", '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2Z"/><path d="M9 8h6M9 12h6"/>'],
  ["finch", "Finch", '<path d="M4 20h16M7 16v-4M12 16V6M17 16v-7"/>']];
const MARK = `<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="#c8102e" d="M0 0h32v32H0z"/><path fill="#f2eee5" d="M0 0h20l-6 14h5L10 32H0z"/><path fill="#0c0d10" d="M19 0h5l-7 13h6L10 32H7l7-15H9z"/></svg>`;
document.body.insertAdjacentHTML("afterbegin", `<header class="top"><button class="mark" data-go="today" aria-label="Blackbox, today">${MARK}Blackbox</button>
  <button class="watch" data-sheet="watch" aria-label="The five agents and settings"><i class="pulse" id="onduty"></i><span id="dutytext">The watch</span></button></header>
  <main>${PLACES.map(([k]) => `<section class="view" id="v-${k}"></section>`).join("")}</main>
  <nav class="dock" aria-label="Main">${PLACES.map(([k, t, p]) => `<button data-go="${k}"><svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>${t}${k === "live" ? '<i id="livedot"></i>' : k === "slips" ? '<em id="slipn" hidden></em>' : ""}</button>`).join("")}</nav>
  <div class="sheet" id="sheet" role="dialog" aria-modal="true"></div><div class="toast" id="toast" role="status"></div>`);

// ------------------------------------------------------------ the data: the day (api/tickets) and the agents (api/mind)
let DOWN = false, screen = "today", MIND = null;
async function load() {
  const got = await get("api/tickets");
  if (got?.board || got?.days) T = got; DOWN = !T;
  react(); keepResults(); planTick(); render(true);
  if (T) { hello(); settlePast().then(c => c && render(true)); }
}
async function loadMind() {
  const got = await get("api/mind"); if (got?.crew) MIND = got;
  const on = Object.values(MIND?.crew || {}).filter(a => a.on).length;
  $("#onduty").className = "pulse" + (on ? "" : " off"); $("#dutytext").textContent = MIND ? `${on} on duty` : "The watch";
  if ($("#sheet").dataset.sheet === "watch" && !typing()) drawSheet();
}
const pickOf = id => allMatches().find(p => String(p.fixture_id) === String(id));
const playing = () => allPicks().filter(p => st(p) === "in" || p.state === "in");
const seen = () => document.visibilityState === "visible";
setInterval(() => seen() && load(), 30e3);
setInterval(() => seen() && loadMind(), 60e3);
document.addEventListener("visibilitychange", () => { if (seen()) { load(); loadMind(); } });

// ------------------------------------------------------------ what just happened: goals, landed, fell (lightning on a landing)
let PREV = null;
const FEED = [];
const STRUCK = new Set();
function react() {
  const now = {};
  for (const p of allPicks()) now[p.fixture_id] = {score: scoreNow(p), how: how(p), st: st(p)};
  if (PREV) for (const p of allPicks()) {
    const a = PREV[p.fixture_id], b = now[p.fixture_id]; if (!a) continue;
    const mine = held().has(legKey(p.fixture_id, p.id));
    if (b.st === "in" && b.score && a.score !== b.score) { const line = `${p.home} ${b.score} ${p.away}`; FEED.unshift({at: Date.now(), kind: "", text: `Goal${minute(p) ? ", " + minute(p) : ""}: ${line}`}); toast(FEED[0].text, "", mine); }
    if (["win", "lose"].includes(b.how) && a.how !== b.how && b.st !== "in") {
      FEED.unshift({at: Date.now(), kind: b.how, text: `${WORD[b.how]}: ${said(p)}`}); toast(FEED[0].text, b.how, mine);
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
const typing = () => document.activeElement?.tagName === "INPUT";
function render(quiet) {                                  // quiet: the data moved on by itself, so never while someone types
  if (quiet && typing()) return;
  for (const [k] of PLACES) $("#v-" + k).classList.toggle("on", k === screen);
  document.querySelectorAll(".dock button").forEach(b => { const on = b.dataset.go === screen; b.classList.toggle("on", on); b.setAttribute("aria-current", on ? "page" : "false"); });
  $("#livedot").classList.toggle("on", playing().length > 0);
  const n = slip().length; $("#slipn").textContent = n; $("#slipn").hidden = !n;
  const v = VIEWS[screen], el = $("#v-" + screen);
  if (v) { const keep = el.querySelector(".pills")?.scrollLeft;
    el.innerHTML = !T ? DOWN ? `<div class="empty"><b>No connection</b>Blackbox can't reach the Machine.<button class="btn go gap" data-act="retry">Try again</button></div>` : `<h1>&nbsp;</h1><div class="scan"></div><div class="scan"></div>` : v.render();
    if (keep) el.querySelector(".pills").scrollLeft = keep; }
  for (const id of STRUCK) document.querySelectorAll(`[data-m="${id}"]`).forEach(c => { c.classList.add("struck"); setTimeout(() => c.classList.remove("struck"), 1600); });
  STRUCK.clear();
  if (SHEETS[$("#sheet").dataset.sheet]?.live) drawSheet();
}
function go(to) {
  if (!VIEWS[to]) return;
  screen = to; history.replaceState(null, "", "#" + to); render(); scrollTo({top: 0}); VIEWS[to].open?.(); track("tab", to);
}
const OPEN = [];                                          // files opened one over another: back closes only the top one
function openSheet(name, arg = "") {
  OPEN.push([name, arg]); showSheet(); $("#sheet").scrollTop = 0;
  history.pushState(null, "", location.hash); SHEETS[name].open?.(arg); track(name === "match" ? "match" : "tab", name);
}
function showSheet() {
  const s = $("#sheet"), [name, arg] = OPEN.at(-1) || ["", ""];
  s.dataset.sheet = name; s.dataset.arg = arg; document.body.style.overflow = name ? "hidden" : "";
  if (name) { drawSheet(); requestAnimationFrame(() => s.classList.add("on")); } else { s.classList.remove("on"); render(); }
}
const closeAll = () => { if (OPEN.length) { const n = OPEN.length; OPEN.length = 0; showSheet(); history.go(-n); } };
window.addEventListener("popstate", () => { if (OPEN.length) { OPEN.pop(); showSheet(); } });
function drawSheet() {
  const s = $("#sheet"), S = SHEETS[s.dataset.sheet]; if (!S) return;
  const y = s.scrollTop;
  s.innerHTML = `<div class="bar0"><span>${esc(S.title?.(s.dataset.arg) || "")}</span><button class="x0" data-act="close" aria-label="Close">×</button></div><div class="in">${S.render(s.dataset.arg)}</div>`;
  s.scrollTop = y;
}

// ------------------------------------------------------------ taps
ACT.close = () => history.back();
ACT.retry = () => load();
ACT.add = k => {                                          // a pick on or off the slip
  const s = slip(), on = s.includes(k);
  const [fid] = k.split("|"), rest = s.filter(x => x !== k && (on || !x.startsWith(fid + "|")));      // one pick a match
  saveSlip(on ? rest : [...rest, k]); buzz(); if (!on) track("slip_add", k);
  toast(on ? "Taken off your slip" : rest.length < s.length ? "Swapped on your slip" : "On your slip");
  render(); if ($("#sheet").classList.contains("on")) drawSheet();
};
const armed = {};                                          // a button that ends something asks once more
const sure = (k, b) => { if (armed[k] > Date.now()) { armed[k] = 0; return true; } armed[k] = Date.now() + 4000; b.textContent = "Tap again to confirm"; return false; };
document.addEventListener("click", e => {
  const b = e.target.closest("[data-go],[data-act],[data-m],[data-sheet],[data-add]"); if (!b) return;
  if (b.dataset.go) { closeAll(); return go(b.dataset.go); }
  if (b.dataset.m) return openSheet("match", b.dataset.m);
  if (b.dataset.sheet) return openSheet(b.dataset.sheet, b.dataset.arg || "");
  if (b.dataset.add) return ACT.add(b.dataset.add);
  const [k, ...v] = b.dataset.act.split(":"); ACT[k]?.(v.join(":"), b, e);
});
const isOn = k => slip().includes(k);
document.addEventListener("input", e => { const [k, ...v] = (e.target.dataset.type || "").split(":"); TYPE[k]?.(e.target.value, v.join(":")); });
document.addEventListener("submit", e => { e.preventDefault(); const [k, ...v] = (e.target.dataset.send || "").split(":"); document.activeElement?.blur(); ACT[k]?.(v.join(":"), e.target, e); });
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
addEventListener("error", e => track("error", `${e.message}`.slice(0, 40)));
let INSTALL = null;                                        // Android's own "add to home screen", kept for the settings button
addEventListener("beforeinstallprompt", e => { e.preventDefault(); INSTALL = e; });
addEventListener("DOMContentLoaded", async () => {
  const h = location.hash.slice(1);
  if (VIEWS[h]) screen = h;
  if (h.startsWith("s=")) SLIPLINK = readSlipLink(location.hash);
  if (h.startsWith("c=")) { const r = await get("api/slip?c=" + encodeURIComponent(h.slice(2))); SLIPLINK = r?.keys ? {date: r.day, keys: r.keys} : {gone: true}; }
  if (SLIPLINK) screen = "slips";
  history.replaceState(null, "", "#" + screen);
  render(); load(); loadMind(); track("open", standalone() ? "home" : "web");
});
let SLIPLINK = null;                                      // a slip someone sent (slips.js shows it)
