// PEOPLE: everybody's slips, who picks best, and messages. The server is functions/api/ and people/folk.js.
import { esc, icon, face, ago, badge, odds, plural, slipStand, stand, crest, toast, brief, names } from "./ui.js";
import { legsOf, legRows, slips, nothing } from "./screens.js";
import { api, me, need, follow, pitch, wear } from "./me.js";
import * as Group from "./group.js";
import { play } from "./sound.js";

export const T = { tab: "latest", q: "", latest: null, feed: null, best: null, found: null, chats: null, talks: new Map(), at: {}, hot: null, re: new Map(), find: false };
export const app = { draw() {}, part() {}, sheet() {}, shut() {}, here: () => "" }; export const join = (x) => Object.assign(app, x);
export const forgetAll = () => { Object.assign(T, { latest: null, feed: null, best: null, found: null, chats: null, at: {} }); T.talks.clear(); };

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
// people with a slip today, each in a ring with a piece for every match on it: grey waits, green has landed or is landing, red not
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
export const stale = () => { T.chats = null; }, newest = async () => { try { await fetchList("latest"); } catch { /* the day is there without it */ } };
export const without = () => { T.latest = T.feed = T.best = T.found = T.chats = null; T.at = {}; };

/* ---------- messages ---------- */
const TIME = (t) => new Date(t).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }), DATE = (t) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
const WORD = { won: "Landed", lost: "Missed", void: "Void" }, TONE = { won: "good", lost: "bad", void: "off" };
const SAYS = { made: "made the group", in: "joined", out: "left" }, event = (m) => (m.kind === "name" ? `${m.mine ? "You" : esc(m.by)} named it ${esc(m.text)}` : `${m.mine ? "You" : esc(m.by)} ${SAYS[m.kind]}`);
const line = (m) => (m.kind ? event(m) : m.by && !m.mine ? `${esc(m.by)}: ${m.slip ? `a slip at ${odds(m.odds)}` : esc(m.text)}` : m.slip ? (m.one ? `${m.mine ? "You asked about" : "Asks about"} ${esc(m.one.say)}` : `${m.mine ? "You sent" : "Sent you"} a slip at ${odds(m.odds)}`) : `${m.mine ? "You: " : ""}${esc(m.text)}`);
// the message this one answers
let other = ""; const quoted = (m) => (m.re ? `<span class="re"${m.re.gone ? "" : ` data-re="${m.re.id}"`}><b>${m.re.gone ? "" : m.re.mine ? "You" : esc(m.re.by || other)}</b><span>${m.re.gone ? "That message was deleted" : esc(m.re.text)}</span></span>` : "");
const felt = (m) => (m.felt?.length ? `<span class="felt${m.mine ? " mine_" : ""}">${m.felt.map(([e, n]) => `<button data-do="feel" data-m="${m.id}" data-v="${e}" aria-pressed="${m.my === e}" aria-label="${e}, ${n}">${e}${n > 1 ? `<b>${n}</b>` : ""}</button>`).join("")}</span>` : "");
const tag = (m) => (m.id ? ` data-m="${m.id}" tabindex="0"` : "");
// one pick somebody sent to ask about: the match, the pick, the price, and two quick answers
const pickSay = (m) => { const l = m.one, b = app.board?.(), p = b?.picks.find((x) => x.id === l.id), t = l.result || WORD[m.state] ? m.state : ""; return `<div class="say ask-say${m.mine ? " mine_" : ""}"${tag(m)}>${m.text ? `<p>${esc(m.text)}</p>` : ""}<a href="${p ? `#/match/${esc(l.id)}/${esc(l.bet)}` : `#/s/${esc(m.slip)}`}"><small>${crest(l, "h")}${esc(l.home)} v ${crest(l, "a")}${esc(l.away)}</small><b>${esc(l.say)}</b><span><strong>${odds(l.odds)}</strong>${WORD[t] ? `<em class="${TONE[t]}">${WORD[t]}</em>` : `<small>${esc(l.kickoff.slice(11, 16))}</small>`}</span></a>${!m.mine && Date.parse(l.kickoff) > Date.now() ? `<div><button data-do="verdict" data-m="${m.id}" data-v="I'm in">I'm in</button><button data-do="verdict" data-m="${m.id}" data-v="Not for me">Not for me</button></div>` : ""}</div>`; };
const bubble = (m) => (m.one ? pickSay(m) : m.slip ? (m.legs ? `<a class="say slip-say${m.mine ? " mine_" : ""}"${tag(m)} href="#/s/${esc(m.slip)}"><b>${odds(m.odds)}</b><span>${plural(m.legs, "match", "matches")}${WORD[m.state] ? `<em class="${TONE[m.state]}">${WORD[m.state]}</em>` : ""}</span></a>` : `<p class="say${m.mine ? " mine_" : ""}"${tag(m)}><em>A slip that was removed</em></p>`) : words(m));
// a booking code on its own is something to copy, wherever it is said; a link to something in Nod opens it here
const CODE = /^(?:Code )?([A-Z0-9]{4,12})$/, code = (t) => { const x = CODE.exec(t)?.[1]; return x && (t.startsWith("Code ") || (/\d/.test(x) && /[A-Z]/.test(x))) ? x : ""; };
const words = (m) => { const c = code(m.text), here = location.origin.replace(/[.\\/]/g, "\\$&"); return c ? `<div class="say code-say${m.mine ? " mine_" : ""}"${tag(m)}><small>Booking code</small><b>${c}</b><button data-do="copy" data-v="${c}">Copy</button></div>` : `<p class="say${m.mine ? " mine_" : ""}"${tag(m)}>${quoted(m)}${esc(m.text).replace(new RegExp(`${here}/([sugc])/([A-Za-z0-9_]{3,16})`, "g"), (all, k, id) => `<a href="#/${k === "g" ? "join" : k}/${id}">${all}</a>`)}</p>`; };
export function said(t) {
  other = t.with || ""; let day = "", out = ""; t.said.forEach((m, i) => { const d = DATE(m.at), next = t.said[i + 1], was = t.said[i - 1], last = !next || next.mine !== m.mine || next.by !== m.by || !!next.kind || next.at - m.at > 3e5 || DATE(next.at) !== d; if (d !== day) { out += `<p class="when_">${d === DATE(Date.now()) ? "Today" : d}</p>`; day = d; } if (m.kind) { out += `<p class="when_ event">${event(m)}</p>`; return; } if (m.by && !m.mine && (!was || was.by !== m.by || was.kind || m.at - was.at > 3e5)) out += `<a class="from" href="#/u/${esc(m.by)}">${face(m.by)}${esc(m.by)}</a>`; out += bubble(m) + felt(m) + (last ? `<time class="${m.mine ? "mine_" : ""}">${TIME(m.at)}${m.mine && !next && m.seen ? ", seen" : ""}</time>` : ""); });
  if (t.people) return out + (t.said.some((m) => !m.kind) ? "" : `<div class="nothing small"><h1>${t.people.length > 1 ? "Say something" : "Get your friends in"}</h1><p>${t.people.length > 1 ? "Or tap + to share a slip or a booking code." : "Send them the link and they come straight in."}</p>${t.people.length > 1 ? "" : `<button class="btn" data-do="invite" data-id="${t.id}">Send the link</button>`}</div>`);
  return out || `<div class="nothing small">${face(t.with)}<h1>Say hello</h1><p>Ask ${esc(t.with)} what they like today.</p></div>`;
}
const reBar = () => { const m = T.re.get(app.here()); return m ? `<span><b>${m.mine ? "Answering yourself" : `Answering ${esc(m.by || open().t?.with || "")}`}</b><small>${m.slip ? `A slip at ${odds(m.odds)}` : esc(m.text)}</small></span><button type="button" data-do="un-reply" aria-label="Not an answer">${icon.shut}</button>` : ""; };
const answer = (m) => { const k = app.here(); m ? T.re.set(k, m) : T.re.delete(k); const e = document.getElementById("re"); if (e) e.innerHTML = reBar(); if (m) document.getElementById("text")?.focus(); };
export const compose = (to) => `<form class="compose" data-form="write" ${to}><div id="re">${reBar()}</div><button type="button" class="round more" data-do="attach" aria-label="Share a slip or a booking code">${icon.plus}</button><label class="hide" for="text">Message</label><textarea id="text" rows="1" maxlength="500" placeholder="Message" enterkeyhint="send"></textarea><button class="round" aria-label="Send">${icon.send}</button></form>`;
const chat = (c) => `<li><a class="row" href="#/chat/${esc(c.with)}">${face(c.with)}<span class="grow"><b${c.fresh ? ' class="fresh"' : ""}>${esc(c.with)}</b><small class="cut">${line(c.last)}</small></span><small class="quiet">${ago(c.last.at)}</small></a></li>`;
export const PAGES = {
  ...Group.PAGES,
  chats: { title: "Messages", async load() { if (me) { const r = await api("chats"); T.chats = [...r.chats.map((c) => ({ ...c, at: c.last.at })), ...r.groups].sort((a, c) => c.at - a.at); const n = T.chats.reduce((a, c) => a + (c.quiet ? 0 : c.fresh), 0); if (me && n !== me.mail) wear({ ...me, mail: n }); } }, draw: () => (me ? `<div class="page thin">${T.chats?.length ? `<div class="acts" style="margin:0 0 .75rem"><button class="btn quiet" data-do="new-group">${icon.people}New group</button><a class="btn quiet" href="#/best">${icon.pen}New chat</a></div>` : ""}${T.chats ? (T.chats.length ? `<ul class="panel rows">${T.chats.map((c) => (c.with ? chat(c) : Group.row(c, line))).join("")}</ul>` : `<div class="nothing small"><h1>No messages yet</h1><p>Write to anyone on Nod, or start a group with your friends.</p></div><a class="btn" href="#/best">Write to someone</a><button class="btn quiet" data-do="new-group" style="margin-top:.5rem">Start a group</button>`) : bone(14)}</div>` : `<div class="page thin">${pitch()}</div>`) },
  chat: { title: "Messages", async load(n) { if (!me) return; try { T.talks.set(n, await api(`chat/${encodeURIComponent(n)}`)); } catch (e) { T.talks.set(n, { wrong: e.message }); } if (me.mail) api("me").then((r) => r.me && wear(r.me)).catch(() => {}); setTimeout(down); },
    draw(b, n) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const t = T.talks.get(n); if (!t) return `<div class="page thin chat">${bone(5)}${bone(12)}</div>`; if (t.wrong) return nothing(esc(t.wrong));
      return `<div class="page thin chat"><div class="chat-top"><a${t.with === "nod" ? "" : ` href="#/u/${esc(t.with)}"`}>${face(t.with)}<b>${esc(t.with)}</b></a><button class="round" data-do="chat-more" data-name="${esc(t.with)}" aria-label="More">${icon.more}</button></div><p class="fine guard">${t.with === "nod" ? "This is Nod itself. What you write here reaches the person who makes it." : "Never send money or passwords to anyone here."}</p><div id="said" aria-live="polite">${said(t)}</div>
        ${t.no ? `<div class="compose off_"><p>${esc(t.no)}</p></div>` : compose(`data-to="${esc(t.with)}"`)}</div>`;
    } },
};
export const SCREENS = [screen, { ...PAGES.chats, id: "chats", name: "Chats" }, best];
export const down = () => { if (/^(chat|group)\//.test(app.here())) scrollTo(0, document.documentElement.scrollHeight); };
const grow = (e) => { e.style.height = "auto"; e.style.height = `${Math.min(e.scrollHeight, 140)}px`; };
document.addEventListener("input", (e) => { if (e.target.id === "text") grow(e.target); });
document.addEventListener("keydown", (e) => { if (e.target.id === "text" && e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); } });
document.addEventListener("mousedown", (e) => { if (e.target.closest(".compose button")) e.preventDefault(); });          // the keyboard stays up
let sending = 0, turn = Promise.resolve();            // several can be on their way: they go one after the other
// no longer welcome here: the box you were typing in goes, and the page says why
const shutOut = (kind, n) => PAGES[kind].load(n).then(() => { if (app.here() !== `${kind}/${n}`) return; document.activeElement?.blur(); app.draw(true); }).catch(() => {});
// the conversation on the screen, with one person or a group, and what it says now
export const open = () => { const [, kind, n] = /^(chat|group)\/(.+)$/.exec(app.here()) || []; return { kind, n, t: kind && T.talks.get(kind === "group" ? `#${n}` : n) }; };
export function show(kind, n, r) { const t = T.talks.get(kind === "group" ? `#${n}` : n); if (!t) return; Object.assign(t, r); T.chats = null; if (app.here() === `${kind}/${n}`) { app.part("#said", said(t)); down(); } }
export async function write(form) {
  const e = form.querySelector("textarea"), text = e.value.trim(), { to, room } = form.dataset; if (!text) return; sending++; const t = T.talks.get(room ? `#${room}` : to), k = app.here(), re = T.re.get(k); answer(null);
  const m = { id: 0, mine: true, text, at: Date.now(), ...(re ? { re: { id: re.id, mine: re.mine, by: re.by, text: re.slip ? "A slip" : re.text.slice(0, 90) } } : {}), ...(room ? { by: me.name } : {}) }; t.said.push(m); app.part("#said", said(t)); e.value = ""; grow(e); down(); play("sent");                    // shown at once, sent while it shows
  const go = turn.then(() => (room ? api("say", { id: room, text, re: re?.id }).then((r) => r.group) : api("write", { to, text, re: re?.id }))); turn = go.catch(() => {}); const others = () => t.said.filter((x) => !x.id && x !== m);
  try { const r = await go; t.said = [...r.said, ...others()]; T.chats = null; app.part("#said", said(t)); } catch (x) { t.said = t.said.filter((x) => x !== m); app.part("#said", said(t)); if (!e.value) { e.value = text; grow(e); if (re && app.here() === k) answer(re); } toast(x.message); if (x.status === 403 || (room && x.status === 404)) shutOut(room ? "group" : "chat", room || to); } finally { sending--; }
}
// while a conversation is open, look for an answer every few seconds
setInterval(async () => {
  const { kind, n, t } = open(); if (!t?.said || document.hidden || sending || !me) return;
  try { const x = await api(`${kind}/${encodeURIComponent(n)}`), r = x.group || x, low = innerHeight + scrollY > document.documentElement.scrollHeight - 120; if (sending || app.here() !== `${kind}/${n}`) return; const ids = (x) => x.said.map((m) => m.id).join(), looks = (x) => JSON.stringify(x.said.map((m) => [m.felt, m.my, m.re?.gone])), news = ids(r) !== ids(t), seen = r.said.at(-1)?.seen !== t.said.at(-1)?.seen || looks(r) !== looks(t), other = r.no !== t.no || r.name !== t.name || r.people?.length !== t.people?.length; Object.assign(t, r); if (news || seen) app.part("#said", said(t)); if (news && !r.said.at(-1)?.mine && r.said.length > 0) play("got"); if (news && low) down(); if (other) app.draw(true); } catch (e) { if (e.status === 404) shutOut(kind, n); }
}, 5e3);

// one message: a tap (or a long press, where a tap already does something) says what can be done with it
const FEEL = ["\u{1F44D}", "\u{1F525}", "\u{1F602}", "\u{1F62D}", "\u{1F64F}"], byId = (id) => open().t?.said?.find((x) => x.id === +id);
const told = (e) => { const { kind, t } = open(), m = t?.said?.find((x) => x.id === +e.dataset.m); if (!m) return; const who = m.by || t.with, c = code(m.text || ""), mine = m.mine || (kind === "group" && t.own);
  app.sheet(`${shut}<h1>${m.mine ? "Your message" : esc(who)}</h1><div class="feels" role="group" aria-label="How you feel about it">${FEEL.map((x) => `<button data-do="feel" data-m="${m.id}" data-v="${x}" aria-pressed="${m.my === x}">${x}</button>`).join("")}</div><p class="quiet quote">${m.slip ? `A slip at ${odds(m.odds)}` : esc(m.text)}</p><ul class="panel rows">${row("reply", "Reply", "reply", `data-m="${m.id}"`)}${m.slip ? "" : row("copy", "Copy", "copy", `data-v="${esc(c || m.text)}"`)}${mine ? row("bin", "Delete", "unsay", `data-m="${m.id}"`, m.mine ? "For everybody" : "You run the group, so you can") : ""}${m.mine ? "" : row("help", `Report ${esc(who)}`, "report", `data-name="${esc(who)}"`)}</ul>`); };
const row = (i, name, does, more, note = "") => `<li><button class="row" data-do="${does}" ${more}>${icon[i]}<span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span></button></li>`, on = (e) => e.target.closest?.("#said .say[data-m]");
// held: the sheet came from a long press, so letting go is not a tap
let hold = 0, held = false; const letGo = () => clearTimeout(hold);
// a message pulled to the right is being answered
let pull = null; const loose = () => { if (!pull) return; const { m, d } = pull; pull = null; m.style.translate = ""; m.classList.remove("pulled"); if (d > 44) { held = true; setTimeout(() => { held = false; }, 60); answer(byId(m.dataset.m)); play("open"); } };
document.addEventListener("pointerdown", (e) => { letGo(); held = false; const m = on(e); if (m && e.isPrimary && !e.button && !m.closest(".off_") && document.getElementById("text")) pull = { m, x: e.clientX, y: e.clientY, d: 0 }; if (m && e.isPrimary && !e.button && !e.target.closest("button")) hold = setTimeout(() => { pull = null; held = true; told(m); }, 480); });
document.addEventListener("pointermove", (e) => { if (!pull) return; const d = e.clientX - pull.x; if (!pull.d && Math.abs(e.clientY - pull.y) > Math.abs(d)) { if (Math.abs(e.clientY - pull.y) > 8) pull = null; return; } if (d < 8) { if (pull.d) { pull.d = 0; pull.m.style.translate = ""; } return; } letGo(); pull.d = d; pull.m.classList.toggle("pulled", d > 44); pull.m.style.translate = `${Math.min(64, d * .8)}px`; }, { passive: true });
for (const k of ["pointerup", "pointercancel"]) addEventListener(k, loose, { passive: true, capture: true });
for (const k of ["pointerup", "pointercancel", "scroll"]) addEventListener(k, letGo, { passive: true, capture: true });
document.addEventListener("pointermove", (e) => { if (Math.abs(e.movementX) + Math.abs(e.movementY) > 6) letGo(); }, { passive: true });
document.addEventListener("contextmenu", (e) => { const m = on(e); if (m) { e.preventDefault(); letGo(); if (!held) told(m); held = true; } });
document.addEventListener("click", (e) => { if (held) { held = false; if (on(e)) { e.preventDefault(); e.stopPropagation(); return; } } const m = on(e), q = e.target.closest?.(".re[data-re]"); if (q) { const x = document.querySelector(`#said .say[data-m="${q.dataset.re}"]`); if (x) { x.scrollIntoView({ block: "center", behavior: "smooth" }); x.classList.remove("found_"); void x.offsetWidth; x.classList.add("found_"); } return; } if (m?.matches("p") && !e.target.closest("a") && !String(getSelection())) told(m); }, true);
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches?.("#said p.say[data-m]")) told(e.target); });

/* ---------- what the buttons do ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, WHY = ["Asking for money", "Rude or threatening", "Pretending to be someone else", "Something else"];
export const DOES = {
  ...Group.DOES,
  async verdict(e) { const { kind, n, t } = open(); if (!t) return; e.disabled = true; try { const r = await api(kind === "group" ? "say" : "write", { ...(kind === "group" ? { id: n } : { to: n }), text: e.dataset.v, re: +e.dataset.m }); Object.assign(t, r.group || r); T.chats = null; app.part("#said", said(t)); down(); play("sent"); } catch (x) { toast(x.message); e.disabled = false; } },
  reply(e) { const m = byId(e.dataset.m); app.shut(); if (m) setTimeout(() => answer(m)); }, "un-reply": () => answer(null),
  "seek-who"() { T.find = !(T.find || T.q); if (!T.find) { T.q = ""; T.found = null; } app.draw(); if (T.find) document.getElementById("who")?.focus(); },
  async feel(e) { const { kind, n, t } = open(), id = +e.dataset.m, m = byId(id); if (!m) return; const v = m.my === e.dataset.v ? null : e.dataset.v; app.shut(); try { const r = await api("feel", { msg: id, e: v, ...(kind === "group" ? { id: n } : { with: n }) }), y = scrollY; Object.assign(t, r.group || r); if (app.here() === `${kind}/${n}`) { app.part("#said", said(t)); scrollTo(0, y); } } catch (x) { toast(x.message); } },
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
