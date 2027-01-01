// PEOPLE: everybody's slips, and who picks best. The chats are in chat.js. The server is functions/api/ and people/folk.js.
import { esc, icon, face, ago, badge, odds, plural, slipStand, stand, crest, toast, brief, names } from "./ui.js";
import { legsOf, legRows, slips, nothing } from "./screens.js";
import { api, me, need, follow, pitch, wear } from "./me.js";
import * as Chat from "./chat.js";

export const T = { tab: "latest", q: "", latest: null, feed: null, best: null, found: null, at: {}, hot: null, find: false };
export const app = { draw() {}, part() {}, sheet() {}, shut() {}, here: () => "" }; export const join = (x) => { Object.assign(app, x); Chat.join(x); };
export const forgetAll = () => { Object.assign(T, { latest: null, feed: null, best: null, found: null, at: {} }); Chat.forgetAll(); };

/* ---------- pieces ---------- */
export const rate = (p, big = "") => (p.rating ? `<span class="rate ${big}" role="img" aria-label="Rated ${p.rating.toFixed(1)} out of 10">${icon.star}${p.rating.toFixed(1)}</span>` : "");
export const record = (p) => (p.won + p.lost ? `${p.won} landed, ${p.lost} missed` : "No results yet");
export const person = (p) => `<li><a class="row" href="#/u/${esc(p.name)}">${face(p.name)}<span class="grow"><b>${esc(p.name)}${rate(p)}</b><small>${p.hidden ? "Private" : record(p)}</small></span></a>${me?.name === p.name ? "" : `<button class="round say_" data-do="message" data-name="${esc(p.name)}" aria-label="Message ${esc(p.name)}">${icon.chat}</button>${me ? follow(p) : ""}`}</li>`;
const nod = (s) => `<button class="nod" data-do="nod" data-sid="${esc(s.sid)}" aria-pressed="${!!s.nodded}" aria-label="${s.nodded ? "Take back your nod" : "Give it a nod"}, ${plural(s.nods || 0, "nod")} so far">${icon[s.nodded ? "nodOn" : "nod"]}${s.nods ? `<b>${s.nods}</b>` : ""}</button>`;
export const nodder = nod;
// a slip somebody made, drawn as a ticket: whose, what is on it and how each one stands; and on the stub what it pays and what you can do with it
export function card(b, s, who, fresh) {
  const legs = legsOf(b, s), t = slipStand(legs.map((x) => x.s)), own = me && s.by === me.name;
  return `<li class="ticket ${t.over ? t.tone : ""}"><a class="slip" href="#/s/${esc(s.sid)}"><span class="by">${who ? face(who) : badge(t)}<span><b${fresh ? ' class="fresh"' : ""}>${who ? esc(who) + (s.rated ? rate({ rating: s.rated }) : "") : plural(legs.length, "match", "matches")}</b><small>${who ? `${plural(legs.length, "match", "matches")}, ` : ""}${ago(s.made)}</small></span></span>${t.on || t.over ? `<span class="word_ ${t.tone}">${esc(t.word)}</span>` : ""}${legRows(legs, 3)}</a><div class="stub"><b class="pays ${t.over || t.on ? t.tone : ""}">${odds(s.odds)}</b><span class="does_">${who && !own && me?.name !== who ? `<button data-do="message" data-name="${esc(who)}" aria-label="Message ${esc(who)}">${icon.chat}</button>` : ""}${s.nods == null || own ? "" : nod(s)}</span></div></li>`;
}
// people with a slip today, each in a ring with a piece for every match on it: grey waits, yellow is on now, green has landed, red missed
const ring = (legs) => { const n = legs.length, gap = n > 1 ? 5 : 0, len = 100 / n - gap; return `<svg viewBox="0 0 64 64" aria-hidden="true">${legs.map((x, i) => `<circle class="${x.s.tone}" cx="32" cy="32" r="30" pathLength="100" stroke-dasharray="${len} ${100 - len}" stroke-dashoffset="${25 - i * (100 / n) - gap / 2}"/>`).join("")}</svg>`; };
function rings(b) {
  const seen = new Set(), l = (T.latest || []).filter((s) => s.day === b.day && !seen.has(s.by) && seen.add(s.by)).slice(0, 20), mine = slips.get().find((s) => s.day === b.day); if (!l.length && !me) return "";
  const own = mine?.sid ? `<a href="#/s/${esc(mine.sid)}">${`<span class="halo_">${ring(legsOf(b, mine))}${face(me?.name || "you")}</span>`}<small>You</small></a>` : `<a href="#/tailor"><span class="halo_ none">${face(me?.name || "you")}<i>${icon.plus}</i></span><small>Your slip</small></a>`;
  return `<div class="rings" role="group" aria-label="Slips today">${own}${l.map((s) => `<a href="#/s/${esc(s.sid)}" aria-label="${esc(s.by)}'s slip, ${odds(s.odds)}"><span class="halo_">${ring(legsOf(b, s))}${face(s.by)}</span><small>${esc(s.by)}</small></a>`).join("")}</div>`;
}
// on Today: whoever has a slip, and what several of them have on
export const around = (b) => { const r = rings(b); return (T.latest || []).some((s) => s.day === b.day) ? `<h2 class="head">On Nod today<a class="quiet" href="#/people">See all</a></h2>${r}${hot(b)}` : hot(b); };
// what several people have on today
export const onIt = (id) => [...new Set([...(T.latest || []), ...(T.feed || [])].filter((s) => s.by && s.legs.some((l) => l.id === id)).map((s) => s.by))];
export const hot = (b) => { const l = (T.hot || []).map((h) => ({ h, p: b.picks.find((p) => p.id === h.id) })).filter((x) => x.p && x.p.kickoff && stand(x.p).tone === "wait"); return l.length ? `<h2 class="head">On most slips</h2><ul class="panel rows">${l.map(({ h, p }) => `<li><a class="row" href="#/match/${esc(h.id)}/${esc(h.bet)}">${crest(p, "h", "big_")}<span class="grow"><b>${esc(brief(p, h.say))}</b><small>${esc(names(p).join(" v "))}</small></span><span class="crowd">${icon.people}${h.n}</span></a></li>`).join("")}</ul>` : ""; };
export const bone = (h) => `<div class="bone" style="height:${h}rem"></div>`, note = (t) => `<p class="quiet note">${t}</p>`;
const cards = (b, l, none) => (l ? (l.length ? `<ul class="cards">${l.map((s) => card(b, s, s.by)).join("")}</ul>` : none) : bone(9) + bone(9));
const folk = (l, none) => (l ? (l.length ? `<ul class="panel rows">${l.map(person).join("")}</ul>` : none) : bone(14));

/* ---------- the screens: everybody's slips, and who picks best. Messages, further down, is the third ---------- */
const WHO = [["latest", "Everyone"], ["feed", "People I follow"]];
const slipsOf = (b) => (T.q ? folk(T.found, note("Nobody has that name"))
  : T.tab === "feed" ? (me ? cards(b, T.feed, `<div class="nothing small"><h1>${me.follows ? "Quiet so far" : "Follow someone"}</h1><p>${me.follows ? "Their next slip shows up here, and you get an alert." : "Their slips show up here, and you get an alert when they save one."}</p></div>${me.follows ? "" : `<a class="btn quiet" href="#/best">See who picks best</a>`}`) : pitch())
  : cards(b, T.latest, `<div class="nothing small"><h1>Be the first</h1><p>Save a slip and it shows up here for everyone.</p></div><a class="btn" href="#/tailor">Make a slip</a>`));
const rated = () => (T.best || []).filter((p) => p.rating), podium = () => (rated().length > 2 ? `<div class="podium">${[1, 0, 2].map((i) => { const p = T.best[i]; return `<a href="#/u/${esc(p.name)}" class="p${i + 1}">${face(p.name)}<b>${esc(p.name)}</b><small>${p.won} of ${p.won + p.lost} landed</small><i>${p.rating.toFixed(1)}</i></a>`; }).join("")}</div>` : "");
const bestOf = () => (T.q ? folk(T.found, note("Nobody has that name")) : `<p class="quiet note">Out of 10, from finished slips. ${me?.toRate ? `${plural(me.toRate, "more finished slip")} and you get yours.` : ""} <button class="link in" data-do="rating">How it works</button></p>${podium()}${folk(T.best?.slice(rated().length > 2 ? 3 : 0), note("Nobody yet"))}`);
const seekBox = () => `<label class="search">${icon.find}<span class="hide">Find someone by name</span><input id="who" type="search" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Find someone by name" value="${esc(T.q)}"></label>`;
const list = (b) => (app.here() === "best" ? bestOf() : slipsOf(b));
const fetchList = async (k) => { if (k === "feed" && !me) return; if (T[k] && Date.now() - (T.at[k] || 0) < 2e4) return; T.at[k] = Date.now(); try { const r = await api(k); T[k] = r.slips || r.people; if (r.hot) T.hot = r.hot; } catch (e) { T.at[k] = 0; T[k] ||= []; throw e; } };
export const screen = { id: "people", name: "Feed", load: () => fetchList(T.tab),
  draw: (b) => `<div class="page thin">${rings(b)}<div class="chips" role="group" aria-label="Whose slips">${WHO.map(([k, n]) => `<button data-do="people-tab" data-v="${k}" aria-pressed="${k === T.tab}">${n}</button>`).join("")}<button class="seek_" data-do="seek-who" aria-expanded="${T.find || !!T.q}" aria-label="Find someone by name">${icon.find}</button></div>${T.find || T.q ? seekBox() : ""}<div id="folk">${slipsOf(b)}</div></div>` };
const best = { id: "best", name: "Top rated", load: () => fetchList("best"), draw: () => `<div class="page thin">${seekBox()}<div id="folk">${bestOf()}</div></div>` };
let asked = 0;
export async function look(q, b) {
  const n = ++asked; T.q = q.trim(); T.found = null; app.part("#folk", list(b)); if (!T.q) return;
  await new Promise((r) => setTimeout(r, 220)); if (n !== asked) return; try { const r = await api(`find?q=${encodeURIComponent(T.q)}`); if (n === asked) { T.found = r.people; app.part("#folk", list(b)); } } catch (e) { toast(e.message); }
}
// one change, everywhere it shows
export function changed(name, on) { for (const l of [T.best, T.found]) l?.forEach((p) => { if (p.name === name) { p.following = on; p.followers += on ? 1 : -1; } }); T.feed = null; T.at.feed = 0; }
export const stale = Chat.stale, newest = async () => { try { await fetchList("latest"); } catch { /* the day is there without it */ } };
export const without = () => { T.latest = T.feed = T.best = T.found = null; T.at = {}; Chat.stale(); };

export const PAGES = Chat.PAGES;
export const SCREENS = [screen, Chat.LIST, best];

/* ---------- what the buttons do ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`;
export const DOES = {
  ...Chat.DOES,
  "seek-who"() { T.find = !(T.find || T.q); if (!T.find) { T.q = ""; T.found = null; } app.draw(); if (T.find) document.getElementById("who")?.focus(); },
  "people-tab"(e) { T.tab = e.dataset.v; app.draw(true); screen.load().then(() => app.draw(true)).catch((x) => { app.draw(true); if (x.status !== 401) toast(x.message); }); },
  async nod(e) {
    const sid = e.dataset.sid, on = e.getAttribute("aria-pressed") !== "true"; if (!need(() => DOES.nod({ dataset: { sid }, getAttribute: () => "false" }))) return;
    const all = [...(T.latest || []), ...(T.feed || []), ...extra()].filter((s) => s.sid === sid), put = (y, n) => { for (const s of all) { s.nodded = y; s.nods = Math.max(0, n(s.nods || 0)); } app.draw(true); }; put(on, (n) => n + (on ? 1 : -1));
    try { const r = await api("nod", { sid, on }); put(on, () => r.nods); } catch (x) { put(!on, (n) => n + (on ? -1 : 1)); toast(x.message); }
  },
  rating() { app.sheet(`${shut}<h1>How ratings work</h1><p class="quiet">Everyone is marked out of 10, from slips they saved before kick-off.</p><ul class="why scale"><li><b>6.0</b><span>Your slips land as often as their odds say they should.</span></li><li><b>Up</b><span>You land more than the odds expected. A long shot that lands lifts you most.</span></li><li><b>Down</b><span>You land less. Missing a safe slip hurts more than missing a long shot.</span></li></ul><p class="fine">It starts after 3 finished slips. Removing a slip that has started doesn't take it out of the rating. A good rating is a record, not a promise.</p><button class="btn" data-do="shut">Got it</button>`); },
};
let extra = () => []; export const also = (f) => { extra = f; };              // slips other pages are showing
