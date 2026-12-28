// Nod. Reads what the brain wrote (board.json, results.json) and the live scores, draws the screen in the address, answers to touch.
import { toast, icon, day, setLive, setDay } from "./ui.js";
import { SCREENS, tailorDoes, markKept, choose, slipHTML, quickHTML, aboutHalfCorners } from "./screens.js";
import { match } from "./match.js";
import { pull, playing } from "./live.js";
import { Orb } from "./orb.js";
import "./lib/number-flow.js";

const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)], main = $("#main"), sheet = $("#get"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let board = null, results = null, at = "today", inside = null, seen = 0, install = null, orb = null, drawn = "";
const spots = {}, inApp = matchMedia("(display-mode: standalone)").matches || navigator.standalone || document.referrer.startsWith("android-app://");
const buzz = () => { try { navigator.vibrate?.(5); } catch { /* not every phone may */ } };
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

async function get(name) { const r = await fetch(name, { cache: "no-cache" }); if (!r.ok) throw new Error(name); return r.json(); }
async function load(quiet) {
  try {
    const [b, r] = await Promise.all([get("/board.json"), get("/results.json")]); if (board?.day !== b.day) tailorDoes.fresh();
    board = b; results = r; setDay(b.day); board.features ||= {}; seen = Date.now(); $("#date").textContent = day(board.day); await markKept(); draw(quiet); watch();
  } catch (e) {
    if (!board) main.innerHTML = `<div class="nothing"><h1>No connection</h1><p><button class="btn" data-again>Try again</button></p></div>`; else if (!quiet) toast("No connection");
  }
}

// the live scores: every half minute, only while something is on and someone is looking
let timer = 0;
async function watch() {
  clearTimeout(timer); if (!board || document.hidden) return;
  if (board.picks.some((p) => playing(p))) { setLive(await pull(board.picks, aboutHalfCorners)); draw(true); }
  timer = setTimeout(watch, 30e3);
}

/* ---------- drawing ---------- */
const screen = () => SCREENS.find((s) => s.id === at) || SCREENS[0];
function draw(quiet) {
  const p = inside && board.picks.find((x) => x.id === inside[0]); if (!p) inside = null;
  if (quiet && at === "tailor" && !inside && document.activeElement?.id === "odds") return;      // never pull the page from under someone
  const html = p ? match(p, inside[1], board) : screen().draw(board, results); if (quiet && html === drawn) return;
  const y = scrollY; drawn = html; main.innerHTML = html; if (quiet) scrollTo(0, y);
  document.title = at === "today" && !p ? "Nod" : `${p ? "Match" : screen().name} | Nod`; $("#back").hidden = !p; $(".name").hidden = !!p;
  $("#nav").innerHTML = SCREENS.map((x) => `<a href="#/${x.id}"${x.id === at ? ' aria-current="page"' : ""}>${icon[x.id + (x.id === at ? "On" : "")]}<span>${x.name}</span></a>`).join("");
  roll();
  const c = $("canvas", main); if (c) { const t = c.dataset.orb; orb = Orb(c, quiet ? orb?.last || t : "wait", calm); orb.last = t; orb.tone(t); } else orb = null;
}

// the slip's odds roll from what they were to what they are
let rolled = 0;
function roll() { const n = $("#total"); if (!n) return; n.format = { minimumFractionDigits: 2, maximumFractionDigits: 2 }; n.locales = "en-NG"; if (n.animated != null) n.animated = !calm; const to = +n.dataset.value; if (rolled && rolled !== to) { n.update(rolled); requestAnimationFrame(() => n.update(to)); } else n.update(to); rolled = to; }
// a badge that won't load: the one for light screens, then the club's first letter
document.addEventListener("error", (e) => { const i = e.target; if (!i.matches?.("img.crest")) return; if (i.src.includes("500-dark")) i.src = i.src.replace("500-dark", "500"); else { const x = document.createElement("i"); x.className = `${i.className} none`; x.textContent = i.dataset.initial; i.replaceWith(x); } }, true);

const key = () => (inside ? "match" : at);
function route() {
  if (!board) return; spots[key()] = scrollY;
  const [, a = "today", b, c] = location.hash.split("/"), from = inside, was = at; inside = a === "match" ? [b, c] : null;
  if (a === "slip") { tailorDoes.open(board, b, decodeURIComponent(c || "")); at = "tailor"; } else if (a !== "match") at = SCREENS.some((s) => s.id === a) ? a : "today";
  const y = !inside && (from || at !== was) ? (from && at === was ? spots[at] || 0 : 0) : 0, go = () => { draw(); scrollTo(0, y); };
  if (document.startViewTransition && !calm) { document.documentElement.dataset.way = inside ? "in" : from ? "out" : "flat"; document.startViewTransition(go); } else go();
}

/* ---------- getting the app ---------- */
function getApp() {
  const ua = navigator.userAgent, ios = /iphone|ipad|ipod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1), android = /android/i.test(ua);
  sheet.innerHTML = `<button class="round shut" data-close aria-label="Close">${icon.shut}</button><img src="/icon.svg" alt="" width="88" height="88"><h1>Nod</h1>
    ${ios ? `<ol><li>Tap Share</li><li>Tap Add to Home Screen</li></ol>` : `<a class="btn" href="/nod.apk" download>Download for Android</a>${install ? `<button class="btn quiet" data-install>Install without downloading</button>` : ""}${android ? "" : `<p class="quiet">On iPhone, open this page in Safari, tap Share, then Add to Home Screen.</p>`}`}`;
  sheet.showModal();
}
sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); });

/* ---------- touch ---------- */
const recut = (field) => { $("#cut").innerHTML = slipHTML(board); roll(); $(".quick").innerHTML = quickHTML(); if (field) $("#odds").value = tailorDoes.value(); orb?.nod(); drawn = ""; };
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-back],[data-close],[data-again],[data-get],[data-install],[data-odds],[data-keep],[data-share],[data-forget],[data-tab],[data-which],[data-sport],canvas,nav a"); if (!t) return;
  const d = t.dataset;
  if (t.matches("nav a[aria-current]") && !inside) { e.preventDefault(); scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" }); }
  else if ("back" in d) { if (spots[at] != null) history.back(); else location.hash = "#/" + at; }
  else if ("close" in d) sheet.close();
  else if ("again" in d) load();
  else if ("get" in d) getApp();
  else if ("install" in d) { install?.prompt(); install = null; sheet.close(); }
  else if ("odds" in d) { buzz(); tailorDoes.odds(board, +d.odds); recut(true); $(`[data-odds="${d.odds}"]`)?.focus({ preventScroll: true }); }
  else if ("keep" in d) { buzz(); tailorDoes.keep(board); recut(); }
  else if ("share" in d) { tailorDoes.share(board); recut(); }
  else if ("forget" in d) { tailorDoes.forget(+d.forget); draw(true); }
  else if ("tab" in d) { choose.tab(d.tab); draw(true); $(`[data-tab=${d.tab}]`)?.focus({ preventScroll: true }); }
  else if ("sport" in d) { buzz(); choose.sport(d.sport); const x = $(".sports").scrollLeft; draw(); $(".sports").scrollLeft = x; $(`[data-sport=${d.sport}]`)?.focus({ preventScroll: true }); $(`[data-sport=${d.sport}]`)?.scrollIntoView({ inline: "center", block: "nearest", behavior: calm ? "auto" : "smooth" }); }
  else if ("which" in d) { choose.which(d.which); draw(true); $(`[data-which=${d.which}]`)?.focus({ preventScroll: true }); }
  else if (t.matches("canvas")) orb?.nod();
});
let typing = 0;
document.addEventListener("input", (e) => { if (e.target.id === "odds") { clearTimeout(typing); const v = e.target.value; typing = setTimeout(() => { if (tailorDoes.odds(board, v)) recut(); }, 180); } });
document.addEventListener("focusin", (e) => { if (e.target.id === "odds") e.target.select(); });
document.addEventListener("focusout", (e) => { if (e.target.id === "odds") { clearTimeout(typing); if (!tailorDoes.odds(board, e.target.value)) toast("1.30 or more"); recut(true); } });
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id === "odds") e.target.blur(); if (e.key === "Escape" && inside && !sheet.open) $("#back").click(); });
document.addEventListener("change", (e) => { if ("league" in e.target.dataset) { choose.league(e.target.value); draw(); $("[data-league]")?.focus({ preventScroll: true }); } });
document.addEventListener("toggle", (e) => { if (e.target.dataset?.key) { choose.fold(e.target.dataset.key, e.target.open); drawn = ""; } }, true);

addEventListener("hashchange", route);
addEventListener("scroll", () => document.body.classList.toggle("moved", scrollY > 8), { passive: true });
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
document.addEventListener("visibilitychange", () => { if (document.hidden) return; if (Date.now() - seen > 3 * 60e3) load(true); else watch(); });
setInterval(() => { if (!document.hidden && board) load(true); }, 5 * 60e3);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

$("#getapp").innerHTML = icon.get; $("#getapp").hidden = inApp; $("#back").innerHTML = icon.back;
const first = location.hash.split("/")[1]; if (SCREENS.some((s) => s.id === first)) at = first;
await load(); if (/^#\/(match|slip)/.test(location.hash)) route();
