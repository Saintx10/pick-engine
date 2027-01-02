// GROUPS: a few friends in one conversation. Making one, coming in by a link, who is in it, and the "+" that shares a slip or a booking code, here and
// in messages between two people. The conversation itself is drawn by chat.js; the server is functions/api/ and people/group.js.
import { esc, icon, face, nairaHTML, odds, plural, toast, share, stand } from "./ui.js";
import { slips, slipKey, nothing, daily } from "./screens.js";
import { api, me, need, address, pitch, photo } from "./me.js";
import { active } from "./climb.js";
import { into } from "./rope.js";
import { goal } from "./ladder.js";
import { C, app, bone, open, show, shared, photos } from "./chat.js";

const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, asked = new Map();       // asked: what the server said about an invite
export const pair = (names) => `<span class="duo_">${(names.length ? names : ["nod"]).slice(0, 2).map((n) => face(n)).join("")}</span>`;
// its own picture, or the faces of two who are in it
export const badge = (g) => (g.pic ? `<img class="face gpic_" src="/api/gpic/${g.id}?${g.pic}" alt="">` : pair(g.faces || []));
const link = (g) => `${location.origin}/g/${g.link}`;
export const wrong = (x) => nothing(esc(x), x === "You're not in that group" ? "Ask somebody in it for the link" : "");
const get = async (id) => { try { C.talks.set(`#${id}`, (await api(`group/${encodeURIComponent(id)}`)).group); } catch (e) { C.talks.set(`#${id}`, { wrong: e.message }); } }, held = (id) => C.talks.get(`#${id}`);

export const PAGES = {
  about: { title: "Group", async load(id) { if (me) await get(id); setTimeout(photos); },
    draw(b, id) {
      if (!me) return `<div class="page thin">${pitch()}</div>`; const g = held(id); if (!g) return `<div class="page thin">${bone(8)}${bone(14)}</div>`; if (g.wrong) return wrong(g.wrong);
      const act = (i, name, does, note = "", more = "") => `<li><button class="row" data-do="${does}" data-id="${g.id}" ${more}>${icon[i]}<span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span>${icon.next}</button></li>`, key = `data-key="#${g.id}"`, here = g.people.filter((p) => p.here && !p.me).length, face_ = badge({ ...g, faces: g.people.map((p) => p.name) });
      return `<div class="page thin"><div class="who mid_">${g.runs ? `<button class="mug" data-do="gpic" data-id="${g.id}" aria-label="Change the picture">${face_}<i>${icon.camera}</i></button>` : face_}<div><h1>${esc(g.name)}</h1><p>${plural(g.people.length, "person", "people")}${here ? `, ${here} here now` : ""}</p></div></div>${g.about ? `<p class="about_">${esc(g.about)}</p>` : ""}
        <div class="does__"><button data-do="invite" data-id="${g.id}">${icon.share}<span>Invite</span></button><button data-do="chat-find" ${key}>${icon.find}<span>Find</span></button><button data-do="way-mute" ${key} data-v="${g.quiet ? 0 : ""}">${icon[g.quiet ? "bell" : "quiet"]}<span>${g.quiet ? "Unmute" : "Mute"}</span></button><button data-do="chat-look" ${key}>${icon.palette}<span>Look</span></button></div>${shared(g)}
        <h2 class="head">People<button class="link in" data-do="bring" data-id="${g.id}">Add</button></h2><ul class="panel rows">${g.people.map((p) => `<li><${p.me ? `a href="#/u/${esc(p.name)}"` : `button data-do="member" data-id="${g.id}" data-name="${esc(p.name)}"`} class="row"><span class="ava_${p.here && !p.me ? " on_" : ""}">${face(p.name)}</span><span class="grow"><b>${esc(p.name)}</b>${p.owner || p.boss || p.me ? `<small>${p.me ? (p.owner ? "You run the group" : p.boss ? "You help run it" : "You") : p.owner ? "Runs the group" : "Helps run it"}</small>` : ""}</span>${p.owner ? icon.crown : ""}</${p.me ? "a" : "button"}></li>`).join("")}</ul>
        ${g.runs ? `<h2 class="head">The group</h2><ul class="panel rows">${act("image", "Picture", "gpic", g.pic ? "Change it or take it off" : "Give the group a face")}${act("pen", "Name", "rename", esc(g.name))}${act("info", "What it's about", "g-about", g.about ? "" : "A line or two everybody can read")}${act("timer", "Messages that fade", "fades", { 864e5: "After a day", 6048e5: "After a week", 2592e6: "After a month" }[g.fade] || "Off", key)}<li><label class="row">${icon.says}<span class="grow"><b>Only those who run it write</b><small>${g.hush ? "On. Everybody else reads" : "Off. Everybody writes"}</small></span><input class="switch" type="checkbox" role="switch" data-hush="${g.id}"${g.hush ? " checked" : ""}></label></li></ul>` : g.fade ? `<p class="quiet note">Messages here fade by themselves.</p>` : ""}
        <h2 class="head">For you</h2><ul class="panel rows">${act("out", "Leave the group", "ask-out")}${g.own ? act("bin", "Delete the group", "ask-end", "For everybody") : ""}</ul></div>`;
    } },
  join: { title: "Invite", async load(k) { try { asked.set(k, (await api(`invite/${encodeURIComponent(k)}`)).group); } catch (e) { asked.set(k, { wrong: e.message }); } const g = asked.get(k); if (g.id && app.here() === `join/${k}`) location.replace(`#/group/${g.id}`); },
    draw(b, k) { const g = asked.get(k); if (!g) return `<div class="page thin">${bone(16)}</div>`; if (g.wrong) return nothing(esc(g.wrong), "Ask for a new link");
      return `<div class="page thin"><section class="panel pitch">${badge({ ...g, faces: [g.by || g.name, g.name] })}<h1>${esc(g.name)}</h1><p>${plural(g.people, "person", "people")} in it${g.by ? `, run by ${esc(g.by)}` : ""}. Share slips and booking codes, and talk about the games.</p><button class="btn" data-do="enter" data-v="${esc(k)}">Join the group</button><p class="fine">They'll see your name. You can leave whenever you like.</p></section></div>`; } },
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
    if (f === "new-group") { const { group: g } = await api("group", { name: d.get("title"), people: d.getAll("who") }); C.talks.set(`#${g.id}`, g); C.list = null; app.shut(); location.hash = `#/group/${g.id}`; }
    if (f === "rename") { C.talks.set(`#${form.dataset.id}`, (await api("manage", { id: form.dataset.id, name: d.get("title") })).group); app.shut(); app.draw(); }
    if (f === "bring") { const who = d.getAll("who"); if (!who.length) throw new Error("Pick someone first"); const r = await api("bring", { id: form.dataset.id, people: who }); C.talks.set(`#${form.dataset.id}`, r.group); app.shut(); app.draw(); toast(r.added === 1 ? "Added" : `${r.added} people added`); }
    if (f === "g-about") { C.talks.set(`#${form.dataset.id}`, (await api("manage", { id: form.dataset.id, about: d.get("about") })).group); app.shut(); app.draw(); }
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
  enter(e) { const k = e.dataset.v; if (!need(() => { DOES.enter({ dataset: { v: k } }); })) return; once(async () => { const { id } = await api("enter", { link: k }); C.list = null; location.replace(`#/group/${id}`); }); },
  rename(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Change the name</h1><form data-form="rename" data-id="${g.id}">${box("title", "Name", `${NAME} value="${esc(g.name)}"`)}<p class="wrong" role="alert"></p><button class="btn">Save</button></form>`); },
  "g-about"(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>What it's about</h1><form data-form="g-about" data-id="${g.id}"><label class="field"><span>A line or two</span><textarea name="about" rows="3" maxlength="300" placeholder="Football only. One slip a day. No crying.">${esc(g.about)}</textarea></label><p class="wrong" role="alert"></p><button class="btn">Save</button></form>`); },
  gpic(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>The group's picture</h1><div class="crop">${badge({ ...g, faces: g.people.map((p) => p.name) })}</div><label class="btn">Choose a photo<input class="hide" id="gphoto" data-id="${g.id}" type="file" accept="image/jpeg,image/png,image/webp"></label>${g.pic ? `<div class="links"><button class="link" data-do="gpic-off" data-id="${g.id}">Take it off</button></div>` : ""}`); },
  "gpic-off"(e) { once(async () => { await pic(e.dataset.id, null); toast("Taken off"); }); },
  member(e) { const { id, name } = e.dataset, g = held(id), p = g.people.find((x) => x.name === name), d = `data-id="${id}" data-name="${esc(name)}"`, b = (i, n, does, more = "", note = "") => `<li><button class="row" data-do="${does}" ${d} ${more}>${icon[i]}<span class="grow"><b>${n}</b>${note ? `<small>${note}</small>` : ""}</span></button></li>`; app.sheet(`${shut}<h1>${esc(name)}</h1><ul class="panel rows"><li><a class="row" href="#/u/${esc(name)}">${icon.you}<b class="grow">Their profile</b></a></li>${b("chat", "Write to them", "message")}${g.own ? b("crown", p.boss ? "Stop them helping" : "Let them help run it", "boss", `data-v="${p.boss ? "" : 1}"`, p.boss ? "" : "They can change the group, pin, and remove people") : ""}${g.runs && !p.owner ? b("out", "Remove from the group", "put-out") : ""}</ul>`); },
  boss(e) { const { id, name, v } = e.dataset; once(async () => { C.talks.set(`#${id}`, (await api("manage", { id, boss: name, on: !!v })).group); app.shut(); app.draw(); toast(v ? `${name} helps run it now` : "Done"); }); },
  "put-out"(e) { const { id, name } = e.dataset; app.sheet(`${shut}<h1>Remove ${esc(name)}?</h1><p class="quiet">The invite link changes too, so the old one won't bring them back.</p><button class="btn" data-do="put-out-now" data-id="${id}" data-name="${esc(name)}">Remove</button>`); },
  "put-out-now"(e) { once(async () => { C.talks.set(`#${e.dataset.id}`, (await api("manage", { id: e.dataset.id, out: e.dataset.name })).group); app.shut(); app.draw(); }); },
  "ask-out"(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Leave ${esc(g.name)}?</h1><p class="quiet">${g.people.length === 1 ? "You're the last one, so the group ends." : `What you said stays.${g.own ? " The one who has been there longest runs it from now on." : ""} You can come back with the link.`}</p><button class="btn" data-do="out-now" data-id="${g.id}">Leave</button>`); },
  "out-now"(e) { once(async () => { await api("leave", { id: e.dataset.id }); away(e.dataset.id, "You left the group"); }); },
  "ask-end"(e) { const g = held(e.dataset.id); app.sheet(`${shut}<h1>Delete ${esc(g.name)}?</h1><p class="quiet">It goes for everybody, with everything that was said. This can't be undone.</p><button class="btn" data-do="end-now" data-id="${g.id}">Delete it for everybody</button>`); },
  "end-now"(e) { once(async () => { await api("manage", { id: e.dataset.id, end: true }); away(e.dataset.id, "The group is deleted"); }); },
  attach() { const l = slips.get().slice(0, 12), b = app.board(), best = b && daily(b).six.find(({ p, c }) => { const t = stand(p, c.bet, c.result); return t.tone === "wait" && !t.on; }), big = (i, n, does, more = "") => `<button type="button" data-do="${does}" ${more}>${icon[i]}<span>${n}</span></button>`;
    app.sheet(`${shut}<h1>Share here</h1><div class="does__">${`<label>${icon.image}<span>Photo</span><input class="hide" id="shoot" type="file" accept="image/*"></label>`}${big("smile", "Sticker", "stickers")}${big("poll", "Poll", "poll")}${active().length ? big("climb", "A climb", "climb-here") : ""}${best ? big("today", "Today's pick", "send-pick", `data-id="${esc(best.p.id)}" data-bet="${esc(best.c.bet)}"`) : ""}</div><h2 class="lead_">A booking code</h2><form class="one" data-form="code"><label class="hide" for="ticket">Booking code</label><input id="ticket" name="ticket" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="16" placeholder="BC7K2F" required><button class="btn">Send</button><p class="wrong" role="alert"></p></form><h2 class="lead_">One of your slips</h2>${l.length ? `<ul class="panel rows">${l.map(slipRow).join("")}</ul>` : `<p class="quiet">No slips yet. Save one and it shows up here.</p>`}`, "calm_"); },
  "climb-here"() { app.sheet(`${shut}<h1>Which climb?</h1><p class="quiet">${open().kind === "group" ? "Everybody here sees it, and whoever wants to climbs with you." : "They say yes or no."}</p><ul class="panel rows">${active().map((c) => `<li><button class="row" data-do="climb-put" data-v="${esc(c.id)}">${icon.climb}<span class="grow"><b>${nairaHTML(c.stake)} to ${nairaHTML(goal(c))}</b><small>${plural(c.steps, "step")} at ${c.odds.toFixed(2)}</small></span>${icon.next}</button></li>`).join("")}</ul>`); },
  "climb-put"(e) { const { kind, n } = open(), id = e.dataset.v; if (!kind) return; e.disabled = true; once(async () => { await into(id, kind, n); app.shut(); if (kind === "group") await show(kind, n, (await api(`group/${encodeURIComponent(n)}`)).group); }); },
  "attach-slip"(e) { const s = slips.get().find((x) => slipKey(x) === e.dataset.key); if (s) once(async () => { const sid = await address(s); if (!sid) throw new Error("That slip can't be sent any more"); await put({ sid }); app.shut(); }); },
};
const away = (id, words) => { C.talks.delete(`#${id}`); C.list = null; app.shut(); location.replace("#/chats"); toast(words); };
const pic = async (id, data) => { C.talks.set(`#${id}`, (await api("manage", { id, pic: data })).group); C.list = null; app.shut(); app.draw(); };
export const choose = (id, file) => photo(file, (data) => pic(id, data));
export async function hush(id, on) { try { C.talks.set(`#${id}`, (await api("manage", { id, hush: on })).group); } catch (e) { toast(e.message); } app.draw(); }
