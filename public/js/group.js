// GROUPS: a few friends in one conversation. Making one, coming in by a link, who is in it, and the "+" that shares a slip or a booking code, here and
// in messages between two people. The conversation itself is drawn by people.js; the server is functions/api/ and people/group.js.
import { esc, icon, face, ago, odds, plural, toast, share } from "./ui.js";
import { slips, slipKey, nothing } from "./screens.js";
import { api, me, need, address, pitch, wear } from "./me.js";
import { T, app, bone, compose, said, down, open, show } from "./people.js";

const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, asked = new Map();       // asked: what the server said about an invite
export const pair = (names) => `<span class="duo_">${(names.length ? names : ["nod"]).slice(0, 2).map((n) => face(n)).join("")}</span>`;
export const row = (g, line) => `<li><a class="row" href="#/group/${g.id}">${pair(g.faces)}<span class="grow"><b${g.fresh && !g.quiet ? ' class="fresh"' : ""}>${esc(g.name)}</b><small class="cut">${g.last ? line(g.last) : plural(g.people, "person", "people")}</small></span><small class="quiet">${ago(g.at)}</small></a></li>`;
const link = (g) => `${location.origin}/g/${g.link}`, wrong = (x) => nothing(esc(x), x === "You're not in that group" ? "Ask somebody in it for the link" : "");
const get = async (id) => { try { T.talks.set(`#${id}`, (await api(`group/${encodeURIComponent(id)}`)).group); } catch (e) { T.talks.set(`#${id}`, { wrong: e.message }); } }, held = (id) => T.talks.get(`#${id}`);

export const PAGES = {
  group: { title: "Group", async load(id) { if (!me) return; await get(id); if (me.mail) api("me").then((r) => r.me && wear(r.me)).catch(() => {}); setTimeout(down); },
    draw(b, id) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const g = held(id); if (!g) return `<div class="page thin chat">${bone(5)}${bone(12)}</div>`; if (g.wrong) return wrong(g.wrong);
      return `<div class="page thin chat"><div class="chat-top"><a href="#/about/${g.id}">${pair(g.people.filter((p) => !p.me).concat(g.people).map((p) => p.name))}<span><b>${esc(g.name)}</b><small>${plural(g.people.length, "person", "people")}</small></span></a><button class="mini" data-do="invite" data-id="${g.id}">Invite</button><a class="round" href="#/about/${g.id}" aria-label="People and settings">${icon.more}</a></div><p class="fine guard">Never send money or passwords to anyone here.</p><div id="said" aria-live="polite">${said(g)}</div>${compose(`data-room="${g.id}"`)}</div>`;
    } },
  about: { title: "Group", async load(id) { if (me) await get(id); },
    draw(b, id) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const g = held(id); if (!g) return `<div class="page thin">${bone(5)}${bone(14)}</div>`; if (g.wrong) return wrong(g.wrong);
      const act = (i, name, does, note = "") => `<li><button class="row" data-do="${does}" data-id="${g.id}">${icon[i]}<span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span>${icon.next}</button></li>`;
      return `<div class="page thin"><div class="who">${pair(g.people.map((p) => p.name))}<div><h1>${esc(g.name)}</h1><p>${plural(g.people.length, "person", "people")}</p></div></div><div class="acts" style="margin:0"><button class="btn with" data-do="invite" data-id="${g.id}">${icon.share}Send the link</button><button class="btn quiet with" data-do="bring" data-id="${g.id}">${icon.plus}Add people</button></div>
        <h2 class="head">People</h2><ul class="panel rows">${g.people.map((p) => `<li><a class="row" href="#/u/${esc(p.name)}">${face(p.name)}<span class="grow"><b>${esc(p.name)}</b>${p.owner || p.me ? `<small>${p.me ? (p.owner ? "You run the group" : "You") : "Runs the group"}</small>` : ""}</span></a>${g.own && !p.me ? `<button class="mini on" data-do="put-out" data-id="${g.id}" data-name="${esc(p.name)}">Remove</button>` : ""}</li>`).join("")}</ul>
        <h2 class="head">For you</h2><ul class="panel rows"><li><label class="row">${icon.bell}<span class="grow"><b>Alerts</b><small>${g.quiet ? "Off. It waits here quietly" : "When somebody says something"}</small></span><input class="switch" type="checkbox" role="switch" data-quiet="${g.id}"${g.quiet ? "" : " checked"}></label></li>${g.own ? act("card", "Change the name", "rename") : ""}${act("out", "Leave the group", "ask-out")}${g.own ? act("bin", "Delete the group", "ask-end", "For everybody") : ""}</ul></div>`;
    } },
  join: { title: "Invite", async load(k) { try { asked.set(k, (await api(`invite/${encodeURIComponent(k)}`)).group); } catch (e) { asked.set(k, { wrong: e.message }); } const g = asked.get(k); if (g.id && app.here() === `join/${k}`) location.replace(`#/group/${g.id}`); },
    draw(b, k) { const g = asked.get(k); if (!g) return `<div class="page thin">${bone(16)}</div>`; if (g.wrong) return nothing(esc(g.wrong), "Ask for a new link");
      return `<div class="page thin"><section class="panel pitch">${pair([g.by || g.name, g.name])}<h1>${esc(g.name)}</h1><p>${plural(g.people, "person", "people")} in it${g.by ? `, run by ${esc(g.by)}` : ""}. Share slips and booking codes, and talk about the games.</p><button class="btn" data-do="enter" data-v="${esc(k)}">Join the group</button><p class="fine">They'll see your name. You can leave whenever you like.</p></section></div>`; } },
};

/* ---------- the sheets ---------- */
const box = (id, name, more) => `<label class="field"><span>${name}</span><input id="${id}" name="${id}" autocomplete="off" ${more} required></label>`, NAME = `maxlength="30" minlength="2" placeholder="Saturday people"`;
const pickers = (l, none) => (l.length ? `<ul class="panel rows">${l.map((p) => `<li><label class="row">${face(p.name)}<b class="grow">${esc(p.name)}</b><input class="switch" type="checkbox" role="switch" name="who" value="${esc(p.name)}"></label></li>`).join("")}</ul>` : `<p class="quiet">${none}</p>`);
// only people who follow you can be added; the rest get the link
const followers = async (but = []) => { let l = []; try { l = (await api("circle")).followers.filter((p) => !but.includes(p.name)); } catch (e) { toast(e.message); } const e = document.getElementById("whom"); if (e) e.innerHTML = pickers(l, but.length ? "Everybody who follows you is already in. Send the link to anyone else." : "Nobody follows you yet. Make the group, then send them the link."); };
const slipRow = (s) => { const l = s.legs, on = l.every((x) => !x.result); return `<li><button class="row" type="button" data-do="attach-slip" data-key="${esc(slipKey(s))}"><span class="grow"><b class="cut">${esc(l[0].say)}${l.length > 1 ? ` and ${l.length - 1} more` : ""}</b><small>${plural(l.length, "match", "matches")}${on ? "" : ", started"}</small></span><span class="price">${odds(s.odds)}</span></button></li>`; };
let busy = false; const once = async (f) => { if (busy) return; busy = true; try { await f(); } catch (e) { toast(e.message); } finally { busy = false; } };

export async function submit(form) {
  const f = form.dataset.form, d = new FormData(form), wrong = form.querySelector(".wrong"), go = form.querySelector(".btn"); if (go.disabled) return; go.disabled = true; wrong.textContent = "";
  try {
    if (f === "new-group") { const { group: g } = await api("group", { name: d.get("title"), people: d.getAll("who") }); T.talks.set(`#${g.id}`, g); T.chats = null; app.shut(); location.hash = `#/group/${g.id}`; }
    if (f === "rename") { T.talks.set(`#${form.dataset.id}`, (await api("manage", { id: form.dataset.id, name: d.get("title") })).group); app.shut(); app.draw(); }
    if (f === "bring") { const who = d.getAll("who"); if (!who.length) throw new Error("Pick someone first"); const r = await api("bring", { id: form.dataset.id, people: who }); T.talks.set(`#${form.dataset.id}`, r.group); app.shut(); app.draw(); toast(r.added === 1 ? "Added" : `${r.added} people added`); }
    if (f === "code") { await put({ code: d.get("ticket") }); app.shut(); }
  } catch (e) { wrong.textContent = e.message; } finally { if (go.isConnected) go.disabled = false; }
}
// something shared into whatever conversation is open
async function put({ code, sid }) {
  const { kind, n } = open(); if (!kind) return; const c = String(code ?? "").toUpperCase().replace(/[\s-]/g, "");
  if (kind === "group") return show(kind, n, (await api("say", sid ? { id: n, sid } : { id: n, code: c })).group);
  if (sid) { await api("send", { sid, to: [n] }); return show(kind, n, await api(`chat/${encodeURIComponent(n)}`)); }
  if (!/^[A-Z0-9]{4,12}$/.test(c)) throw new Error("A booking code has 4 to 12 letters and numbers"); show(kind, n, await api("write", { to: n, text: `Code ${c}` }));
}

export const DOES = {
  "new-group"() { if (!need(DOES["new-group"])) return; app.sheet(`${shut}<h1>New group</h1><form data-form="new-group">${box("title", "Name", NAME)}<p class="lead_">Who's in</p><div id="whom">${bone(7)}</div><p class="wrong" role="alert"></p><button class="btn">Make the group</button></form>`); followers(); },
  bring(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Add people</h1><p class="quiet">Anyone who follows you. For the rest, send the link.</p><form data-form="bring" data-id="${g.id}"><div id="whom">${bone(7)}</div><p class="wrong" role="alert"></p><button class="btn">Add them</button></form><div class="links"><button class="link" data-do="invite" data-id="${g.id}">Send the link</button></div>`); followers(g.people.map((p) => p.name)); },
  invite(e) { const g = held(e.dataset.id); if (g) share("Nod", `Join ${g.name} on Nod`, link(g)); },
  enter(e) { const k = e.dataset.v; if (!need(() => { DOES.enter({ dataset: { v: k } }); })) return; once(async () => { const { id } = await api("enter", { link: k }); T.chats = null; location.replace(`#/group/${id}`); }); },
  rename(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Change the name</h1><form data-form="rename" data-id="${g.id}">${box("title", "Name", `${NAME} value="${esc(g.name)}"`)}<p class="wrong" role="alert"></p><button class="btn">Save</button></form>`); },
  "put-out"(e) { const { id, name } = e.dataset; app.sheet(`${shut}<h1>Remove ${esc(name)}?</h1><p class="quiet">The invite link changes too, so the old one won't bring them back.</p><button class="btn" data-do="put-out-now" data-id="${id}" data-name="${esc(name)}">Remove</button>`); },
  "put-out-now"(e) { once(async () => { T.talks.set(`#${e.dataset.id}`, (await api("manage", { id: e.dataset.id, out: e.dataset.name })).group); app.shut(); app.draw(); }); },
  "ask-out"(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Leave ${esc(g.name)}?</h1><p class="quiet">${g.people.length === 1 ? "You're the last one, so the group ends." : `What you said stays.${g.own ? " The one who has been there longest runs it from now on." : ""} You can come back with the link.`}</p><button class="btn" data-do="out-now" data-id="${g.id}">Leave</button>`); },
  "out-now"(e) { once(async () => { await api("leave", { id: e.dataset.id }); away(e.dataset.id, "You left the group"); }); },
  "ask-end"(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Delete ${esc(g.name)}?</h1><p class="quiet">It goes for everybody, with everything that was said. This can't be undone.</p><button class="btn" data-do="end-now" data-id="${g.id}">Delete it for everybody</button>`); },
  "end-now"(e) { once(async () => { await api("manage", { id: e.dataset.id, end: true }); away(e.dataset.id, "The group is deleted"); }); },
  attach() { const l = slips.get().slice(0, 12); app.sheet(`${shut}<h1>Share here</h1><h2 class="lead_">A booking code</h2><form class="one" data-form="code"><label class="hide" for="ticket">Booking code</label><input id="ticket" name="ticket" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="16" placeholder="BC7K2F" required><button class="btn">Send</button><p class="wrong" role="alert"></p></form><h2 class="lead_">One of your slips</h2>${l.length ? `<ul class="panel rows">${l.map(slipRow).join("")}</ul>` : `<p class="quiet">No slips yet. Save one and it shows up here.</p>`}`); },
  "attach-slip"(e) { const s = slips.get().find((x) => slipKey(x) === e.dataset.key); if (s) once(async () => { const sid = await address(s); if (!sid) throw new Error("That slip can't be sent any more"); await put({ sid }); app.shut(); }); },
};
const away = (id, words) => { T.talks.delete(`#${id}`); T.chats = null; app.shut(); location.replace("#/chats"); toast(words); };
export async function quiet(id, on) { try { await api("quiet", { id, on }); const g = held(id); if (g) g.quiet = on; } catch (e) { toast(e.message); } app.draw(); }
