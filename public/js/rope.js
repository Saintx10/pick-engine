// CLIMBING TOGETHER: a climb shared with friends. Asking someone, saying yes or no, and everybody seeing (and staking) the same steps.
// The climb itself is drawn by climb.js; the server is functions/api/ and people/climbs.js.
import { esc, icon, face, nairaHTML, plural, share, store, toast } from "./ui.js";
import { api, me, need, whom } from "./me.js";
import * as Climb from "./climb.js";
import * as Alerts from "./alerts.js";
import { far, goal, naira_ } from "./ladder.js";
import { nothing } from "./screens.js";
import { beat } from "./pulse.js";

const NONE = { climbs: [], asked: [] }, get = () => ({ ...NONE, ...store.get("together", NONE) }), put = (x) => store.set("together", { ...get(), ...x }), app = { draw() {}, here: () => "", shut() {}, badge() {} }; export const join = (x) => Object.assign(app, x);
export const asked = () => (me ? get().asked : []);
Climb.rope.list = () => (me ? get().climbs : []);
const keep = (c) => { const l = get().climbs, i = l.findIndex((x) => x.id === c.id); i < 0 ? l.unshift(c) : (l[i] = c); put({ climbs: l, asked: get().asked.filter((x) => x.id !== c.id) }); };
let last = ""; export async function load() {
  if (!me) return; const r = await api("climbs"), s = JSON.stringify(r); if (s === last) return; const was = get().climbs; last = s; put(r); app.badge();
  for (const c of r.climbs) { const o = was.find((x) => x.id === c.id), a = o && far(o), b = far(c); if (a && b.won > a.won) toast(b.state === "top" ? "You made it to the top" : `Step ${b.won} landed`); }
}
// while a shared climb is on the screen, it is looked at again now and then: the other one may have just staked
setInterval(() => { if (!document.hidden && me && app.here() === "climb" && (get().climbs.some((c) => !c.end) || get().asked.length)) load().then(() => app.draw()).catch(() => {}); }, 15e3);

/* ---------- on the screen ---------- */
const with_ = (c) => c.people.filter((p) => p.name !== me?.name), list = (l) => l.map((p) => esc(p.name)).reduce((a, n, i) => (i ? `${a}${i === l.length - 1 ? " and " : ", "}${n}` : n), "");
Climb.rope.crew = (c) => { const l = c.people.filter((p) => p.in); return l.length > 1 ? l.slice(0, 3).map((p) => face(p.name)).join("") : ""; };
Climb.rope.strip = (c) => {
  if (!c.shared) return `<button class="panel tip rope_" data-do="climb-with"><span class="faces">${me ? face(me.name) : face("tobi")}<i>${icon.plus}</i></span><p><b>Climb with someone</b><small>A friend or a whole group. They see every step</small></p>${icon.next}</button>`;
  const l = with_(c), yes = l.filter((p) => p.in), wait = l.filter((p) => !p.in), one = yes.length === 1 ? yes[0].name : "";
  return `<section class="panel tip rope_"><span class="faces">${(l.length ? l : [{ name: me.name }]).slice(0, 3).map((p) => face(p.name, p.in ? "" : "faint")).join("")}</span><p><b>${yes.length ? `With ${list(yes)}` : wait.length ? "Asked" : "Shared"}</b><small>${wait.length ? `${list(wait)} ${wait.length === 1 ? "hasn't" : "haven't"} answered yet` : yes.length ? "You all see every step" : "Nobody else is on it yet"}</small></p>${one ? `<a class="round" href="#/chat/${esc(one)}" aria-label="Message ${esc(one)}">${icon.chat}</a>` : ""}${c.end ? "" : `<button class="round" data-do="climb-with" aria-label="Ask someone else">${icon.plus}</button>`}</section>`;
};
// a climb in a group's conversation, as it stood when it was sent: [link, stake, odds, steps, landed, safe]
export const card = ([k, stake, o, steps, won, safe]) => `${Climb.stairs(steps, won, "", `Step ${won + 1} of ${steps}`)}<b>${facts({ stake, odds: o, steps, safe })}</b>${/^[0-9a-f]{16}$/.test(k) ? `<a class="go_" href="#/c/${k}">See the climb</a>` : ""}`;
const facts = (c) => `${nairaHTML(c.stake)} to ${nairaHTML(goal(c))} in ${plural(c.steps, "step")}`, at = (c) => { const f = far(c); return f.state === "on" ? `Step ${f.won + 1} is playing now` : f.won ? `${plural(f.won, "step")} landed, step ${f.won + 1} is next` : "It starts with step 1"; };
// who has played the step that is on. You say it for yourself; the others see it at once
const inn = (c) => c.people.filter((p) => p.in), early = (c) => c.rungs.at(-1)?.legs.every((l) => Date.parse(l.kickoff) > Date.now()), hour = (t) => new Date(t).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
export const due = () => (me ? get().climbs.filter((c) => !c.end && far(c).state === "on" && early(c) && inn(c).some((p) => p.name === me.name && !p.played)) : []);
Climb.rope.alone = (c) => inn(c).length < 2; Climb.rope.due = (c) => due().some((x) => x.id === c.id);
Climb.rope.who = (c) => {
  const l = inn(c).sort((a, b) => (b.name === me?.name) - (a.name === me?.name) || (b.played || 0) - (a.played || 0)), done = l.filter((p) => p.played), mine = l[0]?.name === me?.name && l[0], open_ = early(c), wait = l.filter((p) => !p.played && p !== mine);
  return `${mine && !mine.played && far(c).state === "on" ? `<button class="btn" data-do="climb-played" style="margin-top:.5rem">I've played it</button>` : ""}<h2 class="head">${done.length === l.length ? "Everybody has played it" : "Who has played it"}${done.length === l.length ? "" : `<span class="quiet">${done.length} of ${l.length}</span>`}</h2><ul class="panel rows who_">${l.slice(0, 8).map((p) => `<li><div class="row${p.played ? "" : " not_"}">${face(p.name)}<span class="grow"><b>${p === mine ? "You" : esc(p.name)}</b><small>${p.played ? `Played it at ${hour(p.played)}` : open_ ? "Not yet" : "Didn't say"}</small></span>${p.played ? (p === mine && open_ ? `<button class="link" data-do="climb-played" data-v="off">Undo</button>` : `<i aria-hidden="true">${icon.good}</i>`) : ""}</div></li>`).join("")}</ul>${l.length > 8 ? `<p class="quiet note" style="margin-top:.75rem">And ${l.length - 8} more.</p>` : ""}${open_ && wait.length ? `<button class="btn quiet" data-do="climb-poke" style="margin-top:.5rem">Remind ${wait.length === 1 ? esc(wait[0].name) : `the ${wait.length} who haven't`}</button>` : ""}`;
};
// it is for whoever started the climb to pick: what the others see until then
Climb.rope.wait = (c, n) => `<section class="panel row wait_">${face(c.lead)}<span class="grow"><b>${esc(c.lead)} picks step ${n}</b><small>You see it here at once, with an alert, and the SportyBet code is ready for you.</small></span></section><button class="btn quiet" data-do="climb-poke" style="margin-top:.5rem">Remind ${esc(c.lead)}</button>`;
// somebody wants you on their climb: yes or no
export const invites = () => asked().map((c) => `<section class="panel invite_"><a class="by" href="#/u/${esc(c.lead)}">${face(c.lead)}<span><b>${esc(c.lead)}</b><small>wants to climb with you</small></span></a>${Climb.stairs(c.steps, far(c).won, "", at(c))}<p><b>${facts(c)}</b><small>${at(c)}</small></p><div class="acts"><button class="btn" data-do="climb-yes" data-v="${esc(c.id)}">Accept</button><button class="btn quiet" data-do="climb-no" data-v="${esc(c.id)}">Decline</button></div></section>`).join("");
Climb.rope.invites = invites;

// a link to a climb: anyone sees it, a profile gets on it
const seen = new Map(), link = (c) => `${location.origin}/c/${c.link}`;
export const PAGES = {
  c: { title: "Climb", async load(k) { try { seen.set(k, (await api(`rope/${encodeURIComponent(k)}`)).climb); } catch (e) { seen.set(k, { wrong: e.message }); } const c = seen.get(k); if (c.id && app.here() === `c/${k}`) location.replace(`#/climb/${c.id}`); },
    draw(b, k) { const c = seen.get(k); if (!c) return `<div class="page thin"><div class="bone" style="height:22rem"></div></div>`; if (c.wrong) return nothing(esc(c.wrong), "Ask for a new link"); const over = c.end || /fell|top/.test(far(c).state);
      return `<div class="page thin"><section class="panel invite_ big__"><a class="by" href="#/u/${esc(c.lead)}">${face(c.lead)}<span><b>${esc(c.lead)}</b><small>${over ? "climbed this" : "wants to climb with you"}</small></span></a>${Climb.stairs(c.steps, far(c).won, "", at(c))}<h1>${facts(c)}</h1><p class="quiet">${over ? "This one is over." : `${at(c)}. Get on it and you see every step as it lands. Nod never holds any money.`}</p>${over ? `<a class="btn" href="#/climb">Plan your own</a>` : `<button class="btn" data-do="climb-come" data-v="${esc(k)}">Climb with ${esc(c.lead)}</button>`}<p class="fine">18+. No pick is certain. Only stake what you can lose.</p></section></div>`; } },
};

/* ---------- what the buttons do ---------- */
// one of your climbs, put into a conversation: a group sees it and comes along, a person is asked
export const into = (id, kind, n) => once("into", async () => { const c = Climb.active().find((x) => x.id === id); if (!c) return; const r = await shared(c, kind === "group" ? [] : [n]); took(r.climb); if (kind === "group") await api("climb-room", { id: r.climb.id, rooms: [n] }); else toast(r.note || `Asked ${n}`); });

const busy = new Set(), once = async (k, f) => { if (busy.has(k)) return; busy.add(k); try { return await f(); } catch (e) { toast(e.message); if (e.status === 409 || e.status === 404) load().then(() => app.draw()).catch(() => {}); } finally { busy.delete(k); } };
const took = (c) => { last = ""; keep(c); app.badge(); app.draw(); };
// a climb that is only on this phone goes to the server, with the steps it has taken, and leaves the phone's own list
async function shared(c, to = []) {
  if (c.shared) return to.length ? await api("climb-ask", { id: c.id, to }) : { climb: c }; const r = await api("climb", { climb: c, to }), sid = c.rungs.at(-1)?.sid; if (sid) Alerts.unfollow(sid);
  Climb.book.set(Climb.book.get().list.filter((x) => x.id !== c.id)); keep(r.climb); Climb.show(r.climb.id); return r;
}
const act = (path, c, more = {}) => once(path, async () => { const r = await api(path, { id: c.id, ...more }); if (r.climb) took(r.climb); return r; });
Object.assign(Climb.rope, {
  stake: (c, legs) => act("climb-stake", c, { n: c.rungs.length, legs, played: Climb.rope.alone(c) }).then((r) => { if (r) { beat("climb"); toast(Climb.rope.alone(c) ? "Good luck" : "Everybody can see it now"); } }), undo: (c) => act("climb-undo", c), end: (c) => act("climb-end", c),
  gone: (c) => once("gone", async () => { await api("climb-gone", { id: c.id }); last = ""; put({ climbs: get().climbs.filter((x) => x.id !== c.id) }); app.badge(); app.draw(); toast("Deleted"); }),
});
export const DOES = {
  "climb-played"(e) { const c = Climb.current(); if (!c?.shared) return; act("climb-played", c, { n: c.rungs.length - 1, off: e.dataset.v === "off" }).then((r) => { if (r && e.dataset.v !== "off") toast("They can all see it. Good luck"); }); },
  "climb-poke"() { const c = Climb.current(); if (c?.shared) once("poke", async () => { const { sent } = await api("climb-poke", { id: c.id }); toast(sent === 1 ? "Reminded" : `Reminded ${sent} people`); }); },
  "climb-with"() {
    const c = Climb.current(); if (!c || !need(() => { location.hash = "#/climb"; DOES["climb-with"](); })) return; const on = new Set((c.people || []).map((p) => p.name));
    whom({ title: "Climb with", note: "One person, a few, or a whole group. Whoever says yes sees every step you pick, and you all see who has played it.", verb: "Ask", but: on, rooms: true, more: `<button class="btn quiet with" data-do="climb-link" style="margin-top:.5rem">${icon.share}Send a link instead</button>`,
      async go(all) { const rooms = all.filter((x) => x[0] === "#").map((x) => x.slice(1)), to = all.filter((x) => x[0] !== "#"); let r = await shared(c, to); if (rooms.length) { took(r.climb); r = { ...r, ...await api("climb-room", { id: r.climb.id, rooms }) }; if (!to.length) { took(r.climb); app.shut(); toast(rooms.length === 1 ? "It's in the group" : `It's in ${rooms.length} groups`); return; } r.sent = all.length; } if (r.climb) took(r.climb); app.shut(); toast(r.note || (all.length === 1 ? `Asked ${to[0]}` : `Asked ${r.sent}`)); if (Alerts.could()) setTimeout(() => app.ask?.(Alerts.question()), 900); } });
  },
  "climb-link": (e) => once("link", async () => { const c = Climb.current(); if (!c) return; e.disabled = true; try { const r = await shared(c); took(r.climb); app.shut(); await share("Climb with me on Nod", `Climb with me: ${naira_(c.stake)} to ${naira_(goal(c))}, step by step. We both see every step land.`, link(r.climb)); } finally { e.disabled = false; } }),
  "climb-yes": (e) => once("yes", async () => { const { climb } = await api("climb-in", { id: e.dataset.v, yes: true }); Climb.show(climb.id); took(climb); if (app.here() !== "climb") location.hash = "#/climb"; scrollTo(0, 0); toast(`You're climbing with ${climb.lead}`); if (Alerts.could()) setTimeout(() => app.ask?.(Alerts.question()), 900); }),
  "climb-no": (e) => once("no", async () => { await api("climb-in", { id: e.dataset.v, yes: false }); last = ""; put({ asked: get().asked.filter((c) => c.id !== e.dataset.v) }); app.badge(); app.draw(); toast("Declined"); }),
  "climb-come"(e) { const k = e.dataset.v; if (!need(() => { location.hash = `#/c/${k}`; DOES["climb-come"]({ dataset: { v: k } }); })) return; once("come", async () => { const { climb } = await api("climb-in", { link: k }); Climb.show(climb.id); took(climb); location.replace("#/climb"); toast(`You're climbing with ${climb.lead}`); }); },
  "climb-leave": () => once("leave", async () => { const c = Climb.current(); if (!c?.shared) return; await api("climb-out", { id: c.id }); last = ""; put({ climbs: get().climbs.filter((x) => x.id !== c.id) }); Climb.show(null); app.shut(); app.draw(); scrollTo(0, 0); toast("You left the climb"); }),
};
