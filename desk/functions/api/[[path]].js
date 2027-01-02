// THE OWNER'S APP, its server. One owner, one password, and nothing here answers anybody else. It lives on an address of its own, apart from Nod,
// so that nothing that could ever go wrong in Nod's pages can reach it. What it knows and does is people/desk.js.
import { file, noted, ping } from "../../../people/alerts.js"; import { drain, identity, known, phone } from "../../../people/push.js";
import { fetchOne } from "../../../people/chat.js"; import { rating, talk, write } from "../../../people/folk.js"; import { everyone, mail, self, some, SOME } from "../../../people/nod.js"; import { buzz, forget, health, mark, setMark, today, wayBack } from "../../../people/desk.js"; import { ask, BOOK, forgetTalk, said, WORKS } from "../../../people/talk.js";
const DAY = 864e5, now = () => Date.now(), KEY = /^[0-9a-f]{64}$/, LONG = 60 * DAY;
class No extends Error { constructor(status, text) { super(text); this.status = status; } }
const hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join(""), random = (n) => hex(crypto.getRandomValues(new Uint8Array(n))), sha = async (s) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
const same = (a, b) => { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }, cookie = (t, age = LONG / 1e3) => `__Host-desk=${t}; Path=/; Max-Age=${age}; Secure; HttpOnly; SameSite=Strict`;
const one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();
async function calm(db, k, n, ms, text) { const t = now(); if ((await one(db, "SELECT count(*) n FROM tries WHERE k = ? AND at > ?", k, t - ms)).n >= n) throw new No(429, text); await run(db, "INSERT INTO tries (k, at) VALUES (?, ?)", k, t); }
const lock = async (key) => { const salt = random(16); return { salt, hash: await sha(salt + key) }; };
async function right(env, ip, key) { await calm(env.DB, `desk ${ip}`, 8, 15 * 6e4, "Too many tries. Wait 15 minutes."); await calm(env.DB, "desk", 200, 36e5, "Too many tries. Wait an hour."); const o = await mark(env.DB, "owner"); if (!o || !KEY.test(key || "") || !same(await sha(o.salt + key), o.hash)) throw new No(403, "Wrong password"); await run(env.DB, "DELETE FROM tries WHERE k = ?", `desk ${ip}`); }
async function enter(env, from) { const t = random(32); await run(env.DB, "INSERT INTO desk (token, phone, made, seen) VALUES (?1, ?2, ?3, ?3)", await sha(t), String(from || "").replace(/[^\w ,]/g, "").slice(0, 40), now()); return cookie(t); }
const find = async (db, name) => { const k = String(name || "").toLowerCase(), u = k !== "nod" && await one(db, "SELECT id, name, hidden, made FROM users WHERE key = ?", k); if (!u) throw new No(404, "Nobody has that name"); return u; };

// on a practice copy there is no mind: it answers the same thing every time
const TRIAL = { run: async () => ({ response: JSON.stringify({ say: "Two picks missed, **nine** landed.", offers: [{ do: "copy", text: "nine landed today" }, { do: "letter", to: "quiet", text: "Hey {name}, it's been a while" }, { do: "note", text: "Captions in small letters" }, { do: "ask", who: "coach" }, { do: "page", page: "picks" }, { do: "steal" }] }) }) };

const DOOR = {
  "GET who": async ({ env, me }) => ({ in: !!me, set: !!(await mark(env.DB, "owner")) }),
  // the first time: a link that works once, until it is used or a week has passed. The password is chosen by the owner, on the owner's phone.
  "POST claim": async ({ env, body, ip }) => {
    await calm(env.DB, `claim ${ip}`, 10, 36e5, "Too many tries. Wait an hour."); const c = await mark(env.DB, "claim"); if (!c || c.until < now() || !KEY.test(body.token || "") || !same(await sha(body.token), c.h)) throw new No(403, "This link has been used or is too old");
    if (!KEY.test(body.key || "")) throw new No(400, "Something is off with that password"); if (!(await run(env.DB, "DELETE FROM marks WHERE k = 'claim' AND v = ?", JSON.stringify(c))).meta.changes) throw new No(403, "This link has been used or is too old");
    await setMark(env.DB, "owner", await lock(body.key)); await env.DB.batch([env.DB.prepare("DELETE FROM desk"), env.DB.prepare("DELETE FROM subs WHERE prefs = 'desk'")]); return { in: true, _cookie: await enter(env, body.phone) };
  },
  // forgotten: a link that works once, for half an hour, sent only to phones the owner has already turned the desk's alerts on with
  "POST forgot": async ({ env, ip, soon }) => {
    await calm(env.DB, `forgot ${ip}`, 3, 36e5, "Too many tries. Wait an hour."); await calm(env.DB, "forgot", 6, DAY, "Enough links for today. Try again tomorrow."); if (!await mark(env.DB, "owner")) throw new No(403, "This isn't set up yet");
    const token = random(32); await setMark(env.DB, "claim", { h: await sha(token), until: now() + 18e5 }); await buzz(env, { title: "A new password for Nod desk", body: "Tap here to choose one. It works once, for half an hour. If this wasn't you, leave it.", url: `/#claim=${token}`, tag: "claim" }); soon(drain(env, 5, true)); return { ok: true };
  },
  "POST in": async ({ env, body, ip }) => { await right(env, ip, body.key); return { in: true, _cookie: await enter(env, body.phone) }; },
};
const OWNER = {
  "POST out": async ({ env, me, body }) => { if (body.endpoint) await run(env.DB, "DELETE FROM subs WHERE endpoint = ? AND prefs = 'desk'", String(body.endpoint)); if (body.all) await env.DB.batch([env.DB.prepare("DELETE FROM desk WHERE token != ?").bind(me.token), env.DB.prepare("DELETE FROM subs WHERE prefs = 'desk' AND endpoint != ?").bind(String(body.keep || ""))]); else await run(env.DB, "DELETE FROM desk WHERE token = ?", me.token); return body.all ? { ok: true } : { in: false, _cookie: cookie("", 0) }; },
  "POST password": async ({ env, me, body, ip }) => { await right(env, ip, body.old); if (!KEY.test(body.key || "")) throw new No(400, "Something is off with that password"); await setMark(env.DB, "owner", await lock(body.key)); await run(env.DB, "DELETE FROM desk WHERE token != ?", me.token); return { ok: true }; },
  "GET now": async ({ env, me }) => {
    let _cookie; if (now() - me.seen > DAY / 2) { await run(env.DB, "UPDATE desk SET seen = ? WHERE token = ?", now(), me.token); _cookie = cookie(me.raw); }
    const t = now(), day = today(t), from = Date.parse(`${day}T00:00+01:00`), [h, r] = await Promise.all([health(env, t), env.DB.batch([
      ["SELECT day, what, n FROM counts WHERE day > ? AND instr(what, ':') = 0 ORDER BY day", today(t - 30 * DAY)], ["SELECT date((made + 3600000) / 1000, 'unixepoch') day, count(*) n FROM users WHERE made > ? AND key != 'nod' GROUP BY 1", t - 30 * DAY],
      ["SELECT (SELECT count(*) FROM users WHERE key != 'nod') people, (SELECT count(*) FROM msgs m JOIN users z ON z.id = m.b AND z.key = 'nod' WHERE m.seen = 0) mail, (SELECT count(*) FROM subs WHERE prefs != 'desk') alerts, (SELECT count(*) FROM follows) follows, (SELECT count(*) FROM sent WHERE made >= ?1) sent, (SELECT count(*) FROM desk) phones, (SELECT count(*) FROM msgs WHERE made >= ?1) msgs, (SELECT count(*) FROM reports WHERE done = 0) reports, (SELECT count(*) FROM here WHERE at > ?2) here, (SELECT coalesce(sum(n), 0) FROM counts WHERE what = 'file') apps", from, t - 3 * 6e4],
      ["SELECT legs FROM slips WHERE day = ? ORDER BY made DESC LIMIT 400", day], ["SELECT k, said, place, phone, n, last, mark, state FROM problems ORDER BY last DESC LIMIT 30"], ["SELECT k, v FROM marks WHERE k IN ('doors', 'news', 'wake', 'contact', 'resting', 'release', 'order')"],
      ["SELECT who, what, how, n, at FROM chores ORDER BY at DESC LIMIT 60"],
      // what people just did, for the owner: names are what everybody in Nod can see of each other
      ["SELECT * FROM (SELECT name, 'join' what, 0 odds, made at FROM users WHERE key != 'nod' UNION ALL SELECT u.name, CASE s.state WHEN 'won' THEN 'won' ELSE 'slip' END, s.odds, s.made FROM slips s JOIN users u ON u.id = s.user WHERE s.gone = 0 AND u.hidden = 0 UNION ALL SELECT u.name, 'room', 0, r.made FROM rooms r JOIN users u ON u.id = r.owner UNION ALL SELECT u.name, 'climb', 0, c.made FROM climbs c JOIN users u ON u.id = c.lead) ORDER BY at DESC LIMIT 10"]].map(([q, ...x]) => env.DB.prepare(q).bind(...x)))]);
    const [c, joined, tot, slips, problems, marks, chores, feed] = r.map((x) => x.results), m = Object.fromEntries(marks.map((x) => [x.k, JSON.parse(x.v)])), by = {}, back = new Map();
    for (const x of c) (by[x.day] ||= {})[x.what] = x.n; for (const x of joined) (by[x.day] ||= {}).join = x.n;
    for (const s of slips) for (const l of JSON.parse(s.legs)) { const k = `${l.id}.${l.bet}`, b = back.get(k) || { say: l.say, home: l.home, away: l.away, odds: l.odds, result: l.result || null, n: 0 }; b.n++; back.set(k, b); }
    const picks = (h.past?.days || []).map((d) => ({ day: d.day, fifty: d.fifty ? { result: d.fifty.result ?? null, odds: d.fifty.odds, say: d.fifty.legs.map((l) => l.say).join(" and ") } : null, six: [...d.picks, ...(d.more || [])].filter((p, i, a) => d.six?.includes(p.id) && a.findIndex((z) => z.id === p.id) === i).map((p) => ({ say: p.say, home: p.home, away: p.away, odds: p.odds, result: p.result })), sports: Object.entries(d.picks.reduce((o, p) => { const s = o[p.sport || "football"] ||= { won: 0, lost: 0, void: 0, open: 0 }; s[p.result || "open"]++; return o; }, {})) }));
    return { some: await some(env.DB), told: (await all(env.DB, "SELECT title, body, kind, at, phones, taps FROM told ORDER BY at DESC LIMIT 40")), day, days: by, total: tot[0], backing: [...back.values()].sort((a, b) => b.n - a.n).slice(0, 8), slips: slips.length, health: h.lines, runs: h.robot?.runs || [], feed, resting: m.resting || [], did: [...chores, ...(h.robot?.did || [])].sort((a, b) => b.at - a.at).slice(0, 60),
      // a repair that has been answered no longer waits; a fault says how far its repair is
      fixes: (h.robot?.fixes || []).filter((f) => f.state === "ready" && !(m.order?.key === f.key)), problems: problems.map(({ mark: z, ...p }) => ({ ...p, old: !!(z && m.release && z !== m.release), state: (h.robot?.fixes || []).find((f) => f.key === p.k)?.state || p.state })), picks, card: h.board && { day: h.board.day, picks: h.board.picks.length, priced: h.board.priced }, doors: m.doors !== "closed", news: m.news || [], contact: { email: "", phone: "", ...m.contact }, wake: m.wake && t - m.wake < 10 * 6e4 ? m.wake : null, _cookie };
  },
  // who is out there: totals only, for today, a week or a month. A town and a make of phone are never tied to each other, or to anybody.
  "GET crowd": async ({ env, q }) => {
    const n = { 1: 1, 7: 7, 30: 30 }[q] || 7, from = today(now() - (n - 1) * DAY), rows = await all(env.DB, "SELECT what, sum(n) n FROM counts WHERE day >= ? GROUP BY what ORDER BY n DESC, what LIMIT 3000", from), first = await one(env.DB, "SELECT min(day) d FROM counts WHERE instr(what, 'place:') = 1"), out = { all: {} };
    for (const r of rows) { const i = r.what.indexOf(":"); if (i < 0) out.all[r.what] = r.n; else (out[r.what.slice(0, i)] ||= []).push([r.what.slice(i + 1), r.n]); }
    const t = await one(env.DB, "SELECT (SELECT count(*) FROM users WHERE made >= ?1 AND key != 'nod') joined, (SELECT count(DISTINCT user) FROM slips WHERE made >= ?1 AND user IS NOT NULL) savers, (SELECT count(*) FROM msgs WHERE made >= ?1) msgs, (SELECT count(*) FROM follows WHERE made >= ?1) follows, (SELECT count(*) FROM nods WHERE made >= ?1) nods, (SELECT count(*) FROM rooms) rooms, (SELECT count(*) FROM lines WHERE made >= ?1 AND kind = '') lines", Date.parse(`${from}T00:00+01:00`)); return { crowd: { days: n, since: first?.d || null, ...out, ...t } };
  },
  "GET reports": async ({ env }) => ({ reports: (await all(env.DB, "SELECT r.a, r.b, r.why, r.said, r.made, x.name who, y.name whom, (SELECT count(DISTINCT a) FROM reports z WHERE z.b = r.b) times FROM reports r JOIN users x ON x.id = r.a JOIN users y ON y.id = r.b WHERE r.done = 0 ORDER BY r.made DESC LIMIT 50")).map((r) => ({ ...r, said: JSON.parse(r.said) })) }),
  "POST settled": async ({ env, body }) => { await run(env.DB, "UPDATE reports SET done = 1, said = '[]' WHERE a = ? AND b = ?", +body.a || 0, +body.b || 0); return { ok: true }; },
  "GET people": async ({ env, q, more, arg }) => { const f = Object.hasOwn(SOME, arg || "") ? SOME[arg](now()) : "1", w = q.replace(/[^A-Za-z0-9_]/g, "").toLowerCase().slice(0, 16).replace(/_/g, "\\_"); return { people: await all(env.DB, `SELECT u.name, u.made, (SELECT max(seen) FROM sessions s WHERE s.user = u.id) seen, (SELECT count(*) FROM slips s WHERE s.user = u.id) slips FROM users u WHERE u.key != 'nod' AND ${f} AND u.key LIKE ? ESCAPE '\\' ORDER BY ${w ? "length(u.key), u.key" : "u.id DESC"} LIMIT 51 OFFSET ?`, `${w}%`, more) }; },
  "GET person": async ({ env, arg }) => {
    const u = await find(env.DB, arg), r = await one(env.DB, "SELECT (SELECT max(seen) FROM sessions WHERE user = ?1) seen, (SELECT data FROM pics WHERE user = ?1) pic, (SELECT count(*) FROM slips WHERE user = ?1) slips, (SELECT count(*) FROM slips WHERE user = ?1 AND proved = 1 AND state = 'won') won, (SELECT count(*) FROM slips WHERE user = ?1 AND proved = 1 AND state = 'lost') lost, (SELECT count(*) FROM follows WHERE a = ?1) follows, (SELECT count(*) FROM follows WHERE b = ?1) followers, (SELECT count(*) FROM blocks WHERE b = ?1) blocked, (SELECT count(*) FROM sent WHERE a = ?1) sent, (SELECT count(*) FROM msgs WHERE a = ?1) msgs, (SELECT count(DISTINCT a) FROM reports WHERE b = ?1) reported, (SELECT total(fair) FROM slips WHERE user = ?1 AND proved = 1 AND state IN ('won', 'lost')) e, (SELECT total(fair * (1 - fair)) FROM slips WHERE user = ?1 AND proved = 1 AND state IN ('won', 'lost')) v, (SELECT count(*) FROM subs WHERE user = ?1) phones, (SELECT count(*) FROM mates WHERE user = ?1 AND state = 'in') climbs, (SELECT count(*) FROM calls WHERE user = ?1) calls, (SELECT total(pts) FROM calls WHERE user = ?1) points", u.id); return { person: { name: u.name, made: u.made, hidden: !!u.hidden, ...r, rating: rating(r) } };
  },
  "POST code": async ({ env, body }) => { const u = await find(env.DB, body.name); await calm(env.DB, "desk code", 60, DAY, "Enough codes for today"); const code = await wayBack(env.DB, u.id, sha); await run(env.DB, "INSERT INTO notes (user, ref, title, body, url, made) VALUES (?, 'code', 'New recovery code', ?, '/#/you', ?)", u.id, "Nod's owner made you one. If you didn't ask for it, make a new one under Settings.", now()); return { code, name: u.name }; },
  "POST unpic": async ({ env, body }) => { const u = await find(env.DB, body.name); await env.DB.prepare("DELETE FROM pics WHERE user = ?").bind(u.id).run(); return { ok: true }; },
  "POST remove": async ({ env, body }) => { const u = await find(env.DB, body.name); if (body.sure !== u.name) throw new No(400, "Type the name exactly"); await forget(env.DB, u.id); return { ok: true }; },
  "POST say": async ({ env, body, soon }) => {
    const t = (x, n) => String(x ?? "").replace(/\s+/g, " ").trim().slice(0, n), title = t(body.title, 50), text = t(body.body, 160); if (!title || !text) throw new No(400, "It needs a title and a message");
    const old = await mark(env.DB, "news") || []; if (old.some((x) => x.title === title && x.body === text && now() - x.at < 36e5)) throw new No(409, "You've just sent that one"); await calm(env.DB, "desk say", 5, DAY, "Five a day is plenty. Try again tomorrow.");
    const at = now(), say = JSON.stringify({ title, body: text, url: "/#/today", tag: "news", i: `news-${at}` }), [a, b] = await env.DB.batch([env.DB.prepare("INSERT INTO outbox (sub, say, made) SELECT id, ?, ? FROM subs WHERE instr(',' || prefs || ',', ',news,') > 0").bind(say, at), env.DB.prepare("INSERT INTO notes (user, ref, title, body, url, made) SELECT id, ?, ?, ?, '/#/today', ? FROM users WHERE key != 'nod'").bind(`news-${at}`, title, text, at)]);
    await noted(env, `news-${at}`, { title, body: text }, a.meta.changes, at, "news").run(); await setMark(env.DB, "news", [{ title, body: text, at, phones: a.meta.changes, people: b.meta.changes }, ...old].slice(0, 10)); soon(drain(env, 30, true)); return { phones: a.meta.changes, people: b.meta.changes };
  },
  // what people wrote to Nod, and answering as Nod. A message from Nod to everybody lands in each one's messages, with an alert
  "GET mail": async ({ env }) => ({ mail: await mail(env.DB) }),
  "GET talk": async ({ env, arg }) => { const u = await find(env.DB, arg); return { with: u.name, said: (await talk(env.DB, await self(env.DB), u.id)).said }; },
  // a voice note or a photo somebody sent to Nod, and only to Nod
  "GET media": async ({ env, arg }) => { const m = await fetchOne(env.DB, await self(env.DB), arg); if (!m?.data) throw new No(404, "It's gone"); return { type: m.type, data: m.data }; },
  "POST answer": async ({ env, body, soon }) => {
    const u = await find(env.DB, body.name), text = String(body.text ?? "").trim().slice(0, 500), id = await self(env.DB); if (!text) throw new No(400, "Write something first");
    await write(env.DB, id, u.id, text); await ping(env, u.id, { title: "nod", body: text.length > 120 ? `${text.slice(0, 117)}...` : text, url: "/#/chat/nod", tag: "chat-nod", from: "nod" }); soon(drain(env, 10, true)); return { said: (await talk(env.DB, id, u.id)).said };
  },
  "POST everyone": async ({ env, body, soon }) => {
    const text = String(body.text ?? "").replace(/\r/g, "").trim().slice(0, 500), at = now(); if (text.length < 2) throw new No(400, "Write something first"); await calm(env.DB, "desk everyone", 8, DAY, "Eight a day is plenty. Try again tomorrow.");
    const who = Object.hasOwn(SOME, body.who || "") ? body.who : "all", people = await everyone(env.DB, text, false, who), id = `letter-${at}`, say = JSON.stringify({ i: id, title: "A message from Nod", body: text.replaceAll("{name}", "you").replace(/\s+/g, " ").slice(0, 120), url: "/#/chat/nod", tag: "chat-nod", from: "nod" }), r = await run(env.DB, `INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s JOIN users u ON u.id = s.user WHERE ${SOME[who](at)} AND instr(',' || s.prefs || ',', ',people,') > 0`, say, at); await noted(env, id, { title: `Message to ${{ all: "everyone", quiet: "people gone quiet", fresh: "new people", slipless: "people without a slip", silent: "people without alerts" }[who]}`, body: text.slice(0, 160) }, r.meta.changes, at, "letter").run(); soon(drain(env, 30, true)); return { people, phones: r.meta.changes };
  },
  "POST doors": async ({ env, body }) => { await setMark(env.DB, "doors", body.open ? "open" : "closed"); return { doors: !!body.open }; },
  "POST contact": async ({ env, body }) => {
    const [email, phone] = [body.email, body.phone].map((x) => String(x ?? "").trim()), n = phone.replace(/\D/g, "").length; if (email && (email.length > 100 || !/^[\w.+-]+@[\w-]+(\.[\w-]+)+$/.test(email))) throw new No(400, "That email doesn't look right"); if (phone && (!/^\+?[\d ]{7,20}$/.test(phone) || n < 7 || n > 15)) throw new No(400, "That number doesn't look right");
    await setMark(env.DB, "contact", { email, phone }); return { contact: { email, phone } };
  },
  "POST wake": async ({ env }) => { const w = await mark(env.DB, "wake"); if (w && now() - w < 10 * 6e4) throw new No(409, "It's already on its way"); await setMark(env.DB, "wake", now()); return { ok: true }; },
  "POST clear": async ({ env, body }) => { await (body.k ? run(env.DB, "DELETE FROM problems WHERE k = ?", String(body.k)) : run(env.DB, "DELETE FROM problems")); return { ok: true }; },
  // the helpers (people/helpers.js): one of them rests or works again; a repair goes live or is thrown away; a fault is told in the owner's words
  "POST rest": async ({ env, body }) => { const who = WORKS.find((k) => k === body.who); if (!who) throw new No(400, "There is no such helper"); const resting = [...new Set([...(await mark(env.DB, "resting") || []).filter((k) => k !== who), ...(body.on ? [] : [who])])]; await setMark(env.DB, "resting", resting); return { resting }; },
  "POST order": async ({ env, body }) => {
    const what = ["live", "gone", "say"].find((k) => k === body.do), said = String(body.said ?? "").replace(/\s+/g, " ").trim().slice(0, 300); if (!what) throw new No(400, "Yes or no"); if (await mark(env.DB, "order")) throw new No(409, "One thing at a time. Try again in two minutes.");
    let key = String(body.key || ""); if (what === "say") { if (said.length < 8) throw new No(400, "A little more, so it knows where to look"); await calm(env.DB, "desk order", 6, DAY, "Six a day is what it can do for free. Try again tomorrow."); key = (await sha(said + now())).slice(0, 16); await run(env.DB, "INSERT INTO problems (k, said, place, phone, n, first, last, state) VALUES (?1, ?2, 'the owner', '', 1, ?3, ?3, 'asked')", key, said, now()); } else if (!/^[0-9a-f]{8,16}$/.test(key)) throw new No(400, "Which one?");
    await setMark(env.DB, "order", { do: what, key, said }); return { ok: true };
  },
  // talking to a helper (people/talk.js): what was said, a question, starting over; and what all of them should remember
  "GET said": async ({ env, arg }) => { if (!Object.hasOwn(BOOK, arg || "")) throw new No(404, "There is no such helper"); return { said: await said(env.DB, arg), house: await mark(env.DB, "house") || [] }; },
  "POST ask": async ({ env, body }) => {
    const text = String(body.text ?? "").replace(/\s+/g, " ").trim().slice(0, 1000), who = Object.hasOwn(BOOK, body.who || "") && body.who; if (!who) throw new No(400, "There is no such helper"); if (text.length < 2) throw new No(400, "Write something first"); const AI = env.AI || (env.TRY && TRIAL); if (!AI) throw new No(503, "The helpers can't talk right now");
    await calm(env.DB, "desk ask", 35, DAY, "Thirty-five questions a day is what they can think about for free. Try again tomorrow."); try { return { said: await ask({ ...env, DB: env.DB, SITE: env.SITE, AI }, who, text) }; } catch (e) { console.error(e); throw new No(503, /free thinking|No mind/.test(e.message) ? e.message : "It didn't answer. Ask again."); }
  },
  "POST hush": async ({ env, body }) => { await forgetTalk(env.DB, String(body.who || "")); return { said: [] }; },
  "POST note": async ({ env, body }) => { const old = await mark(env.DB, "house") || [], t = String(body.text ?? "").replace(/\s+/g, " ").trim().slice(0, 200), house = body.off ? old.filter((x) => x !== t) : t && !old.includes(t) ? [...old, t].slice(-25) : old; await setMark(env.DB, "house", house); return { house }; },
  "GET alertkey": async ({ env }) => ({ key: (await identity(env.DB)).pub }),
  "POST alerts": async ({ env, body, soon }) => { const { endpoint, keys } = body.sub || {}; if (!known(endpoint, env.TRY) || String(endpoint).length > 900 || !/^[\w-]{80,100}$/.test(keys?.p256dh || "") || !/^[\w-]{16,40}$/.test(keys?.auth || "")) throw new No(400, "This browser can't take alerts");
    const id = await phone(env.DB, body.sub, null, "desk"); if (body.hello) { await run(env.DB, "INSERT INTO outbox (sub, say, made) VALUES (?, ?, ?)", id, JSON.stringify({ title: "Alerts are on", body: "You'll hear if Nod needs you, and how the day went at ten at night.", url: "/#now", tag: "hello" }), now()); soon(drain(env, 5, true)); } return { ok: true }; },
  "POST silence": async ({ env, body }) => { await run(env.DB, "DELETE FROM subs WHERE endpoint = ? AND prefs = 'desk'", String(body.endpoint)); return { ok: true }; },
};

export async function onRequest({ request, env, params, waitUntil }) {
  const say = (x, status = 200, c) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex", ...(c ? { "Set-Cookie": c } : {}) } });
  try {
    const [what, arg] = params.path || [], name = `${request.method} ${what}`, act = Object.hasOwn(DOOR, name) ? DOOR[name] : Object.hasOwn(OWNER, name) ? OWNER[name] : null, url = new URL(request.url); if (!act) return say({ error: "There is nothing here" }, 404);
    let body = {}; if (request.method === "POST") {
      const o = request.headers.get("Origin"); if (!o || new URL(o).host !== url.host || !/^application\/json/.test(request.headers.get("Content-Type") || "")) return say({ error: "Not from here" }, 403);
      const t = await request.text(); if (t.length > 1e4) return say({ error: "Too big" }, 413); try { body = JSON.parse(t) || {}; } catch { return say({ error: "That can't be read" }, 400); }
    }
    const raw = /(?:^|;\s*)__Host-desk=([0-9a-f]{64})/.exec(request.headers.get("Cookie") || "")?.[1], token = raw && await sha(raw), s = token && await one(env.DB, "SELECT seen FROM desk WHERE token = ? AND seen > ?", token, now() - LONG), me = s ? { token, raw, seen: s.seen } : null;
    if (Object.hasOwn(OWNER, name) && !me) return say({ error: "Sign in first" }, 401);
    const { _cookie, ...out } = await act({ env, me, body, soon: (p) => waitUntil(p.catch((e) => console.error(e))), arg: arg && decodeURIComponent(arg), q: url.searchParams.get("q") || "", more: Math.max(0, Math.min(1e6, parseInt(url.searchParams.get("more")) || 0)), ip: request.headers.get("CF-Connecting-IP") || "here" }); return say(out, 200, _cookie);
  } catch (e) { if (e instanceof No) return say({ error: e.message }, e.status); console.error(e); return say({ error: "Something went wrong. Try again." }, 500); }
}
