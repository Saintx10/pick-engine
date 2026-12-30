// PEOPLE: everybody's slips, who picks best, and messages. The server is functions/api/ and people/folk.js.
import { esc, icon, face, ago, badge, odds, plural, slipStand, toast, brief, names } from "./ui.js";
import { legsOf, stripOf, nothing } from "./screens.js";
import { api, me, need, follow, pitch, wear } from "./me.js";

const T = { tab: "latest", q: "", latest: null, feed: null, best: null, found: null, chats: null, talks: new Map(), at: {} };
const app = { draw() {}, part() {}, sheet() {}, shut() {}, here: () => "" }; export const join = (x) => Object.assign(app, x);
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
const bone = (h) => `<div class="bone" style="height:${h}rem"></div>`, note = (t) => `<p class="quiet note">${t}</p>`;
const cards = (b, l, none) => (l ? (l.length ? `<ul class="cards">${l.map((s) => card(b, s, s.by)).join("")}</ul>` : none) : bone(9) + bone(9));
const folk = (l, none) => (l ? (l.length ? `<ul class="panel rows">${l.map(person).join("")}</ul>` : none) : bone(14));

/* ---------- the screen ---------- */
const TABS = [["latest", "Everyone"], ["feed", "Following"], ["best", "Top rated"]];
const list = (b) => (T.q ? folk(T.found, note("Nobody has that name"))
  : T.tab === "best" ? `<p class="quiet note">Out of 10, from finished slips. ${me?.toRate ? `${plural(me.toRate, "more finished slip")} and you get yours.` : ""} <button class="link in" data-do="rating">How it works</button></p>${folk(T.best, note("Nobody yet"))}`
  : T.tab === "feed" ? (me ? cards(b, T.feed, `<div class="nothing small"><h1>${me.follows ? "Quiet so far" : "Follow someone"}</h1><p>${me.follows ? "Their next slip shows up here, and you get an alert." : "Their slips show up here, and you get an alert when they save one."}</p></div>${me.follows ? "" : `<button class="btn quiet" data-do="people-tab" data-v="best">See who picks best</button>`}`) : pitch())
  : cards(b, T.latest, `<div class="nothing small"><h1>Be the first</h1><p>Save a slip and it shows up here for everyone.</p></div><a class="btn" href="#/tailor">Make a slip</a>`));
export const screen = {
  id: "people", name: "People",
  draw: (b) => `<div class="page thin"><label class="search">${icon.find}<span class="hide">Find someone by name</span><input id="who" type="search" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Find someone by name" value="${esc(T.q)}"></label>
    <div class="tabs three" role="group" aria-label="Whose slips"${T.q ? " hidden" : ""}>${TABS.map(([k, n]) => `<button data-do="people-tab" data-v="${k}" aria-pressed="${k === T.tab}">${n}</button>`).join("")}</div><div id="folk">${list(b)}</div></div>`,
  async load() {
    const k = T.tab; if (k === "feed" && !me) return; if (T[k] && Date.now() - (T.at[k] || 0) < 2e4) return; T.at[k] = Date.now();
    try { const r = await api({ latest: "latest", feed: "feed", best: "best" }[k]); T[k] = r.slips || r.people; } catch (e) { T.at[k] = 0; T[k] ||= []; throw e; }
  },
};
let asked = 0;
export async function look(q, b) {
  const n = ++asked; T.q = q.trim(); T.found = null; document.querySelector(".tabs.three").hidden = !!T.q; app.part("#folk", list(b)); if (!T.q) return;
  await new Promise((r) => setTimeout(r, 220)); if (n !== asked) return; try { const r = await api(`find?q=${encodeURIComponent(T.q)}`); if (n === asked) { T.found = r.people; app.part("#folk", list(b)); } } catch (e) { toast(e.message); }
}
// one change, everywhere it shows
export function changed(name, on) { for (const l of [T.best, T.found]) l?.forEach((p) => { if (p.name === name) { p.following = on; p.followers += on ? 1 : -1; } }); T.feed = null; T.at.feed = 0; }
export const without = () => { T.latest = T.feed = T.best = T.found = T.chats = null; T.at = {}; };

/* ---------- messages ---------- */
const TIME = (t) => new Date(t).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }), DATE = (t) => new Date(t).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
const WORD = { won: "Landed", lost: "Missed", void: "Void" }, TONE = { won: "good", lost: "bad", void: "off" };
const line = (m) => (m.slip ? `${m.mine ? "You sent" : "Sent you"} a slip at ${odds(m.odds)}` : `${m.mine ? "You: " : ""}${esc(m.text)}`);
const bubble = (m) => (m.slip ? (m.legs ? `<a class="say slip-say${m.mine ? " mine_" : ""}" href="#/s/${esc(m.slip)}"><b>${odds(m.odds)}</b><span>${plural(m.legs, "match", "matches")}${WORD[m.state] ? `<em class="${TONE[m.state]}">${WORD[m.state]}</em>` : ""}</span></a>` : `<p class="say${m.mine ? " mine_" : ""}"><em>A slip that was removed</em></p>`) : `<p class="say${m.mine ? " mine_" : ""}">${esc(m.text)}</p>`);
function said(t) {
  let day = "", out = ""; t.said.forEach((m, i) => { const d = DATE(m.at), next = t.said[i + 1], last = !next || next.mine !== m.mine || next.at - m.at > 3e5 || DATE(next.at) !== d; if (d !== day) { out += `<p class="when_">${d === DATE(Date.now()) ? "Today" : d}</p>`; day = d; } out += bubble(m) + (last ? `<time class="${m.mine ? "mine_" : ""}">${TIME(m.at)}${m.mine && !next && m.seen ? ", seen" : ""}</time>` : ""); });
  return out || `<div class="nothing small">${face(t.with)}<h1>Say hello</h1><p>Ask ${esc(t.with)} what they like today.</p></div>`;
}
export const PAGES = {
  chats: { title: "Messages", async load() { if (me) { T.chats = (await api("chats")).chats; const n = T.chats.reduce((a, c) => a + c.fresh, 0); if (me && n !== me.mail) wear({ ...me, mail: n }); } }, draw: () => (me ? `<div class="page thin"><h1 class="title">Messages</h1>${T.chats ? (T.chats.length ? `<ul class="panel rows">${T.chats.map((c) => `<li><a class="row" href="#/chat/${esc(c.with)}">${face(c.with)}<span class="grow"><b${c.fresh ? ' class="fresh"' : ""}>${esc(c.with)}</b><small class="cut">${line(c.last)}</small></span><small class="quiet">${ago(c.last.at)}</small></a></li>`).join("")}</ul>` : `<div class="nothing small"><h1>No messages yet</h1><p>Follow someone, then ask them for a tip.</p></div><a class="btn" href="#/people">Find people</a>`) : bone(14)}</div>` : `<div class="page thin">${pitch()}</div>`) },
  chat: { title: "Messages", async load(n) { if (!me) return; try { T.talks.set(n, await api(`chat/${encodeURIComponent(n)}`)); } catch (e) { T.talks.set(n, { wrong: e.message }); } if (me.mail) api("me").then((r) => r.me && wear(r.me)).catch(() => {}); setTimeout(down); },
    draw(b, n) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const t = T.talks.get(n); if (!t) return `<div class="page thin chat">${bone(5)}${bone(12)}</div>`; if (t.wrong) return nothing(esc(t.wrong));
      return `<div class="page thin chat"><div class="chat-top"><a href="#/u/${esc(t.with)}">${face(t.with)}<b>${esc(t.with)}</b></a><button class="link" data-do="report" data-name="${esc(t.with)}">Report</button></div><p class="fine guard">Never send money, passwords or codes to anyone here.</p><div id="said" aria-live="polite">${said(t)}</div>
        ${t.no ? `<div class="compose off_"><p>${esc(t.no)}</p>${t.why === "follow" ? `<button class="mini" data-do="follow" data-name="${esc(t.with)}" aria-pressed="false">Follow</button>` : ""}</div>` : `<form class="compose" data-form="write" data-to="${esc(t.with)}"><label class="hide" for="text">Message</label><textarea id="text" rows="1" maxlength="500" placeholder="Message" enterkeyhint="send"></textarea><button class="round" aria-label="Send">${icon.send}</button></form>`}</div>`;
    } },
};
const down = () => { if (/^chat\//.test(app.here())) scrollTo(0, document.documentElement.scrollHeight); };
const grow = (e) => { e.style.height = "auto"; e.style.height = `${Math.min(e.scrollHeight, 140)}px`; };
document.addEventListener("input", (e) => { if (e.target.id === "text") grow(e.target); });
document.addEventListener("keydown", (e) => { if (e.target.id === "text" && e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); } });
document.addEventListener("mousedown", (e) => { if (e.target.closest(".compose button")) e.preventDefault(); });          // the keyboard stays up
let sending = false;
export async function write(form) {
  const e = form.querySelector("textarea"), text = e.value.trim(), to = form.dataset.to; if (!text || sending) return; sending = true; const t = T.talks.get(to);
  t.said.push({ id: 0, mine: true, text, at: Date.now() }); app.part("#said", said(t)); e.value = ""; grow(e); down();                    // shown at once, sent while it shows
  try { t.said = (await api("write", { to, text })).said; app.part("#said", said(t)); } catch (x) { t.said = t.said.filter((m) => m.id); app.part("#said", said(t)); if (!e.value) { e.value = text; grow(e); } toast(x.message); if (x.status === 403) PAGES.chat.load(to).then(() => app.draw(true)).catch(() => {}); } finally { sending = false; }
}
// while a conversation is open, look for an answer every few seconds
setInterval(async () => {
  const n = /^chat\/(.+)$/.exec(app.here())?.[1], t = n && T.talks.get(n); if (!t?.said || document.hidden || sending || !me) return;
  try { const r = await api(`chat/${encodeURIComponent(n)}`), low = innerHeight + scrollY > document.documentElement.scrollHeight - 120; if (sending || app.here() !== `chat/${n}`) return; const news = r.said.at(-1)?.id !== t.said.at(-1)?.id, seen = r.said.at(-1)?.seen !== t.said.at(-1)?.seen, open = r.no !== t.no; Object.assign(t, r); if (news || seen) app.part("#said", said(t)); if (news && low) down(); if (open) app.draw(true); } catch { /* the next look */ }
}, 5e3);

/* ---------- what the buttons do ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, WHY = ["Asking for money", "Rude or threatening", "Pretending to be someone else", "Something else"];
export const DOES = {
  "people-tab"(e) { T.tab = e.dataset.v; app.draw(true); screen.load().then(() => app.draw(true)).catch((x) => { app.draw(true); if (x.status !== 401) toast(x.message); }); },
  async nod(e) {
    const sid = e.dataset.sid, on = e.getAttribute("aria-pressed") !== "true"; if (!need(() => DOES.nod({ dataset: { sid }, getAttribute: () => "false" }))) return;
    const all = [...(T.latest || []), ...(T.feed || []), ...extra()].filter((s) => s.sid === sid), put = (y, n) => { for (const s of all) { s.nodded = y; s.nods = Math.max(0, n(s.nods || 0)); } app.draw(true); }; put(on, (n) => n + (on ? 1 : -1));
    try { const r = await api("nod", { sid, on }); put(on, () => r.nods); } catch (x) { put(!on, (n) => n + (on ? -1 : 1)); toast(x.message); }
  },
  rating() { app.sheet(`${shut}<h1>How ratings work</h1><p class="quiet">Everyone is marked out of 10, from slips they saved before kick-off.</p><ul class="why scale"><li><b>6.0</b><span>Your slips land as often as their odds say they should.</span></li><li><b>Up</b><span>You land more than the odds expected. A long shot that lands lifts you most.</span></li><li><b>Down</b><span>You land less. Missing a safe slip hurts more than missing a long shot.</span></li></ul><p class="fine">It starts after 3 finished slips. Removing a slip that has started doesn't take it out of the rating. A good rating is a record, not a promise.</p><button class="btn" data-do="shut">Got it</button>`); },
  message(e) { const name = e.dataset.name; if (need(() => { location.hash = `#/chat/${name}`; })) location.hash = `#/chat/${name}`; },
  report(e) { const n = esc(e.dataset.name); app.sheet(`${shut}<h1>Report ${n}?</h1><p class="quiet">Nod's owner sees why, and the last messages ${n} sent you. ${n} isn't told.</p><ul class="panel rows">${WHY.map((w) => `<li><button class="row" data-do="report-now" data-name="${n}" data-v="${w}"><b class="grow">${w}</b>${icon.next}</button></li>`).join("")}</ul>`); },
  async "report-now"(e) { const n = e.dataset.name; try { await api("report", { name: n, why: e.dataset.v }); app.sheet(`${shut}<h1>Thank you</h1><p class="quiet">It has been sent. Do you want to block ${esc(n)} too? They won't be able to write to you or find you.</p><button class="btn" data-do="block-now" data-name="${esc(n)}">Block ${esc(n)}</button><div class="links"><button class="link" data-do="shut">No, just report</button></div>`); } catch (x) { toast(x.message); } },
};
let extra = () => []; export const also = (f) => { extra = f; };              // slips other pages are showing
