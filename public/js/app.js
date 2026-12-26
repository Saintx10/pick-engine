// Nod. Reads what the brain wrote (board.json, results.json), shows it as a core and a list, and answers to touch.
import { toast, icon, day } from "./ui.js";
import { SECTIONS, tailorDoes, markKept, choose, slipHTML, LOW, HIGH } from "./screens.js";
import { match } from "./match.js";
import { Core, ARC } from "./core.js";

const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)], main = $("#main"), stage = $("#stage"), sheet = $("#get");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, core = Core($("canvas"), calm);
let board = null, results = null, at = "today", inside = null, seen = 0, install = null, spots = {};
const section = () => SECTIONS.find((s) => s.id === at);
const inApp = matchMedia("(display-mode: standalone)").matches || navigator.standalone || document.referrer.startsWith("android-app://");
const buzz = (n = 5) => { try { navigator.vibrate?.(n); } catch { /* not every phone may */ } };

async function get(name) { const r = await fetch(name, { cache: "no-cache" }); if (!r.ok) throw new Error(name); return r.json(); }
async function load(quiet) {
  try {
    [board, results] = await Promise.all([get("/board.json"), get("/results.json")]);
    board.features ||= {}; seen = Date.now(); $("#date").textContent = day(board.day);
    await markKept(); if (!quiet || !(["ask", "stake"].includes(document.activeElement?.id) || turning || inside || at === "tailor")) draw(quiet);
  } catch {
    if (!board) { core.set({ mode: "today", nodes: [] }); main.innerHTML = `<div class="nothing"><h1>No connection</h1><p><button class="btn" data-again>Try again</button></p></div>`; } else if (!quiet) toast("No connection");
  }
}

/* ---------- drawing ---------- */
let shown = 0, tween = 0;
function read() {                                            // what is written in the core; numbers run to their new value
  const r = section().read(board, results), el = $("#read"); el.className = r.two ? "two" : r.dim ? "dim" : "";
  if (r.two) { shown = 0; el.innerHTML = r.two.map(([n, w]) => `<p><b>${n}</b><span>${w}</span></p>`).join(""); return; }
  if (!$("b.big", el)) el.innerHTML = `<b class="big"></b><p class="under"></p><p class="match"></p>`;
  $(".under", el).textContent = r.under; $(".match", el).textContent = r.match;
  const big = $("b.big", el), to = parseFloat(r.big.replace(/,/g, "")) || 0, from = shown || to, t0 = performance.now(); cancelAnimationFrame(tween); shown = to;
  big.style.setProperty("--n", Math.max(4, r.big.length));
  if (calm || turning || !to || from === to) { big.textContent = r.big; return; }
  const step = (t) => { const k = Math.min(1, (t - t0) / 420), v = from + (to - from) * (1 - (1 - k) ** 3); big.textContent = k < 1 ? v.toFixed(r.big.includes(".") ? 2 : 0) : r.big; if (k < 1) tween = requestAnimationFrame(step); }; tween = requestAnimationFrame(step);
}
function shine(jump) { const s = section(), c = s.core(board, results); core.set({ mode: s.id, dial: null, ...c }); if (c.at >= 0) core.face(c.at, jump); read(); dialValue(); }

function draw(keep) {
  const s = section(), y = main.scrollTop, open = $$("details", main).map((d) => d.open); document.body.dataset.at = s.id; document.body.classList.toggle("deep", !!inside);
  $("#nav").innerHTML = SECTIONS.map((x) => `<a href="#/${x.id}"${x.id === s.id ? ' aria-current="page"' : ""}>${x.name}</a>`).join("");
  document.title = s.id === "today" ? "Nod" : `${s.name} | Nod`;
  const p = inside && board.picks.find((x) => x.id === inside[0]); if (!p) inside = null;
  main.innerHTML = p ? match(p, board, inside[1]) : s.list(board, results);
  if (keep) $$("details", main).forEach((d, i) => { if (open[i] != null) d.open = open[i]; });
  main.scrollTop = keep ? y : 0; shine(!keep);
}

// choose one of the matches in orbit: its line opens, the core turns to it and answers
function select(i, { scroll = true, feel = true } = {}) {
  const s = section(); if (!s.pick || i < 0) return;
  s.pick(i); const rows = $$(".row", main); rows.forEach((r, j) => { r.classList.toggle("open", j === i); $(".hit", r)?.setAttribute("aria-expanded", j === i); });
  shine(); const st = core.st.nodes[i];
  if (feel) { buzz(); if (st === "won") core.nod(); else if (st === "lost") core.shake(); else core.pulse(); }
  if (scroll) rows[i]?.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

/* ---------- where we are ---------- */
function route() {
  if (!board) return;
  const [, a = "today", b, c] = location.hash.split("/"), was = at, deep = inside;
  if (deep || a === "match") { /* a match opens over the section it was opened from */ }
  if (!deep && a === "match") spots[at] = main.scrollTop;
  inside = a === "match" ? [b, c] : null;
  if (a === "slip") { tailorDoes.open(board, b, decodeURIComponent(c || "")); history.replaceState(null, "", "#/tailor"); at = "tailor"; } else if (a !== "match") at = SECTIONS.some((f) => f.id === a) ? a : "today";
  draw(); if (inside) $("h1", main)?.focus({ preventScroll: true }); else if (deep && at === was) main.scrollTop = spots[at] || 0;
  main.classList.remove("in"); void main.offsetWidth; main.classList.add("in");
}

/* ---------- the stage under a finger ---------- */
let turning = false, held = null, due = 0;
const spotOf = (e) => { const r = stage.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, angle = ([x, y]) => { const [cx, cy] = core.centre; return Math.atan2(y - cy, x - cx); };
function turn(u) {
  u = Math.min(1, Math.max(0, u)); const before = Math.round(core.st.dial * 90); tailorDoes.turn(board, u); $("#cut").innerHTML = slipHTML(board); shine(); if (Math.round(u * 90) !== before) buzz(3);
}
function dialValue() { const on = at === "tailor" && !inside; stage.tabIndex = on ? 0 : -1; for (const [k, v] of Object.entries({ role: "slider", "aria-label": "Odds", "aria-valuemin": LOW, "aria-valuemax": HIGH, "aria-valuenow": tailorDoes.wanted().toFixed(2) })) on ? stage.setAttribute(k, v) : k === "aria-label" ? stage.setAttribute(k, "The core") : stage.removeAttribute(k); }
stage.addEventListener("pointerdown", (e) => { if (!board) return; const p = spotOf(e); held = { p, a: angle(p), u: core.st.dial, moved: 0, i: core.st.at }; stage.setPointerCapture(e.pointerId); core.point({ x: p[0], y: p[1] }); });
stage.addEventListener("pointermove", (e) => {
  const p = spotOf(e); if (e.pointerType === "mouse" || held) core.point({ x: p[0], y: p[1] }); if (!held) return;
  held.moved += Math.hypot(p[0] - held.p[0], p[1] - held.p[1]);
  if (at === "tailor") {
    const [cx, cy] = core.centre, near = Math.hypot(held.p[0] - cx, held.p[1] - cy) < core.O * .35, a = angle(p); let d = near ? (p[0] - held.p[0]) / core.O : a - held.a; if (d > Math.PI) d -= Math.PI * 2; if (d < -Math.PI) d += Math.PI * 2;
    held.u = Math.min(1, Math.max(0, held.u + d / (ARC[1] - ARC[0]))); held.a = a; held.p = p; turning = held.moved > 3;
    if (turning) { core.st.dial = held.u; cancelAnimationFrame(due); due = requestAnimationFrame(() => turn(held?.u ?? core.st.dial)); }
  } else if (section().pick && !inside && core.st.nodes.length) { const i = core.drag((p[0] - held.p[0]) / core.O); held.p = p; if (held.moved > 6 && i !== held.i) { held.i = i; select(i, { feel: false }); core.st.hold = true; buzz(3); } }
});
for (const k of ["pointerup", "pointercancel"]) stage.addEventListener(k, (e) => {
  if (!held) return; const h = held; held = null; core.drop(); if (e.pointerType !== "mouse") core.point(null);
  if (at === "tailor") { turning = false; if (h.moved > 3) { turn(h.u); read(); } else { const [cx, cy] = core.centre, r = Math.hypot(h.p[0] - cx, h.p[1] - cy); if (r > core.O * .75) { let a = h.a; while (a < ARC[0]) a += Math.PI * 2; if (a <= ARC[1]) turn((a - ARC[0]) / (ARC[1] - ARC[0])); } else core.pulse(...h.p); } return; }
  if (h.moved < 6) { const i = inside ? null : core.hit(...h.p); if (i != null) select(i); else { core.pulse(...h.p); core.nod(); } } else if (section().pick) core.face(core.st.at);
});
stage.addEventListener("pointerleave", () => { if (!held) core.point(null); });
stage.addEventListener("wheel", (e) => { if (at === "tailor" && !inside) { e.preventDefault(); turn(tailorDoes.level() + Math.sign(e.deltaY || e.deltaX) * .008); } }, { passive: false });
stage.addEventListener("keydown", (e) => { const d = { ArrowRight: .01, ArrowUp: .01, ArrowLeft: -.01, ArrowDown: -.01, PageUp: .06, PageDown: -.06 }[e.key]; if (d && at === "tailor") { e.preventDefault(); turn(tailorDoes.level() + d); } });

/* ---------- getting the app ---------- */
function getApp() {
  const ua = navigator.userAgent, ios = /iphone|ipad|ipod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1), android = /android/i.test(ua);
  sheet.innerHTML = `<button class="round shut" data-close aria-label="Close">${icon.shut}</button><img src="/icon.svg" alt="" width="88" height="88"><h1>Nod</h1>
    ${ios ? `<ol><li>Tap Share</li><li>Tap Add to Home Screen</li></ol>` : `<a class="btn" href="/nod.apk" download>Download for Android</a>${install ? `<button class="btn quiet" data-install>Install without downloading</button>` : ""}${android ? "" : `<p class="soft">On iPhone, open this page in Safari, tap Share, then Add to Home Screen.</p>`}`}`;
  sheet.showModal();
}
sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); });

/* ---------- touch ---------- */
const slip = (sel) => { $("#cut").innerHTML = slipHTML(board); shine(); if (sel) $(sel)?.focus({ preventScroll: true }); };
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-row],[data-back],[data-close],[data-again],[data-get],[data-install],[data-which],[data-kind],[data-swap],[data-drop],[data-keep],[data-share],[data-forget]"); if (!t) return;
  const d = t.dataset, again = (sel) => { draw(true); if (sel) $(sel)?.focus({ preventScroll: true }); };
  if ("row" in d) {
    const s = section(), known = board.picks.some((p) => p.id === d.row);
    if (!inside && s.pick) { const r = t.closest(".row"), i = $$(".row", main).indexOf(r); if (r.classList.contains("open")) location.hash = `#/match/${d.row}/${d.bet}`; else select(i, { scroll: false }); }
    else if (known) { const h = `#/match/${d.row}/${d.bet}`; if (inside) { history.replaceState(null, "", h); route(); } else location.hash = h; }
  }
  else if ("back" in d) { if (history.length > 1 && spots[at] != null) history.back(); else location.hash = "#/" + at; }
  else if ("close" in d) sheet.close();
  else if ("again" in d) load();
  else if ("get" in d) getApp();
  else if ("install" in d) { install?.prompt(); install = null; sheet.close(); }
  else if ("which" in d) { choose.which(d.which); draw(); $(`[data-which=${d.which}]`)?.focus({ preventScroll: true }); core.pulse(); }
  else if ("kind" in d) { tailorDoes.kind(board, d.kind); again(`[data-kind=${d.kind}]`); core.pulse(); }
  else if ("swap" in d) { tailorDoes.swap(board, +d.swap); buzz(); slip(`[data-swap="${d.swap}"]`); core.pulse(); }
  else if ("drop" in d) { tailorDoes.drop(board, +d.drop); buzz(); slip(); }
  else if ("keep" in d) { tailorDoes.keep(board); again("[data-keep]"); core.nod(); }
  else if ("share" in d) tailorDoes.share(board);
  else if ("forget" in d) { tailorDoes.forget(board, +d.forget); again(); }
});
document.addEventListener("change", (e) => { if ("league" in e.target.dataset) { choose.league(e.target.value); draw(); $("[data-league]")?.focus({ preventScroll: true }); } });
document.addEventListener("submit", (e) => { e.preventDefault(); const a = $("#ask"); tailorDoes.say(board, a.value); a.blur(); draw(); core.nod(); });
document.addEventListener("input", (e) => { if (e.target.id === "stake") $(".pays output").textContent = tailorDoes.stake(e.target.value); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && inside && !sheet.open) $("[data-back]")?.click(); });

addEventListener("hashchange", route);
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - seen > 3 * 60e3) load(true); });
setInterval(() => { if (!document.hidden && board) load(true); }, 5 * 60e3);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

$("#getapp").innerHTML = icon.get; $("#getapp").hidden = inApp;
const first = location.hash.split("/")[1]; if (SECTIONS.some((s) => s.id === first)) at = first;
await load(); if (/^#\/(match|slip)/.test(location.hash)) route();
