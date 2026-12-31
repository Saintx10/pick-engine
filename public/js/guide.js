// THE TOUR: a walk through the real app, one lit spot at a time. Offered the first time Nod is opened, skipped with one tap at any moment, and there again under You.
import { icon, face, esc } from "./ui.js";
import { me } from "./me.js";
import { asked } from "./nudge.js";
import { play } from "./sound.js";
import * as Alerts from "./alerts.js";

// where to go, what to light up (the first of these that is there), the name of it, and what it does
const STOPS = [
  ["today", [".hero"], "One Fifty", "The surest slip near 1.50, made fresh every day. Green is landing, red is not."],
  ["today", [".head:has(.pips)", ".list"], "The Six", "The six best picks of the day. The dots fill in as each one ends."],
  ["today", ["button.add"], "Tap a price", "It goes on your own slip at the bottom. Add more from any match, then save it."],
  ["today", [".five_"], "You against Nod", "Five matches a day. Call the score, and see if you beat Nod's. There's a table every week."],
  ["card", [".sports", ".search", ".list"], "Every match, one pick each", "Tap one for the score Nod sees, why, the players and every other market. Hold one to ask a friend about it."],
  ["tailor", [".ask"], "Say your odds", "Tap the globe and type any number: 3, 7.5, 120. Nod makes a slip that comes to it."],
  ["tailor", [".kinds"], "Choose the sports", "One, several, or Mix for all of them."],
  ["tailor", ["#fine"], "Want more say?", "How many matches, and what each one pays. Set one, both or none. Or just type 10 x 1.30 in the globe."],
  ["climb", [".plans", ".peak"], "Climb", "One stake, step by step: win, stake it all again. Alone, or with as many friends as you like. A miss ends it, so go easy."],
  ["people", [".rings", ".chips"], "Who's on what", "Everyone with a slip today. The ring around a face lights up as their matches land."],
  ["chats", [".orbit_"], "Chats", "Write to anyone, or start a group. Pull a message to the right to answer it, hold it for more."],
  ["best", [".podium", "#folk"], "Ratings", "Everyone is marked out of 10 from finished slips. Follow the good ones and hear when they save one."],
  ["history", [".orbit_"], "Your slips", "Everything you save, marked by itself. Nod's own picks are here too, every past day of them."],
  ["today", ["#sound"], "Music", "Thousands of quiet pieces that change by themselves. Skip, love one, or turn it off."],
  ["today", ["#you"], "You", "Your picture, your name, alerts, and six looks in light and dark."],
];
let d = null, at = -1, list = [], leave = () => {};
const shown = (l) => l.map((s) => document.querySelector(s)).find((e) => e && e.getClientRects().length && e.getBoundingClientRect().height > 4), wait = (ms) => new Promise((r) => setTimeout(r, ms));

export function guide(dialog, end) {
  d = dialog; at = -1; list = STOPS; if (end) leave = end; d.className = "guide";
  d.innerHTML = `<div class="bar"><span></span><button class="link" data-do="guide-end">Skip</button></div><div class="show"><div class="hello_" aria-hidden="true"><i></i><i></i><i></i></div><h1>Welcome to Nod</h1><p>One pick for every match, every day. Want a quick walk round? It takes a minute, and you can stop whenever you like.</p></div><div class="foot"><button class="btn" data-do="guide-next">Show me round</button><button class="btn quiet" data-do="guide-end">I'll look myself</button></div>`;
  if (!d.open) d.showModal(); d.focus({ preventScroll: true });
}
// the last card: the two things that make Nod worth coming back to
function last() {
  const bell = Alerts.can && !Alerts.on() && Notification.permission === "default"; if (!me) asked("join"); d.className = "guide";
  d.innerHTML = `<div class="bar"><span></span><button class="link" data-do="guide-end">Close</button></div><div class="show"><div class="faces" style="display:flex" aria-hidden="true">${["tobi", "kemi", "zee", "dayo"].map((n) => face(n)).join("")}</div><h1>That's all of it</h1><p>${me ? "You can take the walk again from Settings." : "A profile keeps your slips and gives you a rating. Just a name and a password."}</p></div><div class="foot">${me ? "" : `<button class="btn" data-do="guide-join">Create my profile</button>`}${bell ? `<button class="btn${me ? "" : " quiet"}" data-do="guide-alerts">${icon.bell}Turn on alerts</button>` : ""}<button class="btn quiet" data-do="guide-end">Start</button></div>`;
  d.focus({ preventScroll: true });
}
let turn = 0;
export async function step(n) {
  const mine = ++turn; at += n; if (at < 0) at = 0; if (at >= list.length) return last(); const [to, spot, name, say] = list[at], here = location.hash.slice(2) || "today";
  if (here !== to) location.hash = `#/${to}`; let e = null; for (let i = 0; i < (here === to ? 6 : 24) && !(e = shown(spot)); i++) await wait(60); await wait(here !== to ? 120 : 0); if (mine !== turn || !d.open) return; e = shown(spot);
  if (!e) return step(n < 0 ? -1 : 1);                                    // not there today: on to the next
  const top = e.closest("header, nav"); if (!top) { const r = e.getBoundingClientRect(); scrollTo({ top: Math.max(0, scrollY + r.top - Math.max(76, (innerHeight - Math.min(r.height, innerHeight * .5)) * .3)), behavior: "instant" }); await wait(30); if (mine !== turn) return; }
  if (!d.classList.contains("walk")) { d.className = "guide walk"; d.innerHTML = `<i class="spot"></i><section class="card_" aria-live="polite"></section>`; }
  const done = at + 1, c = d.querySelector(".card_"); c.innerHTML = `<p class="far_"><span>${done} of ${list.length}</span><button class="link" data-do="guide-end">Skip</button></p><h1>${esc(name)}</h1><p>${esc(say)}</p><div class="foot">${at ? `<button class="btn quiet" data-do="guide-back" aria-label="Back">${icon.back}</button>` : ""}<button class="btn" data-do="guide-next">Next</button></div><i class="run" style="width:${done / list.length * 100}%"></i>`;
  put(); play("move", at); c.querySelector("[data-do=guide-next]").focus({ preventScroll: true });
}
// the light on the thing itself, and the words above or under it, whichever has room
function put() {
  if (!d?.classList.contains("walk")) return; const e = shown(list[at]?.[1] || []); if (!e) return; const r = e.getBoundingClientRect(), pad = 8, y = Math.max(4, r.top - pad), h = Math.min(r.bottom + pad, y + innerHeight * .52) - y, s = d.querySelector(".spot"), c = d.querySelector(".card_"), low = y + h / 2 < innerHeight * .5;
  const x = Math.max(4, r.left - pad); s.style.cssText = `left:${x}px;top:${y}px;width:${Math.min(innerWidth - 4, r.right + pad) - x}px;height:${h}px;border-radius:${Math.min(24, h / 2)}px`;
  c.style.top = low ? `${Math.min(y + h + 14, innerHeight - c.offsetHeight - 12)}px` : ""; c.style.bottom = low ? "" : `${Math.min(innerHeight - y + 14, innerHeight - c.offsetHeight - 12)}px`;
}
addEventListener("resize", put);
export const over = () => { turn++; const walked = at >= 0; at = -1; if (walked) leave(); };
