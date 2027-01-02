// YOU AND YOUR PEOPLE: the profile (always optional), following, sending slips, and how the app looks. The server is functions/api/.
import { esc, icon, face, setPics, ago, badge, odds, plural, day, slipStand, share, toast, store, time, names } from "./ui.js";
import { leg } from "./names.js";
import { slips, slipKey, legsOf, stripOf, linesOf, keepSlip, nothing } from "./screens.js";
import { ticketHTML } from "./ticket.js";
import { book } from "./climb.js";
import * as Alerts from "./alerts.js";
import { beat } from "./pulse.js";
import { saved } from "./nudge.js";
import * as Folk from "./people.js";
import { card, rate, record } from "./people.js";
import { badge as groupBadge } from "./group.js";
import { sound, now, loved } from "./sound.js";
import { MOODS } from "./tunes.js";

/* ---------- asking the server ---------- */
export async function api(path, body) {
  let r; try { r = await fetch(`/api/${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}); } catch { throw Object.assign(new Error("No connection"), { status: 0 }); }
  let x; try { x = await r.json(); } catch { throw Object.assign(new Error(location.host.endsWith(".workers.dev") ? "Profiles are at nodpicks.pages.dev" : "Something went wrong. Try again."), { status: r.status }); }
  if (!r.ok) { if (r.status === 401 && me) { me = null; store.set("me", null); app.badge(); app.draw(); } throw Object.assign(new Error(x.error || "Something went wrong. Try again."), { status: r.status }); }
  return x;
}
export let me = store.get("me", null);                      // remembered, so the screen is right before the server answers
const app = { ask() {}, welcome() {}, draw() {}, load() {}, badge() {}, sheet() {}, shut() {}, board: () => null }; export const join = (x) => { Object.assign(app, x); Folk.join(x); };
export const wear = (x) => { me = x; store.set("me", x); app.badge(); };
// The password is stretched on the phone, so the server (and whoever might read it) never sees it.
async function stretch(name, password) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(password.normalize("NFKC")), "PBKDF2", false, ["deriveBits"]), b = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(`nod.${name.toLowerCase()}`), iterations: 6e5 }, k, 256);
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}

/* ---------- keeping the phone and the profile the same ---------- */
const bets = (s) => s.legs.map((l) => [l.id, l.bet]), fresh = (s) => s.day === app.board()?.day && s.legs.every((l) => Date.parse(l.kickoff) > Date.now()), away = new Set();
const mark = (key, x) => { const k = slips.get(), s = k.find((z) => slipKey(z) === key); if (s) { Object.assign(s, x); slips.set(k); } return s; };
let busy = null;
export const sync = () => (busy ||= tidy().catch(() => {}).finally(() => { busy = null; }));
async function tidy() {
  if (!me) return; const a = await api("slips"), there = new Map(a.slips.map((s) => [slipKey(s), s])), k = slips.get().filter((s) => !(s.mine && a.slips.length < 200 && !there.has(slipKey(s)))), here = new Set(k.map(slipKey)), old = [];
  for (const s of k) { const t = there.get(slipKey(s)); if (t) { s.sid = t.sid; s.mine = true; s.legs.forEach((l) => { const z = t.legs.find((y) => y.id === l.id && y.bet === l.bet); if (z) { l.say = z.say; if (z.ht) l.ht = z.ht; } if (z?.result) { l.result ||= z.result; l.final ||= z.final; } }); } }
  for (const [key, t] of there) if (!here.has(key) && !away.has(key)) k.push({ ...t, mine: true });
  k.sort((x, y) => (y.made || 0) - (x.made || 0) || y.day.localeCompare(x.day)); slips.set(k);
  for (const s of k) if (!s.mine) { if (fresh(s)) { try { const r = await api("slips", { legs: bets(s) }); mark(slipKey(s), { sid: r.slip.sid, mine: true, made: r.slip.made }); } catch (e) { if (e.status === 409) old.push(s); else throw e; } } else old.push(s); }
  if (old.length) { const r = await api("old", { slips: old.slice(0, 60) }); old.slice(0, 60).forEach((s, i) => { if (r.sids[i]) mark(slipKey(s), { sid: r.sids[i], mine: true }); }); }
  let c = null; try { c = JSON.parse(a.state)?.climbs; } catch { /* none yet */ }
  const mineC = book.get(); if (c?.list && c.at > mineC.at) store.set("climbs", c); else if (mineC.list.length && mineC.at > (c?.at || 0)) await api("state", { state: { climbs: mineC } });
  app.draw();
}
slips.kept = (s) => {
  beat("slip");
  setTimeout(() => app.ask(saved() || (Alerts.worth() ? Alerts.question() : "")), 350);
  if (me && fresh(s)) api("slips", { legs: bets(s) }).then((r) => mark(slipKey(s), { sid: r.slip.sid, mine: true, made: r.slip.made })).catch(() => {}); else watch(s);
};
// without a profile the phone itself follows its slips: each gets an address, and the phone asks to hear about it
const watch = async (s) => { if (me || !Alerts.on()) return; try { const sid = await address(s); if (sid) await Alerts.follow(sid); } catch { /* then without alerts */ } };
const watchAll = async () => { for (const s of slips.get().filter((x) => x.legs.some((l) => !l.result)).slice(0, 20)) await watch(s); for (const c of book.get().list.filter((x) => !x.end)) { const r = c.rungs.at(-1); if (r && r.legs.some((l) => !l.result)) await climbing(r); } };
// a step of a climb is followed apart from the profile: it is nobody's business but yours
export async function climbing(r) { if (!Alerts.on() || !r.legs.every((l) => Date.parse(l.kickoff) > Date.now())) return; try { const x = (await api("share", { legs: bets(r), apart: true })).slip; await Alerts.follow(x.sid, "climb"); return x.sid; } catch { return null; } }
let later; book.changed = (b) => { if (!me) return; clearTimeout(later); later = setTimeout(() => api("state", { state: { climbs: b } }).catch(() => {}), 800); };
// the slip's own address. Made without a profile too.
export async function address(s) {
  if (s.sid) return s.sid; const key = slipKey(s); let sid = null;
  if (fresh(s)) sid = (await api("share", { legs: bets(s) })).slip.sid; else if (me) sid = (await api("old", { slips: [s] })).sids[0];
  if (sid) mark(key, { sid, ...(me ? { mine: true } : {}) }); return sid;
}
export async function shareSlip(s) {
  let sid = null; try { sid = await address(s); } catch { /* then the long address, which needs no server */ }
  const words = s.legs.map((l) => `${l.say} (${odds(l.odds)})\n${l.home} v ${l.away}, ${time(l.kickoff)}`).join("\n\n");
  return share("Nod slip", `Nod, ${day(s.day)}\n\n${words}\n\nTotal ${odds(s.odds)}`, sid ? `${location.origin}/s/${sid}` : `${location.origin}/#/slip/${s.day}/${s.legs.map((l) => `${l.id}.${l.bet}`).join(",")}`);
}
export function forget(key) {
  const k = slips.get(), i = k.findIndex((s) => slipKey(s) === key); if (i < 0) return; const [s] = k.splice(i, 1); slips.set(k); away.add(key); app.draw();
  const drop = () => { if (away.has(key) && !s.mine && s.sid) Alerts.unfollow(s.sid); if (away.delete(key) && me && s.sid && s.mine) fetch("/api/drop", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sid: s.sid }) }).catch(() => {}); }, t = setTimeout(drop, 5200); addEventListener("pagehide", drop, { once: true });
  toast(me && s.mine && s.legs.some((l) => l.kickoff && Date.parse(l.kickoff) < Date.now()) ? "Removed. Your rating still counts it." : "Removed", ["Undo", () => { clearTimeout(t); away.delete(key); const z = slips.get(); z.splice(Math.min(i, z.length), 0, s); slips.set(z); app.draw(); }]);
}

/* ---------- the sheets: a profile, sending, small questions ---------- */
let then = null;                                            // what the person was about to do before being asked to sign in
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, box = (id, name, more, note = "") => `<label class="field"><span>${name}${note ? `<small class="quiet">${note}</small>` : ""}</span><input id="${id}" name="${id}" ${more}></label>`;
const secret = (id, name, auto, note) => `<label class="field"><span>${name}${note ? `<small class="quiet">${note}</small>` : ""}</span><span class="in"><input id="${id}" name="${id}" type="password" autocomplete="${auto}" minlength="${auto === "new-password" ? 8 : 1}" maxlength="100" required><button type="button" data-do="peek" aria-label="Show what I type">${icon.eye}</button></span></label>`;
const NAME = `autocomplete="username" autocapitalize="none" autocorrect="off" spellcheck="false" minlength="3" maxlength="16" pattern="[A-Za-z0-9_]{3,16}" title="3 to 16 letters, numbers or _" required`;
const FORMS = {
  join: () => `<h1>Create a profile</h1><p class="quiet">Follow your mates, see their slips, send them yours. Your slips come with you to any phone.</p><form data-form="join">${box("name", "Name", NAME, "Letters, numbers, _")}${secret("pass", "Password", "new-password", "8 or more")}<p class="wrong" role="alert"></p><button class="btn">Create profile</button><p class="fine">By creating one you say you are 18 or older. People can see your name, the slips you save and your rating; you can hide them any time. No email, no phone number.</p></form><div class="links"><button class="link" data-do="ask-in">I already have one</button></div>`,
  in: () => `<h1>Sign in</h1><p class="quiet">Your slips and your people come right back.</p><form data-form="in">${box("name", "Name", NAME)}${secret("pass", "Password", "current-password")}<p class="wrong" role="alert"></p><button class="btn">Sign in</button></form><div class="links"><button class="link" data-do="ask-join">Create a profile</button><button class="link" data-do="ask-reset">Forgot password</button></div>`,
  reset: () => `<h1>Forgot password</h1><p class="quiet">Use the recovery code you saved. Without one the password can't be brought back, because Nod never knew it.</p><form data-form="reset">${box("name", "Name", NAME)}${box("code", "Recovery code", `autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="24" placeholder="XXXX-XXXX-XXXX-XXXX" required`)}${secret("pass", "New password", "new-password", "8 or more")}<p class="wrong" role="alert"></p><button class="btn">Save and sign in</button></form>`,
  password: () => `<h1>Change password</h1><form data-form="password"><input class="hide" autocomplete="username" value="${esc(me.name)}" tabindex="-1" aria-hidden="true" readonly>${secret("old", "Password now", "current-password")}${secret("pass", "New password", "new-password", "8 or more")}<p class="wrong" role="alert"></p><button class="btn">Change it</button><p class="fine">Other phones will be signed out.</p></form>`,
  name: () => `<h1>Change your name</h1><p class="quiet">Your slips, chats and rating stay with you. Links to the old name lead to you for 60 days, and nobody else can take it. Once a week at most.</p><form data-form="name">${box("name", "New name", `${NAME.replace("username", "off")} value="${esc(me.name)}"`, "Letters, numbers, _")}${secret("pass", "Your password", "current-password")}<p class="wrong" role="alert"></p><button class="btn">Change it</button><p class="fine">You sign in with the new name from now on. The password stays the same.</p></form>`,
  leave: () => `<h1>Delete your profile?</h1><p class="quiet">Your name, slips and followers are erased for good. This can't be undone.</p><form data-form="leave"><input class="hide" autocomplete="username" value="${esc(me.name)}" tabindex="-1" aria-hidden="true" readonly>${secret("pass", "Password", "current-password")}<p class="wrong" role="alert"></p><button class="btn">Delete for good</button></form>`,
};
export const dropped = () => { then = null; };              // the sheet was closed: whatever was waiting for a profile is off
const askFor = (f) => { app.sheet(shut + FORMS[f]()); };
const EASY = /^(.)\1+$|^(?:12345678|123456789|1234567890|password|password1|qwertyui|qwerty123|iloveyou|football)$/i;
export async function submit(form) {
  const f = form.dataset.form, d = Object.fromEntries(new FormData(form)), wrong = form.querySelector(".wrong"), go = form.querySelector(".btn:not([type=button])"), said = go.textContent; if (go.disabled) return; wrong.textContent = "";
  const name = (d.name ?? me?.name ?? "").trim(), old = f === "in" || f === "leave" || f === "name";
  if (!old && d.pass.length < 8) { wrong.textContent = "The password needs 8 letters or more"; return; }
  if (!old && (EASY.test(d.pass) || d.pass.toLowerCase() === name.toLowerCase())) { wrong.textContent = "That password is too easy to guess"; return; }
  go.disabled = true; go.textContent = "One moment";
  try {
    if (f === "password") { await api("password", { old: await stretch(name, d.old), key: await stretch(name, d.pass) }); app.shut(); toast("Password changed"); return; }
    if (f === "name") { const [was, key] = await Promise.all([stretch(me.name, d.pass), stretch(name, d.pass)]), r = await api("name", { name, old: was, key }); wear(r.me); P.at = 0; seen.clear(); Folk.without(); await facesNow(); app.shut(); app.draw(); toast(`You are ${r.me.name} now`); return; }
    if (f === "leave") { await api("delete", { key: await stretch(name, d.pass) }); gone(); app.shut(); location.hash = "#/today"; toast("Your profile is deleted"); return; }
    const r = await api(f, { name, key: await stretch(name, d.pass), ...(f === "reset" ? { code: d.code } : {}) }); const t = then; then = null; wear(r.me); clear(); app.shut(); toast(f === "join" ? `Welcome, ${r.me.name}` : `Welcome back, ${r.me.name}`); sync(); app.draw(); app.load(); Alerts.renew(); if (t) t(); else app.welcome();
  } catch (e) { wrong.textContent = e.message; } finally { if (go.isConnected) { go.disabled = false; go.textContent = said; } }
}
const gone = () => { wear(null); clear(); slips.set(slips.get().filter((s) => !s.mine)); store.set("climbs", { at: 0, list: [] }); store.set("together", { climbs: [], asked: [] }); };
export const need = (f) => { if (me) return true; then = f; askFor("join"); return false; };

/* ---------- sending a slip ---------- */
const ASKS = ["What do you think about this?", "Are you on this?", "Talk me out of it", "This one. Trust me.", "Too risky?"];
const S = { go: null, verb: "Send to", but: new Set(), to: new Set(), q: "", found: null, circle: null, rooms: [] };       // a group is "#" and its id
export function send(slip) {
  if (!need(() => send(slip))) return; whom({ title: "Send to", note: `${plural(slip.legs.length, "match", "matches")} at ${odds(slip.odds)}. To people, or a whole group.`, verb: "Send to", rooms: true,
    async go(to) { const sid = await address(slip); if (!sid) throw new Error("That slip can't be sent any more"); const who = to.filter((x) => x[0] !== "#"); for (const x of to) if (x[0] === "#") await api("say", { id: x.slice(1), sid }); if (who.length) await api("send", { sid, to: who }); app.shut(); toast(to.length === 1 ? `Sent to ${called(to[0])}` : `Sent to ${to.length}`); app.draw(); } });
}
// choose people: whoever you follow, whoever follows you, whoever you write with, or anyone by name. `but`: not these; `go`: what happens then
export function whom({ title, note, verb, go, rooms = false, one = false, but = new Set(), more = "", top = "" }) { Object.assign(S, { go, verb, but, one, q: "", found: null, circle: null, rooms: [] }); S.to.clear(); app.sheet(`${shut}<h1>${title}</h1><p class="quiet">${note}</p>${top}<label class="search">${icon.find}<span class="hide">Find someone</span><input id="to" type="search" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Find someone by name"></label><div id="people">${peopleHTML()}</div>${one ? "" : `<button class="btn" data-do="send-now" style="margin-top:1rem" disabled>Pick someone</button>`}${more}`); Promise.all([api("circle"), api("chats")]).then(([c, { groups, chats }]) => { S.rooms = rooms ? groups : []; S.circle = [...new Map([...chats.map((x) => ({ name: x.with })), ...c.follows, ...c.followers].filter((p) => p.name !== "nod" && !but.has(p.name)).map((p) => [p.name, p])).values()]; paint(); }).catch((e) => { S.circle = []; paint(e.message); }); }
const peopleHTML = (wrong) => { if (wrong) return `<p class="quiet">${esc(wrong)}</p>`; const l = S.q ? S.found : S.circle; if (!l) return `<div class="bone" style="height:7rem"></div>`; const rooms = S.q ? S.rooms.filter((g) => g.name.toLowerCase().includes(S.q.toLowerCase())) : S.rooms, all = [...l, ...(S.q ? [] : [...S.to].filter((n) => n[0] !== "#" && !l.some((p) => p.name === n)).map((name) => ({ name })))]; return all.length || rooms.length ? `<ul class="panel rows">${rooms.map((g) => `<li><label class="row">${groupBadge(g)}<span class="grow"><b>${esc(g.name)}</b><small>${plural(g.people, "person", "people")}</small></span><input class="switch" type="checkbox" role="switch" data-to="#${g.id}"${S.to.has(`#${g.id}`) ? " checked" : ""}></label></li>`).join("")}${all.map((p) => S.one ? `<li><button class="row" data-do="pick-one" data-name="${esc(p.name)}">${face(p.name)}<b class="grow">${esc(p.name)}</b>${icon.next}</button></li>` : `<li><label class="row">${face(p.name)}<b class="grow">${esc(p.name)}</b><input class="switch" type="checkbox" role="switch" data-to="${esc(p.name)}"${S.to.has(p.name) ? " checked" : ""}></label></li>`).join("")}</ul>` : `<p class="quiet">${S.q ? "Nobody has that name" : "Find someone by name, or send them a link."}</p>`; };
const paint = (wrong) => { const e = document.getElementById("people"); if (e) e.innerHTML = peopleHTML(wrong); };
const called = (x) => (x[0] === "#" ? S.rooms.find((g) => g.id === x.slice(1))?.name || "the group" : x);
export function pick(name, on) { on ? S.to.add(name) : S.to.delete(name); const g = document.querySelector("[data-do=send-now]"); g.disabled = !S.to.size; g.textContent = !S.to.size ? "Pick someone" : `${S.verb} ${S.to.size === 1 ? called([...S.to][0]) : S.to.size}`; }
let asked = 0;
export async function look(q, where) { const n = ++asked; q = q.trim(); if (where === "to") { S.q = q; S.found = null; paint(); } await new Promise((r) => setTimeout(r, 250)); if (n !== asked) return; if (where === "to" && !q) return; try { const r = await api(`find?q=${encodeURIComponent(q)}`); if (n !== asked) return; if (where === "to") { S.found = r.people.filter((p) => p.name !== me?.name && !S.but.has(p.name)); paint(); } } catch (e) { if (where === "to") paint(e.message); else toast(e.message); } }

/* ---------- pages: you, someone else, one slip ---------- */
const P = { notes: null, inbox: null, at: 0, circle: null, tab: "friends" }, seen = new Map();       // what the server last said
const clear = () => { Object.assign(P, { notes: null, inbox: null, at: 0, circle: null }); seen.clear(); Folk.forgetAll(); };
export const youTab = (t) => { P.tab = t; };
export const follow = (p) => `<button class="mini${p.following ? " on" : ""}" data-do="follow" data-name="${esc(p.name)}" aria-pressed="${!!p.following}">${p.following ? "Following" : "Follow"}</button>`;
const section = (name, list, none) => `<h2 class="head">${name}</h2>${list ? (list.length ? `<ul class="cards">${list.join("")}</ul>` : `<p class="quiet note">${none}</p>`) : `<div class="bone" style="height:6rem"></div>`}`;
// what happened while you were away: followers, slips sent, slips that moved
const lately = () => { const n = (P.notes || []).filter((x) => !x.ref.startsWith("sent-")).slice(0, 5); return n.length ? `<h2 class="head">Lately</h2><ul class="panel rows">${n.map((x) => `<li><a class="row" href="${esc(x.url.slice(1))}"><span class="grow"><b${x.seen ? "" : ' class="fresh"'}>${esc(x.title)}</b><small>${esc(x.body)}</small></span><small class="quiet">${ago(x.made)}</small></a></li>`).join("")}</ul>` : ""; };
const scoreHTML = (p) => `<p class="scored">${p.rating ? `<button data-do="rating">${rate(p, "big")}</button>` : ""}<span>${record(p)}</span></p>${!p.rating && p.toRate && p.own !== false ? `<p><button class="link in" data-do="rating">${plural(p.toRate, "more finished slip")} for a rating</button></p>` : ""}`;
const FACES = ["tobi", "kemi", "zee", "dayo"];
export const pitch = () => `<section class="panel pitch"><div class="faces">${FACES.map((n) => face(n)).join("")}</div><h1>Pick with your mates</h1><p>With a profile you can follow people, see how their slips turn out, and send them yours. Your slips come with you to any phone. Just a name and a password, no email.</p><button class="btn" data-do="ask-join">Create a profile</button><div class="links"><button class="link" data-do="ask-in">Sign in</button>${window.NodApp ? `<button class="link" data-do="move-from">I have the old Nod on this phone</button>` : ""}</div></section>`;
const THEMES = { space: "Space", eclipse: "Eclipse", saturn: "Saturn", aurora: "Aurora", deep: "Deep", neon: "Neon" }, MODES = [["dark", "Dark", "moon"], ["light", "Light", "sun"], ["auto", "Auto", "auto"]];
export const looks = () => { const l = window.look.now; return `<div class="panel look"><div class="tabs" role="group" aria-label="Light or dark">${MODES.map(([k, n, i]) => `<button data-do="mode" data-v="${k}" aria-pressed="${l.mode === k}">${icon[i]}${n}</button>`).join("")}</div><div class="pickers" role="group" aria-label="Theme">${Object.entries(THEMES).map(([k, n]) => `<button class="theme" data-do="theme" data-v="${k}" aria-pressed="${l.theme === k}"><i data-theme="${k}" data-mode="${document.documentElement.dataset.mode}"><b>1.50</b><s></s><u></u></i>${n}</button>`).join("")}</div></div>`; };
const act = (i, name, does, note = "", more = icon.next) => `<li><button class="row" data-do="${does}">${icon[i]}<span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span>${more}</button></li>`;
// how to reach whoever runs Nod. The owner writes it in the owner's app; a number that starts with 0 is a Nigerian one.
let contact = store.get("contact", {}); const reach = () => api("contact").then((r) => { contact = r; store.set("contact", r); }).catch(() => { /* then the last one known */ });
const way = (i, name, to, href) => (to ? `<li><a class="row" href="${esc(href)}" target="_blank" rel="noopener">${icon[i]}<span class="grow"><b>${name}</b><small>${esc(to)}</small></span>${icon.next}</a></li>` : ""), wa = (n) => n.replace(/\D/g, "").replace(/^0/, "234");
const contacts = () => (contact.email || contact.phone ? `<h2 class="head">Contact the dev</h2><ul class="panel rows">${way("whatsapp", "WhatsApp", contact.phone, `https://wa.me/${wa(contact.phone || "")}?text=${encodeURIComponent("Hi, about Nod: ")}`)}${way("mail", "Email", contact.email, `mailto:${contact.email}?subject=Nod`)}</ul><p class="quiet note" style="margin-top:.625rem">Ideas, updates or complaints. Say it as it is.</p>` : "");
// what is playing, what kind of thing to play, and the small sounds
export const soundHTML = () => {
  const s = sound(), t = now(), on = s.music && t, flip = (k, n, i, say) => `<li><label class="row">${icon[i]}<span class="grow"><b>${n}</b><small>${say}</small></span><input class="switch" type="checkbox" role="switch" data-sound="${k}"${s[k] ? " checked" : ""}></label></li>`, chip = (k, n) => `<button data-do="mood" data-v="${k}" aria-pressed="${s.mood === k}">${n}</button>`;
  return `<div class="sounds"><section class="panel tune_${on ? " on" : ""}"><i class="bars_" aria-hidden="true"><i></i><i></i><i></i></i><span class="grow"><b>${on ? esc(t.name) : s.music ? "Starts in a moment" : "Music is off"}</b><small>${on ? MOODS[t.mood][1] : "4,096 quiet pieces"}</small></span>${on ? `<button class="round" data-do="love" aria-pressed="${t.loved}" aria-label="${t.loved ? "Loved. Take it off" : "Love this one"}">${icon[t.loved ? "heartOn" : "heart"]}</button>` : ""}<button class="round" data-do="skip" aria-label="Another one">${icon.skip}</button></section>
    <div class="chips moods" role="group" aria-label="What to play">${chip("all", "Everything")}${loved().length ? chip("loved", `Loved, ${loved().length}`) : ""}${Object.entries(MOODS).map(([k, [n]]) => chip(k, n)).join("")}</div>
    <ul class="panel rows">${flip("music", "Music", "music", "Changes by itself every few minutes")}${flip("taps", "Taps", "touch", "A small sound under your finger")}</ul></div>`;
};
const settings = () => `${Alerts.box()}<h2 class="head">Look</h2>${looks()}<h2 class="head">Sound</h2>${soundHTML()}
    ${me ? `<h2 class="head">Profile</h2><ul class="panel rows">${act("camera", "Your picture", "picture", face(me.name).startsWith("<img") ? "Change it or take it off" : "Instead of the dots")}${act("pen", "Change your name", "ask-name", esc(me.name))}<li><label class="row">${icon.eye}<span class="grow"><b>Show my slips</b><small>${me.hidden ? "Only you can see them" : "Anyone on Nod can see them"}</small></span><input class="switch" type="checkbox" role="switch" id="shown"${me.hidden ? "" : " checked"}></label></li><li><label class="row">${icon.chat}<span class="grow"><b>Take new messages</b><small>${me.dm === false ? "Only people you wrote to can answer" : "From anyone on Nod"}</small></span><input class="switch" type="checkbox" role="switch" id="dms"${me.dm === false ? "" : " checked"}></label></li><li><label class="row">${icon.seen}<span class="grow"><b>Show when I'm here</b><small>${me.shy ? "Hidden. You don't see others' either" : "And that I've seen a message"}</small></span><input class="switch" type="checkbox" role="switch" id="shy"${me.shy ? "" : " checked"}></label></li>${act("key", "Recovery code", "code", me.code ? "Made. A new one replaces it" : "The only way back if you forget your password")}${act("lock", "Change password", "ask-password")}${act("out", "Sign out", "out")}${act("bin", "Delete profile", "ask-leave")}</ul>` : ""}
    ${contacts()}<h2 class="head">Nod</h2><ul class="panel rows">${act("share", "Share Nod", "share-nod")}${app.site ? act("phone", "Get the app", "get", "Free, for Android") : ""}${act("help", "Show me round again", "guide")}</ul><p class="law">18+. No pick is certain. Only stake what you can lose.${me ? "" : " Without a profile, everything you save stays on this phone."} Nod counts how many phones open it, from which towns and on which makes of phone, never whose. Messages are kept on Nod's server and are read by nobody else, unless one of you reports the other.</p>`;
export const PAGES = {
  you: { title: "You", async load() { const c = reach(); if (!me) return c; const n = me.unread, first = !P.at, j = [c]; if (first || n || Date.now() - P.at > 6e4) j.push(api("inbox").then((r) => { const was = new Set((P.inbox || []).filter((s) => s.fresh).map((s) => s.sid)); P.inbox = r.slips.map((s) => ({ ...s, fresh: s.fresh || was.has(s.sid) })); }), api("notes").then((r) => { P.notes = r.notes; }), api("me").then((r) => wear(r.me))); P.at = Date.now(); await Promise.all(j); if (me?.unread) wear({ ...me, unread: 0 }); },
    draw(b) { if (!me) return `<div class="page thin">${pitch()}${settings()}</div>`;
      const top = `<div class="who"><button class="mug" data-do="picture" aria-label="Your picture">${face(me.name)}<i>${icon.camera}</i></button><div><h1>${esc(me.name)}</h1><p><a href="#/circle"><b>${me.followers}</b> ${me.followers === 1 ? "follower" : "followers"}, following <b>${me.follows}</b></a></p>${scoreHTML(me)}</div></div><div class="tabs" role="group" aria-label="Your profile"><button data-do="you-tab" data-v="friends" aria-pressed="${P.tab === "friends"}">Activity</button><button data-do="you-tab" data-v="settings" aria-pressed="${P.tab === "settings"}">Settings</button></div>`;
      if (P.tab === "settings") return `<div class="page thin">${top}${settings()}</div>`;
      return `<div class="page thin">${top}<div class="acts" style="margin:0 0 .75rem"><a class="btn quiet with" href="#/u/${esc(me.name)}">${icon.eye}My page</a><button class="btn quiet with" data-do="share-me">${icon.share}Share</button></div>${!me.code ? `<ul class="panel rows">${act("key", "Save a recovery code", "code", "The only way back if you forget your password")}</ul>` : ""}${lately()}${section("Sent to you", P.inbox?.slice(0, 20).map((s) => card(b, s, s.from, s.fresh)), "Nothing yet. When a mate sends you a slip it lands here.")}</div>`; } },
  ...Folk.PAGES,
  look: { title: "Your look", draw: () => `<div class="page thin pick_look"><h1 class="title">Six looks, six different Nods</h1>${looks()}</div>` },
  circle: { title: "Your people", async load() { if (me) P.circle = await api("circle"); }, draw() { if (!me) return `<div class="page thin">${pitch()}</div>`; const l = (n, x, none) => `<h2 class="head">${n}</h2>${x ? (x.length ? `<ul class="panel rows">${x.map(Folk.person).join("")}</ul>` : `<p class="quiet note">${none}</p>`) : `<div class="bone" style="height:7rem"></div>`}`; return `<div class="page thin">${l("You follow", P.circle?.follows, "No one yet")}${l("Following you", P.circle?.followers, "No one yet. Share your profile with your mates.")}</div>`; } },
  u: { title: "Profile", async load(n) { try { seen.set(`u${n}`, await api(`u/${encodeURIComponent(n)}`)); } catch (e) { seen.set(`u${n}`, { wrong: e.message }); } },
    draw(b, n) { const x = seen.get(`u${n}`), p = x?.person; if (!x) return `<div class="page thin"><div class="bone" style="height:5rem"></div><div class="bone" style="height:12rem;margin-top:1rem"></div></div>`; if (x.wrong) return nothing(esc(x.wrong)); if (p.blocked) return `<div class="page thin"><div class="who">${face(p.name)}<div><h1>${esc(p.name)}</h1><p>You blocked them</p></div></div><button class="btn quiet" data-do="unblock" data-name="${esc(p.name)}">Unblock</button></div>`;
      return `<div class="page thin"><div class="who">${face(p.name)}<div><h1>${esc(p.name)}</h1><p><b>${p.followers}</b> ${p.followers === 1 ? "follower" : "followers"}, following <b>${p.follows}</b>${p.back ? ". Follows you" : ""}</p>${p.hidden && !p.own ? "" : scoreHTML(p)}</div></div>
        <div class="acts" style="margin:0">${p.own ? `<a class="btn" href="#/you">Your profile</a>` : `<button class="btn${p.following ? " quiet" : ""}" data-do="follow" data-name="${esc(p.name)}" aria-pressed="${p.following}">${p.following ? "Following" : "Follow"}</button>`}${p.own ? `<button class="btn quiet with" data-do="share-me">${icon.share}Share</button>` : `<button class="btn quiet with" data-do="message" data-name="${esc(p.name)}">${icon.chat}Message</button>`}</div>
        ${p.hidden && !p.own ? `<p class="quiet note" style="margin-top:1.5rem">${esc(p.name)} keeps their slips private.</p>` : section("Slips", x.slips.map((s) => card(b, s)), "No slips yet")}${p.own ? "" : `<div class="links"><button class="link" data-do="share-them" data-name="${esc(p.name)}">Share</button>${me ? `<button class="link" data-do="report" data-name="${esc(p.name)}">Report</button><button class="link" data-do="block" data-name="${esc(p.name)}">Block</button>` : ""}</div>`}</div>`; } },
  s: { title: "Slip", async load(id) { try { seen.set(`s${id}`, (await api(`s/${encodeURIComponent(id)}`)).slip); } catch (e) { seen.set(`s${id}`, { wrong: e.message }); } },
    draw(b, id) { const s = seen.get(`s${id}`); if (!s) return `<div class="page thin"><div class="bone" style="height:9rem"></div><div class="bone" style="height:14rem;margin-top:1rem"></div></div>`; if (s.wrong) return nothing(esc(s.wrong), s.wrong === "That slip is gone" ? "It was removed by the person who made it" : "");
      const legs = legsOf(b, s), t = slipStand(legs.map((x) => x.s)), kept = slips.get().some((x) => slipKey(x) === slipKey(s));
      return `<div class="page thin"><section class="panel pickbox ${t.tone}"><p class="top" style="display:flex;justify-content:space-between;gap:1rem"><span class="state ${t.tone}${t.on && !t.over ? " on" : ""}" style="padding:0">${esc(t.word === "Waiting" ? "Not started" : t.word)}</span><span class="quiet">${esc(day(s.day))}</span></p><p class="big" style="margin-top:1.5rem">${odds(s.odds)}</p>${s.by ? `<a class="by" href="#/u/${esc(s.by)}" style="margin-top:1.25rem">${face(s.by)}<span><b>${s.mine ? "You" : esc(s.by)}${s.rated ? rate({ rating: s.rated }) : ""}</b><small>${ago(s.made)}</small></span></a>` : ""}${s.by && !s.mine ? Folk.nodder(s) : ""}</section>
        <h2 class="head">${plural(legs.length, "match", "matches")}</h2><div class="panel">${linesOf(legs)}</div><div class="acts three"><button class="btn" data-do="keep-this" data-id="${esc(id)}"${kept ? " disabled" : ""}>${kept ? "Saved" : "Save"}</button><button class="btn quiet" data-do="send" data-id="${esc(id)}">${icon.send}Send</button><button class="btn quiet" data-do="share" data-id="${esc(id)}">${icon.share}Share</button></div>${ticketHTML(legs.map(({ p, s: z }) => (z.on || z.over ? { kickoff: 0 } : p)), `data-id="${esc(id)}"`)}${me ? "" : `${s.by ? `<section class="panel tip">${face(s.by)}<p><b>See what ${esc(s.by)} is on</b><small>Every slip, as it lands</small></p><button class="mini" data-do="follow" data-name="${esc(s.by)}" aria-pressed="false">Follow</button></section>` : ""}<p class="law">18+. No pick is certain.</p>`}</div>`; } },
};
Folk.also(() => [...seen.values()].flatMap((x) => (x?.slips ? x.slips : x?.sid ? [x] : [])));
export const slipAt = (id) => seen.get(`s${id}`);

/* ---------- your picture: chosen, moved into the circle, and made small on the phone before it goes anywhere ---------- */
export const facesNow = async () => { try { setPics((await api("pics")).pics); } catch { /* then the ones known */ } };
const SIDE = 320, C = { img: null, zoom: 1, x: 0, y: 0, to: null };
const paintPic = () => { const c = document.getElementById("crop"); if (!c) return; const g = c.getContext("2d"), k = SIDE / Math.min(C.img.width, C.img.height) * C.zoom, w = C.img.width * k, h = C.img.height * k, lim = (v, z) => Math.min(0, Math.max(SIDE - z, v)); C.x = lim(C.x, w); C.y = lim(C.y, h); g.fillStyle = "#111"; g.fillRect(0, 0, SIDE, SIDE); g.imageSmoothingQuality = "high"; g.drawImage(C.img, C.x, C.y, w, h); };
// `to`: what is done with it, if it isn't yours but a group's
export async function photo(file, to = null) {
  if (!file) return; C.to = to; try { C.img = await createImageBitmap(file, { imageOrientation: "from-image" }); } catch { return toast("That file can't be opened. Try another photo."); }
  const k = SIDE / Math.min(C.img.width, C.img.height); Object.assign(C, { zoom: 1, x: (SIDE - C.img.width * k) / 2, y: (SIDE - C.img.height * k) / 2 });
  app.sheet(`${shut}<h1>Move it into the circle</h1><div class="crop"><canvas id="crop" width="${SIDE}" height="${SIDE}" aria-label="Your picture. Drag to move it"></canvas></div><label class="zoom_"><span class="hide">Closer</span><input id="zoom" type="range" min="1" max="3" step=".01" value="1"></label><button class="btn" data-do="picture-save">Use this picture</button>`); paintPic();
  const c = document.getElementById("crop"); let p = null; c.onpointerdown = (e) => { p = [e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); }; c.onpointermove = (e) => { if (!p) return; const z = SIDE / c.clientWidth; C.x += (e.clientX - p[0]) * z; C.y += (e.clientY - p[1]) * z; p = [e.clientX, e.clientY]; paintPic(); }; c.onpointerup = c.onpointercancel = () => { p = null; };
}
export const zoom = (v) => { const was = C.zoom, mid = SIDE / 2; C.zoom = v; C.x = mid - (mid - C.x) * v / was; C.y = mid - (mid - C.y) * v / was; paintPic(); };
async function small() {
  const c = document.getElementById("crop"), as = (type, q) => new Promise((r) => c.toBlob(r, type, q));
  for (const q of [.86, .75, .6, .45]) for (const type of ["image/webp", "image/jpeg"]) { const b = await as(type, q); if (b && b.type === type && b.size <= 88e3) { const a = new Uint8Array(await b.arrayBuffer()); let s = ""; for (const x of a) s += String.fromCharCode(x); return btoa(s); } }
  throw new Error("That picture can't be made small enough. Try another.");
}

/* ---------- what the buttons do ---------- */
const own = () => `${location.origin}/u/${me.name}`;
export const DOES = {
  ...Folk.DOES,
  "ask-join": () => askFor("join"), "ask-in": () => askFor("in"), "ask-reset": () => askFor("reset"), "ask-password": () => askFor("password"), "ask-leave": () => askFor("leave"), "ask-name": () => askFor("name"),
  picture() { if (!need(() => DOES.picture())) return; app.sheet(`${shut}<h1>Your picture</h1><div class="crop">${face(me.name)}</div><p class="quiet" style="text-align:center">People see it next to your name.</p><label class="btn">Choose a photo<input class="hide" id="photo" type="file" accept="image/jpeg,image/png,image/webp"></label>${face(me.name).startsWith("<img") ? `<div class="links"><button class="link" data-do="picture-off">Take it off</button></div>` : ""}`); },
  async "picture-off"() { try { await api("pic", { off: true }); await facesNow(); app.shut(); app.badge(); app.draw(); toast("Back to the dots"); } catch (x) { toast(x.message); } },
  async "picture-save"(e) { e.disabled = true; try { if (C.to) return void await C.to(await small()); await api("pic", { data: await small() }); await facesNow(); app.shut(); app.badge(); app.draw(); toast("Looking good"); } catch (x) { toast(x.message); e.disabled = false; } },
  peek(e) { const i = e.closest(".in").querySelector("input"), on = i.type === "password"; i.type = on ? "text" : "password"; e.setAttribute("aria-label", on ? "Hide what I type" : "Show what I type"); i.focus(); },
  async out() { try { await api("out", { endpoint: await Alerts.endpoint() }); } catch (e) { if (e.status !== 401) return toast(e.message); } gone(); P.tab = "friends"; app.draw(); toast("Signed out"); Alerts.renew(); },
  async code() { try { const r = await api("code", {}); wear({ ...me, code: true }); app.sheet(`${shut}<h1>Your recovery code</h1><p class="quiet">Keep it somewhere safe. It is shown only now, and it is the only way back in if you forget your password.</p><p class="big" style="font-size:1.375rem;letter-spacing:0;text-align:center;margin:1rem 0 1.5rem;user-select:all">${r.code}</p><button class="btn" data-do="copy" data-v="${r.code}">Copy</button>`); app.draw(); } catch (e) { toast(e.message); } },
  async copy(e) { try { await navigator.clipboard.writeText(e.dataset.v); if (!e.closest("#said")) app.shut(); toast("Copied"); } catch { toast("Can't copy here. Write it down."); } },
  async follow(e) { const name = e.dataset.name, on = e.getAttribute("aria-pressed") !== "true"; if (!need(() => { location.hash = `#/u/${name}`; DOES.follow({ dataset: { name }, getAttribute: () => "false" }); })) return; if ("disabled" in e) e.disabled = true;
    try { await api("follow", { name, on }); const f = (p) => p && p.name === name && (p.following = on); Folk.changed(name, on); P.circle?.follows.forEach(f); P.circle?.followers.forEach(f); const u = seen.get(`u${name}`)?.person; if (u) { u.following = on; u.followers += on ? 1 : -1; } wear({ ...me, follows: Math.max(0, me.follows + (on ? 1 : -1)) }); if (/^chat\//.test(app.here())) await PAGES.chat.load(name); app.draw(); if (on) { toast(Alerts.on() ? `You'll hear when ${name} saves a slip` : `Following ${name}`); if (Alerts.worth()) setTimeout(() => app.ask(Alerts.question()), 900); } } catch (x) { toast(x.message); if ("disabled" in e) e.disabled = false; } },
  async block(e) { const name = e.dataset.name; app.sheet(`${shut}<h1>Block ${esc(name)}?</h1><p class="quiet">They can't follow you, find you, write to you or send you slips. They aren't told.</p><button class="btn" data-do="block-now" data-name="${esc(name)}">Block</button>`); },
  async "block-now"(e) { try { await api("block", { name: e.dataset.name, on: true }); app.shut(); P.at = 0; P.inbox = null; Folk.without(); await PAGES.u.load(e.dataset.name); app.draw(); toast("Blocked"); } catch (x) { toast(x.message); } },
  async unblock(e) { try { await api("block", { name: e.dataset.name, on: false }); await PAGES.u.load(e.dataset.name); app.draw(); } catch (x) { toast(x.message); } },
  "pick-one"(e) { S.go([e.dataset.name]); },
  async "send-now"(e) { e.disabled = true; try { await S.go([...S.to]); } catch (x) { toast(x.message); e.disabled = false; } },
  // one pick to one friend, or several, or a group: what do you think?
  "ask-pick"(e) {
    const { id, bet } = e.dataset, p = app.board()?.picks.find((x) => x.id === id), l = p && leg(p, bet); if (!l) return toast("That pick is gone"); if (!need(() => DOES["ask-pick"]({ dataset: { id, bet } }))) return;
    whom({ title: "Ask a friend", note: `${esc(l.say)} at ${odds(l.odds)}. ${esc(l.home)} v ${esc(l.away)}, ${time(l.kickoff)}.`, verb: "Ask", rooms: true, top: `<input id="ask-text" class="ask_text" maxlength="120" autocomplete="off" value="${ASKS[0]}" aria-label="What you say with it"><div class="chips asks__">${ASKS.map((t) => `<button type="button" data-do="ask-say" data-v="${esc(t)}">${t}</button>`).join("")}</div><button type="button" class="row out_" data-do="share-pick" data-id="${esc(id)}" data-bet="${esc(bet)}">${icon.share}<b class="grow">Not on Nod? Send it on WhatsApp or anywhere</b></button>`,
      async go(to) { const text = document.getElementById("ask-text").value.trim() || ASKS[0], { slip } = await api("share", { legs: [[id, bet]], apart: true }); for (const x of to) await (x[0] === "#" ? api("say", { id: x.slice(1), sid: slip.sid, text }) : api("write", { to: x, sid: slip.sid, text })); Folk.stale(); app.shut(); toast(to.length === 1 ? `Asked ${called(to[0])}` : `Asked ${to.length}`, ["See it", () => { location.hash = to[0][0] === "#" ? `#/group/${to[0].slice(1)}` : `#/chat/${to[0]}`; }]); } });
  },
  // the same question to somebody who isn't here yet: the link opens the match itself
  "share-pick"(e) { const { id, bet } = e.dataset, p = app.board()?.picks.find((x) => x.id === id), l = p && leg(p, bet); if (!l) return toast("That pick is gone"); share("Nod", `${document.getElementById("ask-text")?.value.trim() || ASKS[0]}\n${l.say} at ${odds(l.odds)}\n${l.home} v ${l.away}, ${time(l.kickoff)}`, `${location.origin}/#/match/${id}/${encodeURIComponent(bet)}`); },
  "ask-say"(e) { document.getElementById("ask-text").value = e.dataset.v; },
  "keep-this"(e) { const s = slipAt(e.dataset.id); if (!s) return; const { by, mine, proved, state, ...x } = s; keepSlip({ ...x, sid: undefined, ...(by && !mine ? { from: by } : {}) }); app.draw(); },
  "you-tab"(e) { P.tab = e.dataset.v; app.draw(); }, mode(e) { window.look.set({ mode: e.dataset.v }); }, theme(e) { window.look.set({ theme: e.dataset.v }); },
  "share-nod": () => share("Nod", "One pick for every match, every day. Football, basketball, hockey, NFL, tennis and rugby.", `${location.origin}/`), "share-me": () => share("Nod", `Follow me on Nod: ${me.name}`, own()), "share-them": (e) => share("Nod", `${e.dataset.name} on Nod`, `${location.origin}/u/${e.dataset.name}`),
};
DOES["alerts-on"] = async () => { app.shut(); if (await Alerts.turnOn()) watchAll(); app.draw(); };
export async function alert(k, yes) { if (k !== "on") await Alerts.choose(k, yes); else if (yes) { if (await Alerts.turnOn()) watchAll(); } else await Alerts.turnOff(); app.draw(); }
export async function setDms(on) { try { wear((await api("set", { dm: on })).me); } catch (e) { toast(e.message); } app.draw(); }
export async function setShy(on) { try { wear((await api("set", { shy: !on })).me); } catch (e) { toast(e.message); } app.draw(); }
export async function setShown(on) { try { wear((await api("set", { hidden: !on })).me); } catch (e) { toast(e.message); } app.draw(); }
export async function hello() { try { const r = await api("me"); if (r.me || me) { const was = me; wear(r.me);  if (r.me) await sync(); else app.draw(); } Alerts.renew(); facesNow().then(() => { app.badge(); app.draw(); }); } catch { /* offline: later */ } }
