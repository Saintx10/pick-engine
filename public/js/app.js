// Nod. Reads what the brain wrote (board.json, results.json) and the live scores, draws the screen in the address, answers to touch.
import { orbit, roll_, toast, stand, brief, icon, face, dots, newestPic, day, setLive, setDay, share, store, esc, phoneOS } from "./ui.js";
import { SCREENS as BASE, more, daily, tailorDoes, markKept, choose, slips, slipKey, keepSlip, aboutHalfCorners, ofDay } from "./screens.js";
import { match, load as beside, around, open_ } from "./match.js";
import * as Calls from "./calls.js";
import { leg } from "./names.js";
import { daily as remark } from "./words.js";
import { beat, opened, oops, visited } from "./pulse.js";
import * as You from "./me.js";
import * as Folk from "./people.js";
import * as Group from "./group.js";
import * as Chat from "./chat.js";
import * as Phone from "./phone.js";
import * as Move from "./move.js";
import * as Climb from "./climb.js";
import * as Rope from "./rope.js";
import { guide, step, over } from "./guide.js";
import * as Island from "./island.js";
import { sorts } from "./tailor.js";
import { boom, boomDoes, lay } from "./boom.js";
import * as Watch from "./watch.js";
import * as Mine from "./build.js";
import { ticket } from "./ticket.js";
import { worth, could, question, unfollow, turnOn, sweep } from "./alerts.js";
import * as Nudge from "./nudge.js";
import * as Party from "./party.js";
import * as Year from "./newyear.js";
import { pull, playing } from "./live.js";
import * as Sound from "./sound.js";
import { Orb } from "./orb.js";
import "./lib/number-flow.js";

export const MARK = "nod";                    // build.mjs puts the release's own mark here and in app.css
const $ = (s, e = document) => e.querySelector(s), main = $("#main"), sheet = $("#sheet"), tour = $("#guide"), calm = matchMedia("(prefers-reduced-motion: reduce)").matches, smooth = calm ? "auto" : "smooth";
const SCREENS = [...BASE, { id: "boom", name: "Boom", draw: boom }, ...Folk.SCREENS];
const sews = () => (at === "boom" ? boomDoes : tailorDoes);                      // the two that make a slip from odds: the same page, another way of choosing
// the five places. Two of them hold more than one screen: those get a switch at the top, and remember which side you were on
const PLACES = [{ id: "today", name: "Today", also: "calls" }, { id: "card", name: "Matches" }, { id: "build", name: "Build", has: ["tailor", "climb", "boom"] }, { id: "people", name: "People", has: ["people", "chats", "best"] }, { id: "slips", name: "Slips", has: ["history"] }], place = () => PLACES.findIndex((x) => x.id === at || x.also === at || x.has?.includes(at)), last = {};
let greeted = false;                                                        // whoever is signed in is known: a page that was waiting for that is asked for again
let board = null, results = null, at = "today", inside = null, seen = 0, install = null, orb = null, drawn = "", tapped = false;
const spots = {}, buzz = () => { try { navigator.vibrate?.(5); } catch { /* not every phone may */ } };
// inside the app (installed, or the Android one) there is nothing to download
const kept = (() => { try { if (document.referrer.startsWith("android-app://")) sessionStorage.setItem("nod.app", 1); return !!sessionStorage.getItem("nod.app"); } catch { return false; } })();
const inApp = Phone.app || kept || matchMedia("(display-mode: standalone), (display-mode: minimal-ui), (display-mode: fullscreen)").matches || !!navigator.standalone;
// the first app, or the site put on the Home Screen by Chrome: both still run on Chrome, alerts and all
const old = phoneOS === "android" && inApp && !Phone.app;
Object.assign(Nudge.who, { me: () => You.me, site: !inApp, bell: could, ask: question });
around.on = Folk.onIt; Watch.join({ draw: () => draw(true), here: () => key() }); Calls.join({ draw: () => draw(true), here: () => key() }); Object.assign(more, { calls: Calls.strip, live: Watch.strip, word: remark, year: Year.season, today: (b) => Folk.around(b), climbs: Climb.riding, asks: Rope.invites, me: () => You.me?.name }); BASE.find((s) => s.id === "today").load = () => Promise.all([Folk.newest(), Calls.load().catch(() => {})]);
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

async function get(name) { const r = await fetch(name, { cache: "no-cache" }); if (!r.ok) throw new Error(name); return r.json(); }
// what this phone knew last, shown at once while the newest is on its way. Only today's: yesterday's picks would mislead
const kept_ = async (name) => { try { return await (await caches.match(name, { cacheName: "nod-days" }))?.json(); } catch { return null; } };
async function early() { const [b, r, x] = await Promise.all([kept_("/board.json"), kept_("/results.json"), kept_("/boom.json")]); if (board || !b || !r || b.day !== new Date(Date.now() + 36e5).toISOString().slice(0, 10)) return; board = b; results = r; lay(b, x); setDay(b.day); board.features ||= {}; route(true); You.hello(); }
async function load(quiet) {
  if (!board) await early();
  try {
    const [b, r, x] = await Promise.all([get("/board.json"), get("/results.json"), get("/boom.json").catch(() => null)]); if (board && board.day !== b.day) { tailorDoes.fresh(); boomDoes.fresh(); }
    const first = !board; board = b; results = r; lay(b, x); setDay(b.day); board.features ||= {}; seen = Date.now();
    if (first) route(true); else draw(true); await markKept(); draw(true); watch(); cheer(); You.hello().then(() => { if (!greeted) { greeted = true; fill(); } return Rope.load(); }).then(() => draw(true)).catch(() => {});
  } catch (e) {
    if (!board) main.innerHTML = `<div class="nothing"><h1>No connection</h1><p><button class="btn" data-again>Try again</button></p></div>`; else if (!quiet) toast("No connection"); if (!(e instanceof TypeError) && !/json/.test(e.message)) console.error(e);
  }
}

// everything read again, because somebody asked: the picks, the scores, this page, and a newer Nod if there is one
let renew = async () => false, asking_ = null; const turning = (on) => { $("#fresh").classList.toggle("on", on); $("#pull").classList.toggle("on", on); };
const fresh = () => (asking_ ||= (async () => { turning(true); const t = Date.now(); try { if (await Promise.race([renew().catch(() => false), new Promise((r) => setTimeout(r, 2500, false))])) return location.reload(); await load(); if (board) { fill(); await Promise.race([watch(), new Promise((r) => setTimeout(r, 4000))]); } await new Promise((r) => setTimeout(r, Math.max(0, 700 - Date.now() + t))); if (navigator.onLine !== false && board) toast("Up to date"); } finally { asking_ = null; turning(false); $("#pull").style.setProperty("--d", 0); } })());

// the live scores: every half minute, only while something is on and someone is looking
let timer = 0;
async function watch() {
  clearTimeout(timer); if (!board || document.hidden) return;
  if (board.picks.some((p) => playing(p))) { setLive(await pull(board.picks, aboutHalfCorners)); draw(true); }
  if (await Watch.glance(board)) draw(true); timer = setTimeout(watch, 30e3);
}

// a slip of yours that landed since you were last here
function cheer() { const s = !sheet.open && !tour.open && !document.hidden && Party.landed(board); if (s) { ask(Party.html(board, s), "party"); Party.burst($("#party"), calm); Sound.play("win"); } }

/* ---------- drawing ---------- */
const screen = () => SCREENS.find((s) => s.id === at) || SCREENS[0], PAGES = { ...You.PAGES, ...Rope.PAGES, ...Calls.PAGES, ...Move.PAGES, ...Watch.PAGES }, page = () => inside && PAGES[inside[0]];
const busy = () => { const e = document.activeElement; return e && main.contains(e) && /^(INPUT|SELECT|TEXTAREA)$/.test(e.tagName) && e.type !== "checkbox"; };      // never pull the page from under someone who is typing
function draw(quiet) {
  if (!board) return; const p = inside?.[0] === "match" && board.picks.find((x) => x.id === inside[1]), g = page(); if (inside && !p && !g) { inside = null; if (!quiet) toast("That match is no longer on the card"); }
  bar(); if (quiet && busy()) return;
  const html = p ? match(p, inside[2], board) : g ? g.draw(board, inside[1]) : sides() + screen().draw(board, results); if (quiet && html === drawn) return;
  const y = scrollY, on = quiet && main.contains(document.activeElement) && document.activeElement.dataset.do ? `[data-do="${document.activeElement.dataset.do}"]${document.activeElement.dataset.v ? `[data-v="${document.activeElement.dataset.v}"]` : ""}` : "", side = $(".sports")?.scrollLeft; drawn = html; main.innerHTML = html; if (quiet) { scrollTo(0, y); if (side) $(".sports")?.scrollTo(side, 0); if (on) $(on, main)?.focus({ preventScroll: true }); }
  document.title = at === "today" && !inside ? "Nod" : `${p ? "Match" : g ? g.title : screen().name} | Nod`; $("#back").hidden = !inside; document.body.classList.toggle("chatting", ["chat", "group"].includes(inside?.[0])); $(".name").hidden = !!inside;
  places(); roll(); roll_(calm);
  const c = $("canvas", main); if (c) { const t = c.dataset.orb; orb = Orb(c, quiet ? orb?.last || t : "wait", calm); orb.last = t; orb.tone(t); } else orb = null;
}
// the bar: five places, and a light that slides to where you are. A mark: a message is waiting, or something there is new since you last looked
const news = () => store.get("marks", []), ICON = { build: "tailor" };
function places() {
  const n = place(), e = $("#nav"), html = PLACES.map((x, i) => { const on = i === n, k = ICON[x.id] || x.id, new_ = (x.id === "people" && You.me?.mail) || (x.id === "build" && (Rope.asked().length || Rope.due().length)) || news().includes(x.id); return `<a href="#/${last[x.id] || x.has?.[0] || x.id}" data-place="${i}"${on && !inside ? ' aria-current="page"' : ""}${on ? ' class="here"' : ""}${new_ ? " data-new" : ""}>${icon[k + (on ? "On" : "")]}<span>${x.name}</span></a>`; }).join("");
  e.style.setProperty("--at", n); if (e.innerHTML !== html) e.innerHTML = html;
}
// the switch at the top of a place that holds more than one screen
const sides = () => { const x = PLACES[place()]; return x?.has?.length > 1 ? orbit(x.has.map((k) => ({ name: SCREENS.find((s) => s.id === k).name, on: k === at, href: `#/${k}`, badge: k === "chats" && You.me?.mail ? (You.me.mail > 9 ? "9+" : You.me.mail) : "" })), x.name) : ""; };
// your own slip, along the bottom, for as long as there is something on it
function bar() { const e = $("#mine"), h = board && (inside ? inside[0] === "match" : at !== "climb") ? Mine.barHTML(board) : ""; e.hidden = !h; if (h && e.innerHTML !== h) e.innerHTML = h; document.body.classList.toggle("has-slip", !!h); const g = $("#getbar"), l = !h && board && !inside ? Nudge.line(old) : ""; g.hidden = !l; if (g.innerHTML !== l) g.innerHTML = l; document.body.classList.toggle("has-get", !!l); }
function badge() { const y = $("#you"), me = You.me; y.className = me ? "round" : inApp ? "pill" : "pill ring"; if (!inApp) $("#getapp").className = "pill"; y.innerHTML = me ? face(me.name) : `${icon.you}Join`; y.dataset.name = me ? me.name : ""; y.setAttribute("aria-label", me ? `Your profile${me.unread ? `, ${me.unread} new` : ""}` : "Join: your profile and settings"); y.toggleAttribute("data-new", !!me?.unread); places(); hush(); }
const hush = () => { const e = $("#sound"), on = Sound.any(); e.innerHTML = icon[on ? "sound" : "mute"]; e.setAttribute("aria-pressed", on); e.setAttribute("aria-label", on ? "Turn the sound off" : "Turn the sound on"); };

// numbers roll from what they were to what they are
const rolled = {};
function roll() { const n = $("#total"); if (!n) return; const k = at + ("whole" in n.dataset), whole = "whole" in n.dataset; n.format = whole ? { maximumFractionDigits: 0 } : { minimumFractionDigits: 2, maximumFractionDigits: 2 }; n.locales = "en-NG"; if (n.animated != null) n.animated = !calm; const to = +n.dataset.value, was = rolled[k]; if (was && was !== to) { n.update(was); requestAnimationFrame(() => n.isConnected && n.update(to)); } else n.update(to); rolled[k] = to; }
// a badge that won't load: the one for light screens, then the club's first letter
document.addEventListener("error", (e) => { const i = e.target; if (i.matches?.("img[data-face]")) { const x = document.createElement("template"); x.innerHTML = dots(i.dataset.face, i.className.replace("face", "").trim()); i.replaceWith(x.content); return; } if (!i.matches?.("img.crest")) return; if (i.src.includes("500-dark")) i.src = i.src.replace("500-dark", "500"); else { const x = document.createElement("i"); x.className = `${i.className} none`; x.textContent = i.dataset.initial; i.replaceWith(x); } }, true);

/* ---------- the address: #/today, #/match/id/bet, #/s/slip, #/u/name, #/you ---------- */
const key = () => (inside ? inside.join("/") : at);
let lastKey = "today", landed_ = 0;                                        // landed_: the page has arrived, so what is drawn again doesn't arrive twice
function route(first) {
  if (!board) return; if (first !== true) spots[lastKey] = scrollY; if (sheet.open) shut();
  const [, a = "today", b, c] = location.hash.split("/").map((x) => { try { return decodeURIComponent(x); } catch { return x; } }), from = inside; inside = null;
  if (a === "climb" && b) Climb.show(b); if (a === "u" && String(b).toLowerCase() === "nod") return location.replace("#/chat/nod");
  if (a === "slip") { if (tailorDoes.open(board, b, c || "")) at = "tailor"; }
  else if (a === "match" || (PAGES[a] && (["you", "circle", "calls", "saved", "move", "live"].includes(a) || b))) { inside = [a, b, c].filter((x) => x != null); if (/^(chat|group|with|about|saved|join)$/.test(a)) at = "chats"; } else at = SCREENS.some((s) => s.id === a) ? a : "today";
  const p = PLACES[place()]; if (!inside) { if (p.has) last[p.id] = at; if (news().includes(p.id)) store.set("marks", news().filter((k) => k !== p.id)); }
  lastKey = key(); const y = tapped ? 0 : spots[lastKey] || 0, go = () => { draw(); scrollTo(0, y); }, flat = !!inside === !!from; tapped = false;
  if (flat && first !== true) { go(); main.classList.remove("enter"); void main.offsetWidth; main.classList.add("enter"); clearTimeout(landed_); landed_ = setTimeout(() => main.classList.remove("enter"), 700); }
  else if (document.startViewTransition && !calm && first !== true) { document.documentElement.dataset.way = inside ? "in" : "out"; document.startViewTransition(go).ready.catch(() => { /* a quicker tap than the slide */ }); } else go();
  Island.about(location.hash); fill(); visited(inside ? { about: "group", join: "group", with: "chat", saved: "chat" }[inside[0]] || inside[0] : { chats: "chat", best: "people" }[at] || at);
}
// a page about people asks the server, and is drawn again with what it said
function fill() { const k = key(); if (inside?.[0] === "match") { open_.reset(); beside(board?.picks.find((x) => x.id === inside[1])).then(() => { if (key() === k) draw(true); }); Folk.newest().then(() => { if (key() === k) draw(true); }); return; } (inside ? page() : screen())?.load?.(inside?.[1]).then(() => { if (key() === k) draw(true); }).catch((e) => { if (e.status !== 401 && key() === k) toast(e.message); }); }

/* ---------- the sheet ---------- */
function open(html, cls = "") { sheet.className = `sheet ${cls}`; sheet.innerHTML = html; if (!sheet.open) sheet.showModal(); sheet.scrollTop = 0; const f = $("input:not(.hide):not([type=checkbox]):not([type=search])", sheet) || $(".btn:not(:disabled)", sheet) || sheet; if (matchMedia("(hover: hover)").matches || f.tagName !== "INPUT") f.focus({ preventScroll: true }); else sheet.focus(); }
const shut = () => sheet.close();
sheet.addEventListener("click", (e) => { if (e.target !== sheet) return; const r = sheet.getBoundingClientRect(); if (e.clientY < r.top || e.clientY > r.bottom || e.clientX < r.left || e.clientX > r.right) sheet.close(); });
sheet.addEventListener("close", () => { if (!sheet.open) { You.dropped(); sheet.innerHTML = ""; } });
const getApp = () => open(Nudge.appHTML(install), "phone"); addEventListener("appinstalled", () => { beat("file"); Nudge.got(); install = null; if (sheet.open) shut(); draw(true); });
// asks something only if nothing else is being asked
const ask = (html, cls) => { if (!html || sheet.open || tour.open) return; open(html, cls); sheet.focus({ preventScroll: true }); };

// a sheet follows the finger down, and goes when it has gone far or fast enough
{ let y0 = 0, t0 = 0, on = false, d = 0;
  sheet.addEventListener("touchstart", (e) => { on = sheet.scrollTop <= 0 && !e.target.closest("input, textarea") && innerWidth < 481; y0 = e.touches[0].clientY; t0 = Date.now(); d = 0; }, { passive: true });
  sheet.addEventListener("touchmove", (e) => { if (!on) return; d = e.touches[0].clientY - y0; if (d < 0 || sheet.scrollTop > 0) { d = 0; if (d <= 0) sheet.style.translate = ""; return; } sheet.style.translate = `0 ${d}px`; }, { passive: true });
  const end = () => { if (!on) return; on = false; if (d > 120 || (d > 40 && d / (Date.now() - t0) > .5)) { sheet.style.transition = "translate .16s ease-in"; sheet.style.translate = "0 100%"; setTimeout(() => { sheet.close(); sheet.style.transition = sheet.style.translate = ""; }, calm ? 0 : 150); } else { sheet.style.transition = "translate .2s"; sheet.style.translate = ""; setTimeout(() => { sheet.style.transition = ""; }, 200); } };
  sheet.addEventListener("touchend", end); sheet.addEventListener("touchcancel", end); }

/* ---------- touch ---------- */
// pulled down from the very top: the planet comes along, and past the line it goes round while everything is read again. Not in a conversation, where up is older messages
{ let x0 = 0, y0 = 0, on = false, d = 0; const e = $("#pull"), LINE = 72, set = (v) => { d = v; e.style.setProperty("--d", v.toFixed(1)); e.classList.toggle("far", v >= LINE); };
  addEventListener("touchstart", (v) => { on = v.touches.length === 1 && scrollY <= 0 && !asking_ && !document.querySelector("dialog[open]") && !document.body.classList.contains("chatting") && !v.target.closest("input, textarea, .crop, #island, #year, nav"); x0 = v.touches[0].clientX; y0 = v.touches[0].clientY; e.classList.remove("back"); }, { passive: true });
  addEventListener("touchmove", (v) => { if (!on) return; const y = v.touches[0].clientY - y0, x = Math.abs(v.touches[0].clientX - x0); if (!d && (y < 0 || x > Math.max(10, y))) { on = false; return; } const was = d; if (y > 8 || d) set(Math.max(0, Math.min(110, (y - 8) * .55))); if (was < LINE && d >= LINE) buzz(); }, { passive: true });
  const end = () => { if (!on) return; on = false; e.classList.add("back"); if (d >= LINE) { set(56); Sound.play("move", 2); fresh(); } else set(0); d = 0; }; addEventListener("touchend", end); addEventListener("touchcancel", end); }
// from side to side: the next page of the same place. Not where something else is already moving that way
{ let x0 = 0, y0 = 0, on = false; const HELD = ".mail__, .rings, .chips, .plans, .mounts, .sports, .rail, .cast, .climbs, .crop, input, textarea, canvas, #said, .n5";
  main.addEventListener("touchstart", (e) => { on = !inside && e.touches.length === 1 && !e.target.closest(HELD); x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; }, { passive: true });
  main.addEventListener("touchend", (e) => { if (!on) return; on = false; const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0; if (Math.abs(dx) < 70 || Math.abs(dx) < 2.2 * Math.abs(dy)) return; const l = [...document.querySelectorAll(".orbit_ a, .orbit_ button")], i = l.findIndex((x) => x.matches("[aria-current], [aria-pressed=true]")), to = l[i + (dx < 0 ? 1 : -1)]; if (to) { tapped = true; to.click(); } }, { passive: true }); }
// a pick held down, anywhere: what can be done with it
{ let t = 0, went = false; const off = () => clearTimeout(t), pickOf = (e) => e.target.closest?.("a.line[href^='#/match/'], a.hero[href^='#/match/']");
  const about = (a) => { const [, , id, bet] = a.getAttribute("href").split("/").map(decodeURIComponent), p = board?.picks.find((x) => x.id === id), l = p && leg(p, bet); if (!l) return; went = true; buzz(); const s = stand(p, bet), row = (i, n, does, more = "") => `<li><button class="row" data-do="${does}" data-id="${esc(id)}" data-bet="${esc(bet)}" ${more}>${icon[i]}<b class="grow">${n}</b></button></li>`; open(`<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><h1>${esc(l.say)}</h1><p class="quiet">${esc(l.home)} v ${esc(l.away)}, ${l.odds.toFixed(2)}</p><ul class="panel rows">${row("send", "Ask a friend about it", "ask-pick")}${row("share", "Send it outside Nod", "share-pick")}${s.tone === "wait" && !s.on && !s.over ? row("plus", "Add to my slip", "add-shut") : ""}<li><a class="row" href="${esc(a.getAttribute("href"))}">${icon.eye}<b class="grow">Open the match</b></a></li></ul>`); };
  document.addEventListener("pointerdown", (e) => { off(); went = false; const a = pickOf(e); if (a && e.isPrimary && !e.button) t = setTimeout(() => about(a), 460); }); for (const k of ["pointerup", "pointercancel", "scroll"]) addEventListener(k, off, { passive: true, capture: true });
  document.addEventListener("pointermove", (e) => { if (Math.abs(e.movementX) + Math.abs(e.movementY) > 6) off(); }, { passive: true }); document.addEventListener("contextmenu", (e) => { const a = pickOf(e); if (!a) return; e.preventDefault(); off(); if (!went) about(a); }); document.addEventListener("click", (e) => { if (went && pickOf(e)) { e.preventDefault(); e.stopImmediatePropagation(); } went = false; }, true); }
// only what changed is drawn again, and buttons stay the same buttons: one replaced under a finger loses the tap
const put = (e, html) => { if (e && e.innerHTML !== html) { const x = document.createElement("template"); x.innerHTML = html; if (e.innerHTML !== x.innerHTML) e.innerHTML = html; } }, press = (sel, on) => document.querySelectorAll(sel).forEach((b) => b.setAttribute("aria-pressed", on(b)));
const recut = (full) => { put($("#cut"), sews().html(board)); put($("#fine"), sews().fineHTML()); roll(); press("[data-odds]", (b) => +b.dataset.odds === sews().value()); press("[data-do=kind]", (b) => (b.dataset.v === "mix" ? sorts.all() : sorts.has(b.dataset.v))); if (full) $("#odds").value = sews().value() || ""; orb?.nod(); const e = $(".bang_"); if (e) { e.classList.remove("on"); void e.offsetWidth; e.classList.toggle("on", sews().has()); } drawn = ""; };
const plan = (from) => { put($("#c-plans"), Climb.plansHTML()); put($("#climb-out"), Climb.outHTML()); put($("#climb-rest"), Climb.restHTML()); const n = Climb.climbDoes.steps(), [less, more] = $("#c-steps").querySelectorAll("button"); $("#c-steps output").textContent = n || "–"; less.disabled = n <= 1; more.disabled = n >= Climb.MOST; press("[data-do=climb-odds]", (b) => +b.dataset.v === Climb.climbDoes.each()); for (const id of ["c-stake", "c-odds", "c-goal"]) if (id !== from) $(`#${id}`).value = Climb.climbDoes.shown(id); roll(); drawn = ""; };
const step_ = (k, v) => { Climb.hand.turn(board, k, v); draw(true); again(`[data-do=step-${k}][data-v="${v}"]`); };
const again = (sel) => $(sel)?.focus({ preventScroll: true });
const chosen = (d) => (d.climb ? Climb.climbDoes.now(board) : d.of ? ofDay(board, d.of) : d.mine ? Mine.slip(board) : d.key ? slips.get().find((s) => slipKey(s) === d.key) : d.id ? You.slipAt(d.id) : sews().has() ? sews().slip(board) : null);
const heard = () => { for (const e of document.querySelectorAll(".sounds")) { const x = document.createElement("template"); x.innerHTML = You.soundHTML(); e.innerHTML = x.content.firstElementChild.innerHTML; } drawn = ""; };
addEventListener("tune", () => { heard(); if (document.querySelector("#sheet[open] .sounds")) setTimeout(() => Sound.ready(), 1500); });
const DO = {
  ...You.DOES, ...Rope.DOES, ...Calls.DOES, ...Move.DOES, shut, shelf(t) { open_.group(t.dataset.v); draw(true); again(`[data-do=shelf][data-v="${t.dataset.v}"]`); }, "shelf-more"() { open_.more(); draw(true); }, word() { const e = $(".word_ span"); remark(true); drawn = ""; if (e) { e.textContent = remark(); e.classList.remove("in_"); void e.offsetWidth; e.classList.add("in_"); } }, sound() { open(`<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><h1>Sound</h1>${You.soundHTML()}`); Sound.ready(); }, skip() { Sound.next().then(hush); }, love() { Sound.love(); again("[data-do=love]"); }, mood(t) { Sound.mood(t.dataset.v).then(hush); heard(); for (const e of document.querySelectorAll(".tune_ small")) e.textContent = "Another one is coming"; again(`[data-do=mood][data-v=${t.dataset.v}]`); }, get: getApp, "new-app"() { location.hash = "#/move"; }, install() { install?.prompt(); install = null; shut(); },
  send(t) { const s = chosen(t.dataset); if (s) You.send(s); }, share(t) { const s = chosen(t.dataset); if (!s) return; if (t.dataset.mine) { keepSlip(s); Mine.clear(); shut(); draw(true); } else if (!t.dataset.key && !t.dataset.id) { sews().keep(board); recut(); } You.shareSlip(s); }, forget(t) { You.forget(t.dataset.key); },
  kind(t) { if (/^(tailor|boom)$/.test(at)) { sews().kind(board, t.dataset.v); recut(); } else { sorts.flip(t.dataset.v); Climb.hand.loose(); draw(true); } again(`[data-do=kind][data-v=${t.dataset.v}]`); },
  "add-shut"(t) { shut(); DO.add(t); }, add(t) { const w = Mine.tap(board, t.dataset.id, t.dataset.bet); if (w) toast(w); draw(true); }, "my-slip"() { open(Mine.sheetHTML(board), "own"); }, "mine-off"(t) { Mine.off(t.dataset.id); draw(true); open(Mine.sheetHTML(board), "own"); }, "mine-clear"() { Mine.clear(); shut(); draw(true); },
  "mine-save"() { const s = Mine.slip(board); if (!s) return; if (keepSlip(s)) { Mine.clear(); toast("Saved. Nod is following it.", ["See it", () => { choose.tab("mine"); location.hash = "#/history"; }]); } shut(); draw(true); },
  year() { Year.show(() => You.me?.name, undefined, calm); }, wish() { Year.wish(); },
  guide() { if (sheet.open) shut(); guide(tour, () => { location.hash = "#/today"; }); }, "guide-next"() { step(1); }, "guide-back"() { step(-1); }, "guide-end"() { tour.close(); }, "guide-alerts"() { tour.close(); turnOn(); },
  "fine-legs"(t) { sews().fine(board, "legs", +t.dataset.v); recut(true); again(`[data-do=fine-legs][data-v="${t.dataset.v}"]`); }, "fine-each"(t) { sews().fine(board, "each", +t.dataset.v); recut(true); again(`[data-do=fine-each][data-v="${t.dataset.v}"]`); },
  "quick-slip"(t) { tailorDoes.odds(board, +t.dataset.v); last.build = "tailor"; tapped = true; location.hash = "#/tailor"; },
  jump(t) { const e = document.getElementById(t.dataset.v); if (e) scrollTo({ top: e.getBoundingClientRect().top + scrollY - 118, behavior: smooth }); }, "climb-plan"(t) { Climb.climbDoes.plan(t.dataset.v); plan(); again(`[data-do=climb-plan][data-v="${t.dataset.v}"]`); if (!Climb.climbDoes.shown("c-stake")) $("#c-stake")?.focus({ preventScroll: true }); }, "tip-off"(t) { Nudge.rest(t.dataset.k); draw(true); }, "guide-join"() { tour.close(); You.DOES["ask-join"](); },
  "climb-odds"(t) { Climb.climbDoes.odds(+t.dataset.v); plan(); again(`#c-quick [data-v="${t.dataset.v}"]`); }, "climb-more"() { Climb.climbDoes.step(1); plan(); again("[data-do=climb-more]"); }, "climb-less"() { Climb.climbDoes.step(-1); plan(); again("[data-do=climb-less]"); },
  "climb-show"(t) { Climb.show(t.dataset.v); draw(true); again(`[data-do=climb-show][data-v="${t.dataset.v}"]`); }, "climb-start"() { Climb.climbDoes.start(); draw(); scrollTo(0, 0); }, "climb-another"() { Climb.climbDoes.another(board); draw(true); }, "climb-stake"() { Climb.climbDoes.stake(board); draw(true); scrollTo({ top: 0, behavior: smooth }); watch(); }, "climb-undo"() { const sid = Climb.current()?.rungs.at(-1)?.sid; if (sid) unfollow(sid); Climb.climbDoes.undo(); draw(true); }, "climb-ask-leave"() { open(`<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><h1>Leave this climb?</h1><p class="quiet">The others climb on. You can come back by their link.</p><button class="btn" data-do="climb-leave">Leave</button>`); },
  "climb-stop"() { open(`<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><h1>Stop climbing?</h1><p class="quiet">You keep what you have, and this climb goes to your earlier ones.${Climb.current()?.shared ? " It stops for everybody on it." : ""}</p><button class="btn" data-do="climb-stop-now">Stop here</button>`); }, "climb-stop-now"() { Climb.climbDoes.stop(); shut(); draw(true); scrollTo(0, 0); toast("Well stopped"); }, "climb-end"() { Climb.climbDoes.stop(); draw(); scrollTo(0, 0); }, "climb-close"() { Climb.climbDoes.close(board); draw(); scrollTo(0, 0); },
  // the step's slip, the way you want it: how many matches, what each pays, the odds; a match off, on, or its other picks
  "step-legs"(t) { step_("legs", +t.dataset.v); }, "step-each"(t) { step_("each", +t.dataset.v); }, "step-odds"(t) { step_("odds", +t.dataset.v); }, "step-min"(t) { Climb.hand.min(+t.dataset.v); draw(true); again(`[data-do=step-min][data-v="${t.dataset.v}"]`); }, "step-more"() { Climb.hand.more(); draw(true); },
  "step-add"(t) { const w = Climb.hand.add(board, t.dataset.id, t.dataset.bet); if (w) toast(w); draw(true); }, "step-off"(t) { Climb.hand.off(board, t.dataset.id); draw(true); }, "step-swap"(t) { if (!Climb.hand.swap(board, t.dataset.id)) toast("Nod has no other pick for that match"); draw(true); again(`[data-do=step-swap][data-id="${t.dataset.id}"]`); }, "step-mine"() { Climb.hand.take(board); draw(true); }, "step-nod"() { Climb.hand.back(); draw(true); },
  ticket(t) { const s = chosen(t.dataset); if (!s?.legs.length) return; if (t.dataset.climb) Climb.hand.hold(board); ticket(s, open); },
  fresh, "climb-gone"(t) { Climb.climbDoes.gone(t.dataset.v, () => draw(true)); }, "climb-share"() { const s = Climb.climbDoes.slip(); if (s) You.shareSlip(s); },
};
// what is under the finger has a small sound of its own
const GOOD = /^(mine-save|keep-this|climb-start|climb-stake|send-now|attach-slip|enter|climb-yes|climb-come|call)$/;
document.addEventListener("click", (e) => {
  const t = e.target.closest("a[href^='#'],button,summary,input[type=checkbox],select"); if (!t || t.disabled) return; const d = t.dataset;
  if (d.do === "sound") return; if (t.dataset.place) Sound.play("move", +d.place); else if ("back" in d || d.do === "shut") Sound.play("back"); else if (t.type === "checkbox" || d.do === "add" || d.do === "kind") Sound.play((t.type === "checkbox" ? t.checked : t.getAttribute("aria-pressed") !== "true") ? "on" : "off"); else if ("keep" in d || GOOD.test(d.do)) Sound.play("good"); else if (t.tagName === "A" && !t.closest(".orbit_")) Sound.play("open"); else if (!t.closest(".compose")) Sound.play("tap");
}, true);
// a tap on a button while a number is still being typed: the number is finished only once the tap has landed, or the page would move from under the finger
const half = () => { const f = document.activeElement; return f && /^(odds|c-stake|c-odds|c-goal)$/.test(f.id) ? f : null; };
document.addEventListener("mousedown", (e) => { if (half() && e.target.closest("button")) e.preventDefault(); });
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-do],[data-back],[data-again],[data-odds],[data-keep],[data-tab],[data-which],[data-sport],canvas,nav a"); if (!t || t.disabled) return;
  if (t.matches("button")) half()?.blur();
  const d = t.dataset;
  if (d.do) { buzz(); DO[d.do]?.(t); }
  else if (t.matches("nav a[aria-current]")) { e.preventDefault(); scrollTo({ top: 0, behavior: smooth }); }
  else if ("back" in d) { if (came) history.back(); else location.replace("#/" + at); }
  else if ("again" in d) load();
  else if ("odds" in d) { buzz(); sews().odds(board, +d.odds); recut(true); again(`[data-odds="${d.odds}"]`); }
  else if ("keep" in d) { buzz(); sews().keep(board); recut(); }
  else if ("tab" in d) { choose.tab(d.tab); draw(true); again(`[data-tab=${d.tab}]`); }
  else if ("sport" in d) { buzz(); choose.sport(d.sport); const x = $(".sports").scrollLeft; draw(); $(".sports").scrollLeft = x; again(`[data-sport=${d.sport}]`); $(`[data-sport=${d.sport}]`)?.scrollIntoView({ inline: "center", block: "nearest", behavior: smooth }); }
  else if ("which" in d) { choose.which(d.which); draw(true); again(`[data-which=${d.which}]`); }
  else if (t.matches("canvas")) orb?.nod();
});
let typing = 0; const slow = (f, ms = 180) => { clearTimeout(typing); typing = setTimeout(f, ms); };
document.addEventListener("input", ({ target: t }) => {
  if (t.id === "zoom") return You.zoom(+t.value); if (t.id === "odds") slow(() => { if (sews().odds(board, t.value)) recut(); });
  else if (/^c-(stake|odds|goal)$/.test(t.id)) slow(() => { if (!Climb.climbDoes.type(t.id, t.value)) plan(t.id); }, 250);
  else if (t.id === "seek") slow(() => { choose.seek(t.value); const x = document.createElement("template"); x.innerHTML = screen().draw(board, results); $("#found").replaceChildren(...x.content.querySelector("#found").childNodes); drawn = ""; }, 120);
  else if (t.id === "to") You.look(t.value, t.id); else if (t.id === "who") Folk.look(t.value, board);
});
document.addEventListener("focusin", (e) => { if (/^(odds|c-stake|c-odds|c-goal)$/.test(e.target.id)) e.target.select(); });
document.addEventListener("focusout", ({ target: t }) => {
  if (t.id === "odds") { clearTimeout(typing); if (!t.value.trim()) { if (sews().value()) recut(true); return; } if (!sews().odds(board, t.value)) toast("1.30 or more"); recut(true); }
  else if (/^c-(stake|odds|goal)$/.test(t.id) && t.isConnected && $("#climb-out")) { clearTimeout(typing); if (t.value.trim()) { const w = Climb.climbDoes.type(t.id, t.value); if (w) toast(w); } plan(); }
});
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && /^(odds|seek|to|who|c-)/.test(e.target.id || "")) e.target.blur(); if (e.key === "Escape" && inside && !sheet.open && !tour.open && !busy()) $("#back").click(); });
document.addEventListener("change", ({ target: t }) => { if ("league" in t.dataset) { choose.league(t.value); draw(); again("[data-league]"); } else if (t.dataset.alert) You.alert(t.dataset.alert, t.checked); else if (t.dataset.to) You.pick(t.dataset.to, t.checked); else if (t.dataset.hush) Group.hush(t.dataset.hush, t.checked); else if (t.id === "shy") You.setShy(t.checked); else if (t.id === "shoot" || t.id === "wall") Chat.picked(t.id, t.files[0]); else if (t.id === "gphoto") Group.choose(t.dataset.id, t.files[0]); else if (t.id === "shown") You.setShown(t.checked); else if (t.id === "dms") You.setDms(t.checked); else if (t.id === "c-safe") { Climb.climbDoes.safe(t.checked); plan(); } else if (t.dataset.sound) { Sound.set({ [t.dataset.sound]: t.checked }).then(hush); heard(); } else if (t.id === "photo") You.photo(t.files[0]); });
document.addEventListener("submit", (e) => { e.preventDefault(); if (e.target.dataset.form === "write") Chat.write(e.target); else if (/^(shot|nick|poll)$/.test(e.target.dataset.form)) Chat.submit(e.target); else if (/^(new-group|rename|bring|code|g-about)$/.test(e.target.dataset.form)) Group.submit(e.target); else if (e.target.dataset.form) You.submit(e.target); });
document.addEventListener("toggle", (e) => { if (e.target.dataset?.key && e.target.matches("details")) { choose.fold(e.target.dataset.key, e.target.open); drawn = ""; } }, true);

document.addEventListener("click", (e) => { if (!e.target.closest("a[download]:not([href^=blob])")) return; beat("file"); Nudge.got(); if (phoneOS === "android" && key() !== "move") setTimeout(() => open(Nudge.steps(), "phone"), 400); });
Climb.rope.me = () => You.me?.name; BASE.find((s) => s.id === "climb").load = () => Rope.load(); Rope.join({ draw: () => draw(true), here: () => key(), shut, badge, ask });
You.join({ site: !inApp, draw: () => draw(true), load() { fill(); Rope.load().then(() => draw(true)).catch(() => {}); }, badge, sheet: open, ask, shut, welcome: () => setTimeout(() => ask(Nudge.welcome(install), "phone"), 900), board: () => board, here: () => key(), part(sel, html) { const e = $(sel); if (e) { e.innerHTML = html; drawn = ""; } } });
let came = false; addEventListener("hashchange", () => { came = true; route(); });
// the alerts on the phone that have been seen leave it: on opening Nod, on coming back to it, and after reading a conversation
const swept = () => setTimeout(sweep, 2000); swept(); addEventListener("hashchange", () => { if (/^#\/(chat|group)\//.test(location.hash)) swept(); }); document.addEventListener("visibilitychange", () => { if (!document.hidden) swept(); });
document.addEventListener("click", (e) => { if (e.target.closest("a[href^='#']")) tapped = true; }, true);      // forward by a tap starts at the top; back returns to where you were
addEventListener("look", () => { drawn = ""; draw(true); });
addEventListener("scroll", () => document.body.classList.toggle("moved", scrollY > 8), { passive: true });
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
document.addEventListener("visibilitychange", () => { if (document.hidden) return; opened(inApp); if (Phone.app) Phone.look(); if (Year.due() && at === "today" && !sheet.open && !tour.open && !inside) Year.show(() => You.me?.name, undefined, calm); if (Date.now() - seen > 60e3) load(true); else watch(); });
setInterval(() => { if (!document.hidden && board) load(true); }, 5 * 60e3);
if ("serviceWorker" in navigator) {
  // a new version arrived in the background: it is put on while nobody is looking, or at once if this was only just opened and nothing has been touched
  let touched = false, ready = false; const had = !!navigator.serviceWorker.controller, born = Date.now(), typing_ = () => [...document.querySelectorAll("textarea, #sheet input")].some((x) => x.value && x.type !== "checkbox" && x.type !== "range"); addEventListener("pointerdown", () => { touched = true; }, { once: true, capture: true });
  navigator.serviceWorker.addEventListener("controllerchange", () => { if (!had) return; ready = true; if (!touched && Date.now() - born < 8e3) location.reload(); }); document.addEventListener("visibilitychange", () => { if (document.hidden && ready && !typing_()) location.reload(); });
  let looked = Date.now(); navigator.serviceWorker.register("/sw.js").then((r) => { renew = async () => { if (!ready) { await r?.update().catch(() => {}); for (let i = 0; i < 20 && (r?.installing || r?.waiting) && !ready; i++) await new Promise((f) => setTimeout(f, 100)); } return had && ready && !typing_(); }; document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - looked > 18e5) { looked = Date.now(); r.update().catch(() => {}); } }); }).catch(() => {});
  // an alert while Nod is open, or a tap on one
  navigator.serviceWorker.addEventListener("message", ({ data: d }) => { if (d.go) location.hash = new URL(d.go).hash || "#/today"; else if (d.alert) alerted(d.alert); });
}
// an alert while Nod is open in front of you. In the conversation it is about, there is nothing to say
function alerted(a) { const h = new URL(a.url, location.origin).hash; if (h === location.hash && /^#\/(chat|group)\//.test(h)) return; if (a.from) peek(true); else Island.drop({ ...a, key: `${a.title}${a.body}`, url: h || "#/today" }); load(true); }
// the app for Android: its back button, a tap on an alert, an alert that came in
const phoned = { back() { if (sheet.open) return shut(), true; if (tour.open) return tour.close(), true; if (inside) return $("#back").click(), true; if (at !== "today") return location.hash = "#/today", true; return false; }, go(x) { location.hash = String(x).replace(/^#/, "") || "/today"; }, alert: alerted };
/* ---------- what happens while Nod is open, and what happened since you were last here ---------- */
// who wrote, looked up now and then while somebody is here. A message that hasn't been shown yet drops from the top.
let last_ = Date.now(), peeking = false; for (const e of ["pointerdown", "keydown", "scroll"]) addEventListener(e, () => { last_ = Date.now(); }, { passive: true });
async function peek(now) {
  if (peeking || !You.me || document.hidden || (!now && Date.now() - last_ > 6e5)) return; peeking = true;
  try {
    const r = await You.api("peek"), x = r.new; if (!You.me) return; if (r.mail !== You.me.mail || r.unread !== You.me.unread) { You.wear({ ...You.me, mail: r.mail, unread: r.unread }); Folk.stale(); if (key() === "chats") fill(); }
    if (r.pics > newestPic()) You.facesNow().then(() => { badge(); draw(true); });
    if (x && store.get("peeked", "") !== x.key) { store.set("peeked", x.key); const url = `#${x.url.split("#")[1]}`; if (location.hash !== url && key() !== "chats") { Island.drop({ ...x, url, ...(x.room ? {} : { to: x.from }) }); return true; } }
  } catch { /* next time */ } finally { peeking = false; }
}
Island.after(() => { Folk.stale(); if (key() === "chats") fill(); }); setInterval(peek, 2e4);
// opening Nod: the one thing most worth knowing, at most every three hours
async function hail() {
  if (await peek(true)) return; if (!board || sheet.open || tour.open || Date.now() - store.get("hailed", 0) < 3 * 36e5 || inside) return; store.set("hailed", Date.now());
  const six = daily(board).six.map(({ p, c }) => ({ p, c, s: stand(p, c.bet, c.result) })), over_ = six.filter((x) => x.s.over && x.s.tone !== "off"), won = over_.filter((x) => x.s.tone === "good").length, next = six.find((x) => x.s.tone === "wait" && !x.s.on), min = next ? Math.round((Date.parse(next.p.kickoff) - Date.now()) / 6e4) : 0, mine = You.me?.unread && You.me.last;
  const say = mine ? { title: mine, body: "See everything that happened under You.", url: "#/you" } : over_.length ? { title: `The Six: ${won} of ${over_.length} landed${over_.length < six.length ? " so far" : ""}`, body: over_.length < six.length ? `${six.length - over_.length} still to come.` : "All finished. New ones at midnight.", url: "#/today", icon: "today" } : next && min > 0 && min < 120 ? { title: `First of The Six in ${min} min`, body: brief(next.p, next.c.say), url: `#/match/${next.p.id}/${next.c.bet}`, icon: "today" } : board.picks.length ? { title: "Today's picks are in", body: `${board.picks.length} matches, one pick for each.`, url: "#/card", icon: "card" } : null;
  if (say) Island.drop({ ...say, key: `hail${Date.now()}` });
}
// the globe shows what can be typed into it, until something is
const SHOW = ["2.5", "7.5", "15", "40", "120"]; let nth = 0, letters = 0;
setInterval(() => { const e = /^(tailor|boom)$/.test(at) && !inside && !document.hidden && !calm && $("#odds"); if (!e || e.value || e === document.activeElement) { if (e) e.placeholder = "0.00"; return; } const w = SHOW[nth % SHOW.length]; letters++; if (letters > w.length + 7) { letters = 0; nth++; } e.placeholder = w.slice(0, Math.max(1, Math.min(w.length, letters))); }, 190);
// a quiet moment: most of a minute with Nod, on a page that is only being read, and no finger on the screen
let used = 0, moved = 0; for (const e of ["pointerdown", "scroll", "keydown"]) addEventListener(e, () => { moved = Date.now(); }, { passive: true });
setInterval(() => {
  if (document.hidden || !board) return; used += 5; if (used < 40 || Date.now() - moved < 2500 || sheet.open || tour.open || inside || !["today", "card", "history"].includes(at) || !$("#mine").hidden || busy()) return;
  ask(...(Nudge.next(install) || []));
}, 5e3);
Climb.climbDoes.staked = async (r, id) => { beat("climb"); You.climbing(r).then((sid) => { if (sid) Climb.book.change(id, (x) => { x.rungs.at(-1).sid = sid; }); }); if (worth()) setTimeout(() => ask(question()), 350); };
tour.addEventListener("close", () => { store.set("guided", 1); tour.innerHTML = ""; over(); });

const g = $("#getapp"); if (old) { g.textContent = "New app"; g.dataset.do = "new-app"; g.className = "pill"; } else if (inApp) { g.innerHTML = icon.share; g.dataset.do = "share-nod"; g.setAttribute("aria-label", "Share Nod"); } else { g.innerHTML = `${icon.get}Get app`; g.dataset.do = "get"; } g.hidden = false; $("#sound").hidden = false; $("#fresh").innerHTML = $("#pull").innerHTML = icon.swap; $("#fresh").hidden = false; $("#sound").dataset.do = "sound"; Sound.begin(() => setTimeout(() => toast("Quiet music is on", ["Change it", () => DO.sound()]), 1500)); $("#back").innerHTML = icon.back; badge();
// a link someone sent: nodpicks.pages.dev/s/…, /u/… or, to a group, /g/…
const linked = location.pathname.match(/^\/([sugc])\/([A-Za-z0-9_]+)$/); if (linked) history.replaceState(null, "", `/#/${linked[1] === "g" ? "join" : linked[1]}/${linked[2]}`);
opened(inApp);
// the first thing seen on new year's day, while the picks load behind it. Not in the way of somebody who came for one slip or one message
const come = Year.due() && /^(#\/(today)?)?$/.test(location.hash) ? new Promise((r) => Year.show(() => You.me?.name, r, calm)) : null;
await Promise.race([Phone.begin(phoned).catch(() => {}), new Promise((r) => setTimeout(r, 1500))]); await load(); await come;
if (!store.get("guided", 0) && !/^#\/(s|u|c|slip|match|join|group)\//.test(location.hash)) { Nudge.known(); DO.guide(); } else if (store.get("guided", 0)) { setTimeout(() => { const new_ = store.get("arrived", 0) && could(); store.set("arrived", 0); const word = new_ ? "" : Move.word(old); word ? ask(word, "phone") : ask(new_ ? question() : Nudge.news()); places(); }, 1200); setTimeout(hail, 2200); }
if (window.look.fell) setTimeout(() => { toast("That look was too heavy for this phone. Back to Space"); oops(`The ${window.look.fell} look was too heavy, back to Space`, "look"); }, 1500);      // js/look.js
