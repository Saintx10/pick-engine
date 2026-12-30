// PEOPLE: everybody's slips, who picks best, and messages. The server is functions/api/ and people/folk.js.
import { esc, icon, face, ago, badge, odds, plural, slipStand, toast, brief, names } from "./ui.js";
import { legsOf, stripOf, nothing } from "./screens.js";
import { api, me, need, follow, pitch, wear } from "./me.js";
import * as Group from "./group.js";
import { play } from "./sound.js";

export const T = { tab: "latest", q: "", latest: null, feed: null, best: null, found: null, chats: null, talks: new Map(), at: {} };
export const app = { draw() {}, part() {}, sheet() {}, shut() {}, here: () => "" }; export const join = (x) => Object.assign(app, x);
export const forgetAll = () => { Object.assign(T, { latest: null, feed: null, best: null, found: null, chats: null, at: {} }); T.talks.clear(); };

/* ---------- pieces ---------- */
export const rate = (p, big = "") => (p.rating ? `<span class="rate ${big}" role="img" aria-label="Rated ${p.rating.toFixed(1)} out of 10">${icon.star}${p.rating.toFixed(1)}</span>` : "");
export const record = (p) => (p.won + p.lost ? `${p.won} landed, ${p.lost} missed` : "No results yet");
export const person = (p) => `<li><a class="row" href="#/u/${esc(p.name)}">${face(p.name)}<span class="grow"><b>${esc(p.name)}${rate(p)}</b><small>${p.hidden ? "Private" : record(p)}</small></span></a>${me && p.name !== me.name ? follow(p) : ""}</li>`;
const nod = (s) => `<button class="nod" data-do="nod" data-sid="${esc(s.sid)}" aria-pressed="${!!s.nodded}" aria-label="${s.nodded ? "Take back your nod" : "Give it a nod"}, ${plural(s.nods || 0, "nod")} so far">${icon[s.nodded ? "nodOn" : "nod"]}${s.nods ? `<b>${s.nods}</b>` : ""}</button>`;
export const nodder = nod;
// a slip somebody made: whose, what is on it, how it stands, what it pays
export function card(b, s, who, fresh) {
  const legs = legsOf(b, s), t = slipStand(legs.map((x) => x.s)), two = legs.slice(0, 2).map((x) => `<span><b>${esc(brief(x.p, x.l.say))}</b> <em>${esc(names(x.p).join(" v "))}</em></span>`).join(""), more = legs.length - 2, own = me && s.by === me.name;
  return `<li><a class="panel slip" href="#/s/${esc(s.sid)}"><span class="by">${who ? face(who) : badge(t)}<span><b${fresh ? ' class="fresh"' : ""}>${who ? esc(who) + (s.rated ? rate({ rating: s.rated }) : "") : plural(legs.length, "match", "matches")}</b><small>${who ? `${plural(legs.length, "match", "matches")}, ` : ""}${ago(s.made)}</small></span></span><span class="price ${t.tone}">${odds(s.odds)}</span><span class="legs">${two}${more > 0 ? `<span><em>and ${more} more</em></span>` : ""}</span>${stripOf(legs)}</a>${s.nods == null || own ? "" : nod(s)}</li>`;
}
export const bone = (h) => `<div class="bone" style="height:${h}rem"></div>`, note = (t) => `<p class="quiet note">${t}</p>`;
const cards = (b, l, none) => (l ? (l.length ? `<ul class="cards">${l.map((s) => card(b, s, s.by)).join("")}</ul>` : none) : bone(9) + bone(9));
const folk = (l, none) => (l ? (l.length ? `<ul class="panel rows">${l.map(person).join("")}</ul>` : none) : bone(14));

/* ---------- the screens: everybody's slips, and who picks best. Messages, further down, is the third ---------- */
const WHO = [["latest", "Everyone"], ["feed", "People I follow"]];
const slipsOf = (b) => (T.q ? folk(T.found, note("Nobody has that name"))
  : T.tab === "feed" ? (me ? cards(b, T.feed, `<div class="nothing small"><h1>${me.follows ? "Quiet so far" : "Follow someone"}</h1><p>${me.follows ? "Their next slip shows up here, and you get an alert." : "Their slips show up here, and you get an alert when they save one."}</p></div>${me.follows ? "" : `<a class="btn quiet" href="#/best">See who picks best</a>`}`) : pitch())
  : cards(b, T.latest, `<div class="nothing small"><h1>Be the first</h1><p>Save a slip and it shows up here for everyone.</p></div><a class="btn" href="#/tailor">Make a slip</a>`));
const bestOf = () => (T.q ? folk(T.found, note("Nobody has that name")) : `<p class="quiet note">Out of 10, from finished slips. ${me?.toRate ? `${plural(me.toRate, "more finished slip")} and you get yours.` : ""} <button class="link in" data-do="rating">How it works</button></p>${folk(T.best, note("Nobody yet"))}`);
const seekBox = () => `<label class="search">${icon.find}<span class="hide">Find someone by name</span><input id="who" type="search" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Find someone by name" value="${esc(T.q)}"></label>`;
const list = (b) => (app.here() === "best" ? bestOf() : slipsOf(b));
const fetchList = async (k) => { if (k === "feed" && !me) return; if (T[k] && Date.now() - (T.at[k] || 0) < 2e4) return; T.at[k] = Date.now(); try { const r = await api(k); T[k] = r.slips || r.people; } catch (e) { T.at[k] = 0; T[k] ||= []; throw e; } };
export const screen = { id: "people", name: "Feed", load: () => fetchList(T.tab),
  draw: (b) => `<div class="page thin">${seekBox()}<div class="chips" role="group" aria-label="Whose slips"${T.q ? " hidden" : ""}>${WHO.map(([k, n]) => `<button data-do="people-tab" data-v="${k}" aria-pressed="${k === T.tab}">${n}</button>`).join("")}</div><div id="folk">${slipsOf(b)}</div></div>` };
const best = { id: "best", name: "Top rated", load: () => fetchList("best"), draw: () => `<div class="page thin">${seekBox()}<div id="folk">${bestOf()}</div></div>` };
let asked = 0;
export async function look(q, b) {
  const n = ++asked; T.q = q.trim(); T.found = null; document.querySelector(".chips")?.toggleAttribute("hidden", !!T.q); app.part("#folk", list(b)); if (!T.q) return;
  await new Promise((r) => setTimeout(r, 220)); if (n !== asked) return; try { const r = await api(`find?q=${encodeURIComponent(T.q)}`); if (n === asked) { T.found = r.people; app.part("#folk", list(b)); } } catch (e) { toast(e.message); }
}
// one change, everywhere it shows
export function changed(name, on) { for (const l of [T.best, T.found]) l?.forEach((p) => { if (p.name === name) { p.following = on; p.followers += on ? 1 : -1; } }); T.feed = null; T.at.feed = 0; }
export const without = () => { T.latest = T.feed = T.best = T.found = T.chats = null; T.at = {}; };

/* ---------- messages ---------- */
const TIME = (t) => new Date(t).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }), DATE = (t) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
const WORD = { won: "Landed", lost: "Missed", void: "Void" }, TONE = { won: "good", lost: "bad", void: "off" };
const SAYS = { made: "made the group", in: "joined", out: "left" }, event = (m) => (m.kind === "name" ? `${m.mine ? "You" : esc(m.by)} named it ${esc(m.text)}` : `${m.mine ? "You" : esc(m.by)} ${SAYS[m.kind]}`);
const line = (m) => (m.kind ? event(m) : m.by && !m.mine ? `${esc(m.by)}: ${m.slip ? `a slip at ${odds(m.odds)}` : esc(m.text)}` : m.slip ? `${m.mine ? "You sent" : "Sent you"} a slip at ${odds(m.odds)}` : `${m.mine ? "You: " : ""}${esc(m.text)}`);
const tag = (m) => (m.id ? ` data-m="${m.id}" tabindex="0"` : "");
const bubble = (m) => (m.slip ? (m.legs ? `<a class="say slip-say${m.mine ? " mine_" : ""}"${tag(m)} href="#/s/${esc(m.slip)}"><b>${odds(m.odds)}</b><span>${plural(m.legs, "match", "matches")}${WORD[m.state] ? `<em class="${TONE[m.state]}">${WORD[m.state]}</em>` : ""}</span></a>` : `<p class="say${m.mine ? " mine_" : ""}"${tag(m)}><em>A slip that was removed</em></p>`) : words(m));
// a booking code on its own is something to copy, wherever it is said; a link to something in Nod opens it here
const CODE = /^(?:Code )?([A-Z0-9]{4,12})$/, code = (t) => { const x = CODE.exec(t)?.[1]; return x && (t.startsWith("Code ") || (/\d/.test(x) && /[A-Z]/.test(x))) ? x : ""; };
const words = (m) => { const c = code(m.text), here = location.origin.replace(/[.\\/]/g, "\\$&"); return c ? `<div class="say code-say${m.mine ? " mine_" : ""}"${tag(m)}><small>Booking code</small><b>${c}</b><button data-do="copy" data-v="${c}">Copy</button></div>` : `<p class="say${m.mine ? " mine_" : ""}"${tag(m)}>${esc(m.text).replace(new RegExp(`${here}/([sug])/([A-Za-z0-9_]{3,16})`, "g"), (all, k, id) => `<a href="#/${k === "g" ? "join" : k}/${id}">${all}</a>`)}</p>`; };
export function said(t) {
  let day = "", out = ""; t.said.forEach((m, i) => { const d = DATE(m.at), next = t.said[i + 1], was = t.said[i - 1], last = !next || next.mine !== m.mine || next.by !== m.by || !!next.kind || next.at - m.at > 3e5 || DATE(next.at) !== d; if (d !== day) { out += `<p class="when_">${d === DATE(Date.now()) ? "Today" : d}</p>`; day = d; } if (m.kind) { out += `<p class="when_ event">${event(m)}</p>`; return; } if (m.by && !m.mine && (!was || was.by !== m.by || was.kind || m.at - was.at > 3e5)) out += `<a class="from" href="#/u/${esc(m.by)}">${face(m.by)}${esc(m.by)}</a>`; out += bubble(m) + (last ? `<time class="${m.mine ? "mine_" : ""}">${TIME(m.at)}${m.mine && !next && m.seen ? ", seen" : ""}</time>` : ""); });
  if (t.people) return out + (t.said.some((m) => !m.kind) ? "" : `<div class="nothing small"><h1>${t.people.length > 1 ? "Say something" : "Get your friends in"}</h1><p>${t.people.length > 1 ? "Or tap + to share a slip or a booking code." : "Send them the link and they come straight in."}</p>${t.people.length > 1 ? "" : `<button class="btn" data-do="invite" data-id="${t.id}">Send the link</button>`}</div>`);
  return out || `<div class="nothing small">${face(t.with)}<h1>Say hello</h1><p>Ask ${esc(t.with)} what they like today.</p></div>`;
}
export const compose = (to) => `<form class="compose" data-form="write" ${to}><button type="button" class="round more" data-do="attach" aria-label="Share a slip or a booking code">${icon.plus}</button><label class="hide" for="text">Message</label><textarea id="text" rows="1" maxlength="500" placeholder="Message" enterkeyhint="send"></textarea><button class="round" aria-label="Send">${icon.send}</button></form>`;
const chat = (c) => `<li><a class="row" href="#/chat/${esc(c.with)}">${face(c.with)}<span class="grow"><b${c.fresh ? ' class="fresh"' : ""}>${esc(c.with)}</b><small class="cut">${line(c.last)}</small></span><small class="quiet">${ago(c.last.at)}</small></a></li>`;
export const PAGES = {
  ...Group.PAGES,
  chats: { title: "Messages", async load() { if (me) { const r = await api("chats"); T.chats = [...r.chats.map((c) => ({ ...c, at: c.last.at })), ...r.groups].sort((a, c) => c.at - a.at); const n = T.chats.reduce((a, c) => a + (c.quiet ? 0 : c.fresh), 0); if (me && n !== me.mail) wear({ ...me, mail: n }); } }, draw: () => (me ? `<div class="page thin">${T.chats?.length ? `<button class="panel tip" data-do="new-group"><span class="plus_">${icon.plus}</span><p><b>New group</b><small>Share slips and codes with your friends</small></p></button>` : ""}${T.chats ? (T.chats.length ? `<ul class="panel rows">${T.chats.map((c) => (c.with ? chat(c) : Group.row(c, line))).join("")}</ul>` : `<div class="nothing small"><h1>No messages yet</h1><p>Start a group with your friends, or follow someone and ask them for a tip.</p></div><button class="btn" data-do="new-group">Start a group</button><a class="btn quiet" href="#/people" style="margin-top:.5rem">Find people</a>`) : bone(14)}</div>` : `<div class="page thin">${pitch()}</div>`) },
  chat: { title: "Messages", async load(n) { if (!me) return; try { T.talks.set(n, await api(`chat/${encodeURIComponent(n)}`)); } catch (e) { T.talks.set(n, { wrong: e.message }); } if (me.mail) api("me").then((r) => r.me && wear(r.me)).catch(() => {}); setTimeout(down); },
    draw(b, n) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const t = T.talks.get(n); if (!t) return `<div class="page thin chat">${bone(5)}${bone(12)}</div>`; if (t.wrong) return nothing(esc(t.wrong));
      return `<div class="page thin chat"><div class="chat-top"><a href="#/u/${esc(t.with)}">${face(t.with)}<b>${esc(t.with)}</b></a><button class="round" data-do="chat-more" data-name="${esc(t.with)}" aria-label="More">${icon.more}</button></div><p class="fine guard">Never send money or passwords to anyone here.</p><div id="said" aria-live="polite">${said(t)}</div>
        ${t.no ? `<div class="compose off_"><p>${esc(t.no)}</p>${t.why === "follow" ? `<button class="mini" data-do="follow" data-name="${esc(t.with)}" aria-pressed="false">Follow</button>` : ""}</div>` : compose(`data-to="${esc(t.with)}"`)}</div>`;
    } },
};
export const SCREENS = [screen, { ...PAGES.chats, id: "chats", name: "Chats" }, best];
export const down = () => { if (/^(chat|group)\//.test(app.here())) scrollTo(0, document.documentElement.scrollHeight); };
const grow = (e) => { e.style.height = "auto"; e.style.height = `${Math.min(e.scrollHeight, 140)}px`; };
document.addEventListener("input", (e) => { if (e.target.id === "text") grow(e.target); });
document.addEventListener("keydown", (e) => { if (e.target.id === "text" && e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); } });
document.addEventListener("mousedown", (e) => { if (e.target.closest(".compose button")) e.preventDefault(); });          // the keyboard stays up
let sending = false;
// no longer welcome here: the box you were typing in goes, and the page says why
const shutOut = (kind, n) => PAGES[kind].load(n).then(() => { if (app.here() !== `${kind}/${n}`) return; document.activeElement?.blur(); app.draw(true); }).catch(() => {});
// the conversation on the screen, with one person or a group, and what it says now
export const open = () => { const [, kind, n] = /^(chat|group)\/(.+)$/.exec(app.here()) || []; return { kind, n, t: kind && T.talks.get(kind === "group" ? `#${n}` : n) }; };
export function show(kind, n, r) { const t = T.talks.get(kind === "group" ? `#${n}` : n); if (!t) return; Object.assign(t, r); T.chats = null; if (app.here() === `${kind}/${n}`) { app.part("#said", said(t)); down(); } }
export async function write(form) {
  const e = form.querySelector("textarea"), text = e.value.trim(), { to, room } = form.dataset; if (!text || sending) return; sending = true; const t = T.talks.get(room ? `#${room}` : to);
  t.said.push({ id: 0, mine: true, text, at: Date.now(), ...(room ? { by: me.name } : {}) }); app.part("#said", said(t)); e.value = ""; grow(e); down(); play("sent");                    // shown at once, sent while it shows
  try { t.said = (room ? (await api("say", { id: room, text })).group : await api("write", { to, text })).said; T.chats = null; app.part("#said", said(t)); } catch (x) { t.said = t.said.filter((m) => m.id); app.part("#said", said(t)); if (!e.value) { e.value = text; grow(e); } toast(x.message); if (x.status === 403 || (room && x.status === 404)) shutOut(room ? "group" : "chat", room || to); } finally { sending = false; }
}
// while a conversation is open, look for an answer every few seconds
setInterval(async () => {
  const { kind, n, t } = open(); if (!t?.said || document.hidden || sending || !me) return;
  try { const x = await api(`${kind}/${encodeURIComponent(n)}`), r = x.group || x, low = innerHeight + scrollY > document.documentElement.scrollHeight - 120; if (sending || app.here() !== `${kind}/${n}`) return; const ids = (x) => x.said.map((m) => m.id).join(), news = ids(r) !== ids(t), seen = r.said.at(-1)?.seen !== t.said.at(-1)?.seen, other = r.no !== t.no || r.name !== t.name || r.people?.length !== t.people?.length; Object.assign(t, r); if (news || seen) app.part("#said", said(t)); if (news && !r.said.at(-1)?.mine && r.said.length > 0) play("got"); if (news && low) down(); if (other) app.draw(true); } catch (e) { if (e.status === 404) shutOut(kind, n); }
}, 5e3);

// one message: a tap (or a long press, where a tap already does something) says what can be done with it
const told = (e) => { const { kind, t } = open(), m = t?.said?.find((x) => x.id === +e.dataset.m); if (!m) return; const who = m.by || t.with, c = code(m.text || ""), mine = m.mine || (kind === "group" && t.own);
  app.sheet(`${shut}<h1>${m.mine ? "Your message" : esc(who)}</h1><p class="quiet quote">${m.slip ? `A slip at ${odds(m.odds)}` : esc(m.text)}</p><ul class="panel rows">${m.slip ? "" : row("card", "Copy", "copy", `data-v="${esc(c || m.text)}"`)}${mine ? row("bin", "Delete", "unsay", `data-m="${m.id}"`, m.mine ? "For everybody" : "You run the group, so you can") : ""}${m.mine ? "" : row("help", `Report ${esc(who)}`, "report", `data-name="${esc(who)}"`)}</ul>`); };
const row = (i, name, does, more, note = "") => `<li><button class="row" data-do="${does}" ${more}>${icon[i]}<span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span></button></li>`, on = (e) => e.target.closest?.("#said .say[data-m]");
// held: the sheet came from a long press, so letting go is not a tap
let hold = 0, held = false; const letGo = () => clearTimeout(hold);
document.addEventListener("pointerdown", (e) => { letGo(); held = false; const m = on(e); if (m && e.isPrimary && !e.button && !e.target.closest("button")) hold = setTimeout(() => { held = true; told(m); }, 480); });
for (const k of ["pointerup", "pointercancel", "scroll"]) addEventListener(k, letGo, { passive: true, capture: true });
document.addEventListener("pointermove", (e) => { if (Math.abs(e.movementX) + Math.abs(e.movementY) > 6) letGo(); }, { passive: true });
document.addEventListener("contextmenu", (e) => { const m = on(e); if (m) { e.preventDefault(); letGo(); if (!held) told(m); held = true; } });
document.addEventListener("click", (e) => { if (held) { held = false; if (on(e)) { e.preventDefault(); e.stopPropagation(); return; } } const m = on(e); if (m?.matches("p") && !e.target.closest("a") && !String(getSelection())) told(m); }, true);
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches?.("#said p.say[data-m]")) told(e.target); });

/* ---------- what the buttons do ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, WHY = ["Asking for money", "Rude or threatening", "Pretending to be someone else", "Something else"];
export const DOES = {
  ...Group.DOES,
  "people-tab"(e) { T.tab = e.dataset.v; app.draw(true); screen.load().then(() => app.draw(true)).catch((x) => { app.draw(true); if (x.status !== 401) toast(x.message); }); },
  async nod(e) {
    const sid = e.dataset.sid, on = e.getAttribute("aria-pressed") !== "true"; if (!need(() => DOES.nod({ dataset: { sid }, getAttribute: () => "false" }))) return;
    const all = [...(T.latest || []), ...(T.feed || []), ...extra()].filter((s) => s.sid === sid), put = (y, n) => { for (const s of all) { s.nodded = y; s.nods = Math.max(0, n(s.nods || 0)); } app.draw(true); }; put(on, (n) => n + (on ? 1 : -1));
    try { const r = await api("nod", { sid, on }); put(on, () => r.nods); } catch (x) { put(!on, (n) => n + (on ? -1 : 1)); toast(x.message); }
  },
  rating() { app.sheet(`${shut}<h1>How ratings work</h1><p class="quiet">Everyone is marked out of 10, from slips they saved before kick-off.</p><ul class="why scale"><li><b>6.0</b><span>Your slips land as often as their odds say they should.</span></li><li><b>Up</b><span>You land more than the odds expected. A long shot that lands lifts you most.</span></li><li><b>Down</b><span>You land less. Missing a safe slip hurts more than missing a long shot.</span></li></ul><p class="fine">It starts after 3 finished slips. Removing a slip that has started doesn't take it out of the rating. A good rating is a record, not a promise.</p><button class="btn" data-do="shut">Got it</button>`); },
  "chat-more"(e) { const n = esc(e.dataset.name); app.sheet(`${shut}<h1>${n}</h1><ul class="panel rows">${row("bin", "Delete this chat", "wipe", `data-name="${n}"`, `Only for you. ${n} keeps theirs`)}${row("help", "Report", "report", `data-name="${n}"`)}${row("off", "Block", "block", `data-name="${n}"`)}</ul>`); },
  async unsay(e) { const { kind, n } = open(), group = kind === "group"; if (!kind) return; e.disabled = true; try { const r = await api("unsay", { msg: +e.dataset.m, ...(group ? { id: n } : { with: n }) }); app.shut(); const y = scrollY; show(kind, n, r.group || r); scrollTo(0, y); toast("Deleted"); } catch (x) { toast(x.message); e.disabled = false; } },
  async wipe(e) { const n = e.dataset.name; try { await api("wipe", { name: n }); T.talks.delete(n); T.chats = null; app.shut(); location.replace("#/chats"); toast("Chat deleted"); } catch (x) { toast(x.message); } },
  message(e) { const name = e.dataset.name; if (need(() => { location.hash = `#/chat/${name}`; })) location.hash = `#/chat/${name}`; },
  report(e) { const n = esc(e.dataset.name); app.sheet(`${shut}<h1>Report ${n}?</h1><p class="quiet">Nod's owner sees why, and the last things ${n} wrote to you or in a group with you. ${n} isn't told.</p><ul class="panel rows">${WHY.map((w) => `<li><button class="row" data-do="report-now" data-name="${n}" data-v="${w}"><b class="grow">${w}</b>${icon.next}</button></li>`).join("")}</ul>`); },
  async "report-now"(e) { const n = e.dataset.name; try { await api("report", { name: n, why: e.dataset.v }); app.sheet(`${shut}<h1>Thank you</h1><p class="quiet">It has been sent. Do you want to block ${esc(n)} too? They won't be able to write to you or find you.</p><button class="btn" data-do="block-now" data-name="${esc(n)}">Block ${esc(n)}</button><div class="links"><button class="link" data-do="shut">No, just report</button></div>`); } catch (x) { toast(x.message); } },
};
let extra = () => []; export const also = (f) => { extra = f; };              // slips other pages are showing
