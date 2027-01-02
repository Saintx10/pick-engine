// YOU AGAINST NOD: five scores to call, every day. Nod's own is shown only after yours. The points and the table are worked out by people/calls.js.
import { esc, icon, crest, face, plural, share, store, toast, day, SPORTS } from "./ui.js";
import { api, me, need } from "./me.js";

let D = store.get("calls", null); const typed = new Map(), app = { draw() {}, here: () => "" }; export const join = (x) => Object.assign(app, x);
const SMALL = /football|hockey/, keep = (r) => { D = r; store.set("calls", r); };
export const load = async () => { keep(await api("calls")); };
const fresh = () => (D && D.day === new Date(Date.now() + 36e5).toISOString().slice(0, 10) ? D : null), open = (g) => Date.parse(g.ko) > Date.now();
const mine = (g) => typed.get(g.id) || g.mine || (SMALL.test(g.sport) ? [0, 0] : ["", ""]);
const say = (n) => ["Not this time", "", "Right side", "Close", "", "Exactly right"][n] || "", tone = (n) => (n === 5 ? "good" : n ? "part_" : "bad");
// how one of the five stands: still to call, called (with what you said), or over
const stands = (g) => (g.final ? [g.mine ? tone(g.pts ?? 0) : "off", g.final.join("-")] : g.mine && !typed.has(g.id) ? ["said_", g.mine.join("-")] : open(g) ? ["", g.ko.slice(11, 16)] : ["off", "Live"]);
let seen = ""; const first = (l) => l.find((g) => open(g) && !g.mine) || l.find((g) => !g.final) || l[0], shown_ = (l) => l.find((g) => g.id === seen) || first(l), next = (l, g) => { const i = l.indexOf(g), rest = [...l.slice(i + 1), ...l.slice(0, i)]; return rest.find((x) => open(x) && !x.mine); };
// the five in a row; the one you are on is the big one below
const row5 = (l, on) => `<div class="five_" role="group" aria-label="The five matches" style="--n:${l.length}">${l.map((g) => { const [c, w] = stands(g); return `<button data-do="call-see" data-id="${esc(g.id)}" class="${c}" aria-pressed="${g === on}" aria-label="${esc(g.home)} v ${esc(g.away)}, ${esc(w)}"><span class="ring_">${crest(g, "h")}${crest(g, "a")}</span><small>${esc(w)}</small></button>`; }).join("")}</div>`;
// one match, filling the page: a number for each side, plus above it and minus below
function card(g, l) {
  const v = mine(g), set = g.mine && !typed.has(g.id), can = open(g), now = can && !set, small = SMALL.test(g.sport), then = next(l, g);
  const side = (k, i, name) => `<div><h2>${crest(g, k, "large")}<span>${esc(name)}</span></h2>${now ? (small ? `<div class="tick_"><button data-do="call-n" data-id="${esc(g.id)}" data-v="${i}+" aria-label="One more for ${esc(name)}">${icon.plus}</button><output>${v[i]}</output><button data-do="call-n" data-id="${esc(g.id)}" data-v="${i}-" aria-label="One less for ${esc(name)}"${v[i] < 1 ? " disabled" : ""}>${icon.less}</button></div>` : `<input inputmode="numeric" enterkeyhint="${i ? "done" : "next"}" maxlength="3" placeholder="0" data-call="${esc(g.id)}" data-i="${i}" value="${v[i]}" aria-label="${esc(name)}">`) : `<output>${g.mine ? g.mine[i] : "–"}</output>`}</div>`;
  const end = g.final ? `<div class="told_"><span>Ended<b>${g.final.join("-")}</b></span><span>Nod said<b>${g.nod.join("-")}</b></span></div><p class="pts_ ${g.mine ? tone(g.pts ?? 0) : ""}"><b>${g.mine ? `+${g.pts ?? 0}` : "–"}</b>${g.mine ? say(g.pts ?? 0) : "You didn't call it"}</p>`
    : g.nod ? `<div class="told_"><span>Nod says<b>${g.nod.join("-")}</b></span><span>Called by<b>${g.n === 1 && g.mine ? "Only you" : g.n}</b></span></div>${can ? "" : `<p class="pts_"><b>…</b>${g.mine ? "Waiting for the end" : "It has kicked off"}</p>`}` : "";
  return `<section class="panel call__${set || g.final ? " done_" : ""}"><p class="quiet">${icon[g.sport]}<span>${now ? "Your score" : g.mine ? "You said" : SPORTS[g.sport] || ""}</span></p><div class="both_">${side("h", 0, g.home)}<i></i>${side("a", 1, g.away)}</div>${end}
    ${now ? `<button class="btn" data-do="call" data-id="${esc(g.id)}">Call it</button>` : then ? `<button class="btn" data-do="call-see" data-id="${esc(then.id)}">Next match</button>` : ""}${set && can ? `<button class="link" data-do="call-again" data-id="${esc(g.id)}">Change yours</button>` : ""}</section>`;
}
const sum = (l) => l.reduce((a, g) => ({ me: a.me + (g.pts || 0), nod: a.nod + (g.nodPts || 0), n: a.n + !!g.final, called: a.called + !!g.mine }), { me: 0, nod: 0, n: 0, called: 0 });
// on Today, between the picks and the people: how it stands, and the way in
export const strip = () => {
  const d = fresh(); if (!d?.games.length) return ""; const s = sum(d.games), left = d.games.filter((g) => open(g) && !g.mine).length, called = d.games.filter((g) => g.mine).length, on = s.n && s.called;
  return `<h2 class="head">You against Nod</h2><a class="panel duel_" href="#/calls"><span class="pair5">${me ? face(me.name) : face("you")}<b>${on ? `${s.me}<i></i>${s.nod}` : "v"}</b>${face("nod")}</span><span class="grow"><b>${left ? (called ? `${left} left to call` : `Call ${left === 1 ? "the score" : `${left} scores`}`) : on ? (s.me > s.nod ? "You're ahead" : s.me === s.nod ? "All square" : "Nod is ahead") : "All called"}</b><span class="dots5">${d.games.map((g) => `<i class="${stands(g)[0]}"></i>`).join("")}</span></span>${icon.next}</a>`;
};
const row = (r, i) => `<li class="${r.me ? "me_" : ""}"><i>${i + 1}</i>${face(r.name)}<b>${r.me ? "You" : esc(r.name)}</b><small>${r.exact ? plural(r.exact, "exact score") : plural(r.n, "match", "matches")}</small><strong>${r.pts}</strong></li>`;
export const PAGES = { calls: { title: "You against Nod", load, draw() {
  const d = D; if (!d) return `<div class="page thin"><div class="bone" style="height:14rem"></div></div>`; const t = sum(d.games), y = sum(d.before || []), shown = t.n ? t : y.n ? y : null;
  const five = (l) => { const g = shown_(l); return `${row5(l, g)}${card(g, l)}`; };
  return `<div class="page thin"><section class="duel wait versus_"><div class="ends"><h2>${me ? face(me.name, "large") : face("you", "large")}<span>You</span></h2><div class="mid"><p>${d.hold ? "Last night" : t.n ? "Today" : y.n ? "Yesterday" : "Today"}</p><b><span>${shown && shown.called ? shown.me : 0}</span><i></i><span>${shown ? shown.nod : 0}</span></b><small>${shown ? `after ${plural(shown.n, "match", "matches")}` : "nothing played yet"}</small></div><h2>${face("nod", "large")}<span>Nod</span></h2></div></section>
    ${d.games.length ? `${d.hold ? `<p class="quiet note">Last night's five. New ones when these end.</p>` : ""}${five(d.games)}` : `<div class="nothing small"><h1>No five today</h1><p>There are too few matches. Back tomorrow.</p></div>`}
    ${(shown && shown.called) ? `<button class="btn quiet with" data-do="call-share" style="margin-top:.75rem">${icon.share}Show them how you did</button>` : ""}
    <h2 class="head">This week<span class="quiet">Ends Sunday</span></h2>${d.table.length ? `<ol class="panel league_">${d.table.map(row).join("")}</ol>` : `<p class="quiet note">Nobody has points yet. Call one and be first.</p>`}
    ${d.before?.length && t.n ? `<h2 class="head">Yesterday<span class="quiet">${y.called ? `${y.me} to ${y.nod}` : ""}</span></h2><ul class="panel was5">${d.before.map((g) => `<li><span class="ring_">${crest(g, "h")}${crest(g, "a")}</span><span class="grow"><b>${esc(g.home)} ${g.final ? g.final.join("-") : "v"} ${esc(g.away)}</b><small>${g.mine ? `You ${g.mine.join("-")}, ` : ""}Nod ${(g.nod || []).join("-")}</small></span><strong class="${g.mine ? tone(g.pts ?? 0) : ""}">${g.mine ? `+${g.pts ?? 0}` : "–"}</strong></li>`).join("")}</ul>` : ""}
    <h2 class="head">How it works</h2><ul class="panel rules_"><li><b>2</b><span>The right side to win, or a draw</span></li><li><b>+1</b><span>The right distance between them</span></li><li><b>+2</b><span>The score itself</span></li></ul><p class="fine">In rugby, basketball and American football a few points either way still count. Nod's score stays hidden until you have called yours. It's a game: no money in it.</p></div>`;
} } };
const find = (id) => D?.games.find((g) => g.id === id);
export const DOES = {
  "call-see"(e) { seen = e.dataset.id; app.draw(); },
  "call-n"(e) { seen = e.dataset.id; const g = find(e.dataset.id), v = [...mine(g)], i = +e.dataset.v[0]; v[i] = Math.max(0, Math.min(15, +v[i] + (e.dataset.v[1] === "+" ? 1 : -1))); typed.set(g.id, v); app.draw(); },
  "call-again"(e) { const g = find(e.dataset.id); typed.set(g.id, [...g.mine]); app.draw(); },
  async call(e) {
    const g = find(e.dataset.id), v = mine(g).map((x) => (x === "" ? NaN : +x)); if (!g) return; if (v.some((x) => !(x >= 0))) return toast("Fill in both sides"); if (!need(() => DOES.call(e))) return; e.disabled = true; seen = g.id;
    try { keep(await api("call", { game: g.id, h: v[0], a: v[1] })); typed.delete(g.id); app.draw(); if (find(g.id)?.nod?.join() === v.join()) toast("You and Nod say the same"); } catch (x) { toast(x.message); e.disabled = false; }
  },
  "call-share"() { const t = sum(D.games), l = t.n ? D.games : D.before, s = sum(l), d = t.n ? D.day : new Date(Date.parse(`${D.day}T12:00Z`) - 864e5).toISOString().slice(0, 10); share("You against Nod", `Me ${s.me}, Nod ${s.nod}\n${l.map((g) => (!g.final ? "\u2B1C" : !g.mine ? "\u2B1C" : g.pts === 5 ? "\u2B50" : g.pts === 3 ? "\u{1F7E9}" : g.pts ? "\u{1F7E8}" : "\u2B1B")).join("")}\n${day(d)}. Can you beat it?`, `${location.origin}/#/calls`); },
};
document.addEventListener("input", ({ target: t }) => { if (!t.dataset?.call) return; const g = find(t.dataset.call), v = [...mine(g)]; v[+t.dataset.i] = t.value.replace(/\D/g, ""); typed.set(g.id, v); });
