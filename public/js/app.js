// Nod. Reads what the brain wrote (board.json, results.json), draws the screen in the address, and answers to touch.
import { toast, icon, store } from "./ui.js";
import { SCREENS, tailorDoes, markKept, choose, slipHTML, slipOdds, LOW, HIGH, WIDE } from "./screens.js";
import { match } from "./match.js";

const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)], main = $("#main"), box = $("#match"), sheet = $("#get"), root = document.documentElement;
const calm = matchMedia("(prefers-reduced-motion: reduce)"), wide = matchMedia("(min-width: 44rem) and (min-height: 32rem)");
let board = null, results = null, at = "today", seen = 0, install = null, slide = 0, watch = null;

const inApp = matchMedia("(display-mode: standalone)").matches || navigator.standalone || document.referrer.startsWith("android-app://");
const buzz = () => { try { navigator.vibrate?.(4); } catch { /* not every phone may */ } };

async function get(name) { const r = await fetch(name, { cache: "no-cache" }); if (!r.ok) throw new Error(name); return r.json(); }

async function load(quiet) {
  document.body.classList.add("nodding");
  try {
    [board, results] = await Promise.all([get("/board.json"), get("/results.json")]);
    board.features ||= {}; seen = Date.now();
    await markKept(); draw(quiet);
  } catch {
    if (!board) main.innerHTML = `<div class="blank"><svg class="shape" viewBox="0 0 100 100" aria-hidden="true"><circle class="not" cx="50" cy="50" r="40"/></svg><h1>No connection</h1><button class="go" data-again>Try again</button></div>`;
    else if (!quiet) toast("No connection");
  } finally { setTimeout(() => document.body.classList.remove("nodding"), 500); }
}

/* ---------- drawing ---------- */
function draw(quiet) {
  if (quiet && (["ask", "stake"].includes(document.activeElement?.id) || box.open || ruling || (at === "tailor" && $("#cut")))) return;   // never pull the page from under someone
  const s = SCREENS.find((x) => x.id === at) || SCREENS[0], y = main.scrollTop, open = $$("details[open]").map((d) => $$("details").indexOf(d));
  main.dataset.screen = s.id; main.innerHTML = s.draw(board, results);
  $("#bar").innerHTML = s.bar(board) + (inApp ? "" : `<button class="round" data-get aria-label="Get the app">${icon.get}</button>`);
  $("#nav").innerHTML = SCREENS.map((x) => `<a href="#/${x.id}"${x.id === s.id ? ' aria-current="page"' : ""} title="${x.name}">${x.icon}<span>${x.name}</span></a>`).join("");
  document.title = s.id === "today" ? "Nod" : `${s.name} | Nod`;
  open.forEach((i) => $$("details")[i]?.setAttribute("open", ""));
  tone(""); if (s.id === "today") deck(quiet); if (s.id === "tailor") ruler(); if (s.id === "card") hours();
  main.scrollTop = quiet ? y : 0;
}

function tone(t, half = "") {
  if (wide.matches) t = half = "";
  document.body.dataset.tone = t; document.body.dataset.half = half && (half === "50" ? 2 : 1); $("meta[name=theme-color]").content = getComputedStyle(document.body).getPropertyValue(t ? "--bus" : "--paper").trim();
}

// Today on a phone: one pick fills the screen, swipe for the next. On anything bigger they stand side by side.
function deck(keep) {
  const d = $(".deck"), all = $$(".slide"), pips = $$(".pips button"); watch?.disconnect(); if (!d) return;
  if (!keep) slide = 0;
  const on = (i) => { slide = i; all.forEach((x, j) => x.classList.toggle("in", wide.matches || j === i)); pips.forEach((x, j) => x.toggleAttribute("aria-current", j === i)); const n = $("#name"); if (n) n.textContent = wide.matches ? "" : all[i].dataset.name; tone(all[i].dataset.tone, all[i].querySelector(".two") ? "" : all[i].dataset.half); };
  if (keep && !wide.matches) d.scrollLeft = slide * d.clientWidth;
  on(slide);
  watch = new IntersectionObserver((es) => { if (!wide.matches) for (const e of es) if (e.isIntersecting) { const i = all.indexOf(e.target); if (i !== slide) { on(i); store.set("swiped", 1); } } }, { root: d, threshold: .6 });
  all.forEach((x) => watch.observe(x));
  if (!keep && !wide.matches && !calm.matches && !store.get("swiped", 0)) d.animate([{ transform: "none" }, { transform: "translateX(-3.5rem)" }, { transform: "none" }], { duration: 900, delay: 1400, easing: "cubic-bezier(.3,0,.2,1)" });
}
const go = (i) => { const d = $(".deck"); d?.scrollTo({ left: i * d.clientWidth, behavior: calm.matches ? "auto" : "smooth" }); };

function hours() {
  const btn = $$("[data-hour]"), marks = btn.map((b) => $(`#h${b.dataset.hour.replace(":", "")}`)); if (!btn.length) return;
  const tiles = $$(".wall > div"), see = () => {                 // the hour of the first match still in sight
    const top = main.getBoundingClientRect().top + 90, first = tiles.findIndex((x) => x.getBoundingClientRect().bottom > top);
    let i = 0; marks.forEach((m, j) => { if (tiles.indexOf(m) <= first) i = j; });
    btn.forEach((b, j) => b.toggleAttribute("aria-current", j === i));
  };
  main.onscroll = () => { if (at === "card") see(); }; see();
}

/* ---------- the ruler ---------- */
let ruling = false, busy = 0;
function ruler() {
  const r = $(".ruler"); if (!r) return;
  const place = () => { r.scrollLeft = Math.log(tailorDoes.wanted() / LOW) * WIDE; }; place();
  let last = Math.round(r.scrollLeft / 21), held = null, quiet = true; requestAnimationFrame(() => requestAnimationFrame(() => { quiet = false; }));
  r.settle = () => { quiet = true; place(); requestAnimationFrame(() => requestAnimationFrame(() => { quiet = false; })); };
  r.addEventListener("scroll", () => {
    if (quiet) return;
    const v = Math.min(HIGH, LOW * Math.exp(r.scrollLeft / WIDE)), n = Math.round(r.scrollLeft / 21); r.setAttribute("aria-valuenow", v.toFixed(2));
    if (n !== last) { last = n; buzz(); }
    ruling = true; cancelAnimationFrame(busy); busy = requestAnimationFrame(() => { tailorDoes.odds(board, v); slip(); });
    clearTimeout(r.done); r.done = setTimeout(() => { ruling = false; }, 200);
  });
  r.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse") { held = [e.clientX, r.scrollLeft]; r.setPointerCapture(e.pointerId); } });
  r.addEventListener("pointermove", (e) => { if (held) r.scrollLeft = held[1] - (e.clientX - held[0]); });
  for (const k of ["pointerup", "pointercancel"]) r.addEventListener(k, () => { held = null; });
  r.addEventListener("wheel", (e) => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { e.preventDefault(); r.scrollLeft += e.deltaY / 2; } }, { passive: false });
  r.addEventListener("keydown", (e) => { const d = { ArrowRight: 21, ArrowUp: 21, ArrowLeft: -21, ArrowDown: -21, PageUp: 105, PageDown: -105 }[e.key]; if (d) { e.preventDefault(); r.scrollLeft += d; } });
}
function slip(sel) { $("#cut").innerHTML = slipHTML(board); $("#total").textContent = slipOdds(); if (sel) $(sel)?.focus({ preventScroll: true }); }

/* ---------- one match ---------- */
// the drawing itself travels from the list to the page and back
function morph(from, change, to) {
  if (!document.startViewTransition || calm.matches || !from) { change(); return; }
  from.style.viewTransitionName = "shape";
  const t = document.startViewTransition(() => { from.style.viewTransitionName = ""; change(); const e = to(); if (e) e.style.viewTransitionName = "shape"; });
  t.finished.finally(() => { const e = to(); if (e) e.style.viewTransitionName = ""; });
}
const small = (id, bet) => { const e = $$(`#main [data-match="${CSS.escape(id)}"]`).find((x) => (!bet || x.dataset.bet === bet) && x.getBoundingClientRect().width); return e && $(".art svg", e); };
let shown = null;
function open(id, bet, from) {
  const p = board.picks.find((x) => x.id === id);
  if (!p) { history.replaceState(null, "", "#/" + at); draw(); return; }
  if (!main.children.length) draw();
  shown = [id, bet];
  morph(from, () => { box.innerHTML = match(p, board, bet); if (!box.open) box.showModal(); box.scrollTop = 0; $("h1", box).focus({ preventScroll: true }); }, () => $(".art svg", box));
}
function shut() { if (box.open) morph($(".art svg", box), () => box.close(), () => shown && small(...shown)); }
box.addEventListener("cancel", (e) => { e.preventDefault(); back(); });
function back() { if (location.hash.startsWith("#/match") && history.state?.in) history.back(); else { history.replaceState(null, "", "#/" + at); shut(); } }

function route() {
  const [, a = "today", b, c] = location.hash.split("/");
  if (!board) return;
  if (a === "match") { open(b, c); return; }
  const was = at;
  if (a === "slip") { tailorDoes.open(board, b, decodeURIComponent(c || "")); history.replaceState(null, "", "#/tailor"); at = "tailor"; } else at = SCREENS.some((f) => f.id === a) ? a : "today";
  if (box.open) { shut(); if (at === was) return; }
  document.body.classList.remove("nodding"); void root.offsetWidth; document.body.classList.add("nodding"); setTimeout(() => document.body.classList.remove("nodding"), 500);
  if (document.startViewTransition && !calm.matches && at !== was) document.startViewTransition(() => draw()); else draw();
}

/* ---------- getting the app ---------- */
function getApp() {
  const ua = navigator.userAgent, ios = /iphone|ipad|ipod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1), android = /android/i.test(ua);
  sheet.innerHTML = `<button class="round shut" data-close aria-label="Close">${icon.shut}</button><img src="/icon.svg" alt="" width="96" height="96"><h1>Nod</h1>
    ${ios ? `<ol><li>Tap Share</li><li>Tap Add to Home Screen</li></ol>` : `<a class="go" href="/nod.apk" download>Download for Android</a>${install ? `<button data-install>Install without downloading</button>` : ""}${android ? "" : `<p class="quiet">On iPhone, open this page in Safari, tap Share, then Add to Home Screen.</p>`}`}`;
  sheet.showModal();
}
sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); });

/* ---------- touch ---------- */
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-match],[data-shut],[data-close],[data-again],[data-get],[data-install],[data-slide],[data-hour],[data-which],[data-tell],[data-kind],[data-swap],[data-drop],[data-keep],[data-share],[data-forget]");
  if (!t) return;
  const d = t.dataset, again = (sel) => { const y = main.scrollTop; draw(); main.scrollTop = y; if (sel) $(sel)?.focus({ preventScroll: true }); };
  if ("shut" in d) back();
  else if ("close" in d) sheet.close();
  else if (d.match) { const h = `#/match/${d.match}/${d.bet}`; if (box.open) { history.replaceState(history.state, "", h); open(d.match, d.bet); } else { history.pushState({ in: true }, "", h); open(d.match, d.bet, $(".art svg", t)); } }
  else if ("again" in d) load();
  else if ("get" in d) getApp();
  else if ("install" in d) { install?.prompt(); install = null; sheet.close(); }
  else if ("slide" in d) go(+d.slide);
  else if ("hour" in d) { const m = $(`#h${d.hour.replace(":", "")}`); main.scrollTo({ top: m.offsetTop - $(".hours").offsetHeight, behavior: calm.matches ? "auto" : "smooth" }); }
  else if ("which" in d) { choose.which(d.which); again(`[data-which=${d.which}]`); }
  else if ("tell" in d) { choose.tell(d.tell); buzz(); again(`[data-tell="${d.tell}"]`); }
  else if ("kind" in d) { tailorDoes.kind(board, d.kind); const y = main.scrollTop; $("#ask").value = ""; again(`[data-kind=${d.kind}]`); main.scrollTop = y; }
  else if ("swap" in d) { tailorDoes.swap(board, +d.swap); buzz(); slip(`[data-swap="${d.swap}"]`); }
  else if ("drop" in d) { tailorDoes.drop(board, +d.drop); buzz(); slip(); }
  else if ("keep" in d) { tailorDoes.keep(board); again("[data-keep]"); }
  else if ("share" in d) tailorDoes.share(board);
  else if ("forget" in d) { tailorDoes.forget(board, +d.forget); again(); }
});
document.addEventListener("change", (e) => { if ("league" in e.target.dataset) { choose.league(e.target.value); draw(); $("[data-league]")?.focus(); } });
document.addEventListener("submit", (e) => { e.preventDefault(); const a = $("#ask"); tailorDoes.say(board, a.value); a.blur(); draw(); });
document.addEventListener("input", (e) => { if (e.target.id === "stake") $(".pays output").textContent = tailorDoes.stake(e.target.value); });
document.addEventListener("keydown", (e) => { if (at === "today" && !box.open && !wide.matches && /^Arrow(Left|Right)$/.test(e.key)) go(slide + (e.key === "ArrowRight" ? 1 : -1)); });

// shapes lean a little towards the finger or the mouse
addEventListener("pointermove", (e) => {
  const t = e.target.closest?.(".pick, dialog .art"); if (!t || calm.matches) return;
  const r = t.getBoundingClientRect(); t.style.setProperty("--mx", ((e.clientX - r.left) / r.width - .5).toFixed(2)); t.style.setProperty("--my", ((e.clientY - r.top) / r.height - .5).toFixed(2));
}, { passive: true });
document.addEventListener("pointerout", (e) => { const t = e.target.closest?.(".pick, dialog .art"); if (t && !t.contains(e.relatedTarget)) { t.style.removeProperty("--mx"); t.style.removeProperty("--my"); } });

addEventListener("hashchange", route);
wide.addEventListener("change", () => board && draw(true));
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - seen > 3 * 60e3) load(true); });
setInterval(() => { if (!document.hidden && board) load(true); }, 5 * 60e3);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

at = (location.hash.split("/")[1] || "today").replace(/^(match|slip)$/, "today"); if (!SCREENS.some((s) => s.id === at)) at = "today";
await load();
if (/^#\/(match|slip)/.test(location.hash)) route();
