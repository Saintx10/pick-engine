// PEOPLE: profiles, saved slips, following, sending. Everything the app asks under /api/ is answered here.
// Two rules: a slip is always built from Nod's own card, never from what a phone claims it was; and only slips made before kick-off count.
import { leg } from "../../public/js/names.js";
import { file, ping, settle, tell, tellAll, told, tick, KINDS } from "../../people/alerts.js";
import { drain, identity, known, phone } from "../../people/push.js";
import { buzz, count, forget, heard, mark, problem, wayBack } from "../../people/desk.js";
import * as G from "../../people/group.js";
import * as C from "../../people/climbs.js";
import { book, MOST as HOLDS } from "../../people/codes.js";
import * as Calls from "../../people/calls.js";
import { far } from "../../public/js/ladder.js";
import { greet, NOD } from "../../people/nod.js";
import * as Chat from "../../people/chat.js";
import { chats, fair, FEEL, feel, fromThem, LONG, may, NEED, NO, ours, rating, report, seek, talk, TALLY, unsay, wipe, write } from "../../people/folk.js";

const NAME = /^[A-Za-z0-9_]{3,16}$/, TAKEN = new Set(["nod", "admin", "support", "help", "official", "you", "me", "everyone", "sportybet"]), KEY = /^[0-9a-f]{64}$/;
const DAY = 864e5, now = () => Date.now();
class No extends Error { constructor(status, text) { super(text); this.status = status; } }
const hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const random = (n) => hex(crypto.getRandomValues(new Uint8Array(n)));
const sha = async (s) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
const same = (a, b) => { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const cookie = (t, age = 400 * 86400) => `__Host-nod=${t}; Path=/; Max-Age=${age}; Secure; HttpOnly; SameSite=Lax`;

const one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();

// the picture on an alert: theirs, if they have one
const face = async (db, me) => { const p = await one(db, "SELECT made FROM pics WHERE user = ?", me.id); return p ? { icon: `/api/pic/${me.name}?v=${p.made}` } : {}; };
// not too often: `n` times in `ms`
async function calm(db, k, n, ms, text) {
  const t = now(), c = await one(db, "SELECT count(*) n FROM tries WHERE k = ? AND at > ?", k, t - ms);
  if (c.n >= n) throw new No(429, text);
  await db.batch([db.prepare("INSERT INTO tries (k, at) VALUES (?, ?)").bind(k, t), ...(Math.random() < .05 ? [db.prepare("DELETE FROM tries WHERE at < ?").bind(t - 2 * DAY)] : [])]);
}

/* ---------- slips ---------- */
const COLS = "s.id, s.user, s.day, s.made, s.odds, s.legs, s.proved, s.state", LIKED = (me) => `(SELECT count(*) FROM nods n WHERE n.slip = s.id) nods, EXISTS (SELECT 1 FROM nods n WHERE n.slip = s.id AND n.user = ${+me?.id || -1}) nodded`;
const shape = (r) => ({ sid: r.id, day: r.day, made: r.made, odds: r.odds, legs: JSON.parse(r.legs), state: r.state, proved: !!r.proved, ...(r.by && !r.shy ? { by: r.by, ...(r.e != null ? { rated: rating(r) } : {}) } : {}), ...(r.nods != null ? { nods: r.nods, nodded: !!r.nodded } : {}) });
async function build(env, picks) {
  if (!Array.isArray(picks) || !picks.length || picks.length > 15) throw new No(400, "That slip can't be read");
  const board = await file(env, "board.json"); if (!board) throw new No(503, "Nod's card can't be read right now");
  const by = new Map(board.picks.map((p) => [p.id, p])), seen = new Set(), legs = [], files = {};
  for (const x of picks) { const p = /^([xpb]\d+|s)$/.test(String(x?.[1])) && by.get(String(x[0])), d = p && p.kickoff.slice(0, 10); if (d && !(d in files)) files[d] = await file(env, `more/${d}.json`); }
  for (const x of picks) { const p = by.get(String(x?.[0])), l = p && leg(p, String(x[1]), files[p.kickoff.slice(0, 10)]?.[p.id]); if (!l || seen.has(p.id)) throw new No(409, "The card has changed. Make the slip again."); seen.add(p.id); legs.push(l); }
  legs.sort((a, b) => a.kickoff.localeCompare(b.kickoff) || a.id.localeCompare(b.id));
  return { day: board.day, legs, odds: legs.reduce((a, l) => a * l.odds, 1), proved: legs.every((l) => Date.parse(l.kickoff) > now()) };
}
const bets = (legs) => legs.map((l) => `${l.id}.${l.bet}`).sort().join();
async function keep(env, user, s) {
  const id = random(5), b = bets(s.legs), f = fair(s.odds, s.legs.length);
  if (user != null) await run(env.DB, "INSERT INTO slips (id, user, day, made, odds, legs, bets, proved, fair) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (user, day, bets) DO UPDATE SET gone = 0", id, user, s.day, now(), s.odds, JSON.stringify(s.legs), b, +s.proved, f);
  else await run(env.DB, "INSERT INTO slips (id, user, day, made, odds, legs, bets, proved, fair) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?)", id, s.day, now(), s.odds, JSON.stringify(s.legs), b, +s.proved, f);
  return shape(user != null ? await one(env.DB, `SELECT ${COLS} FROM slips s WHERE user = ? AND day = ? AND bets = ?`, user, s.day, b) : await one(env.DB, `SELECT ${COLS} FROM slips s WHERE id = ?`, id));
}

/* ---------- people ---------- */
const score = (r) => ({ won: r.won, lost: r.lost, rating: rating(r), toRate: Math.max(0, NEED - r.won - r.lost) });          // toRate: finished slips still missing for a rating
const person = (r) => ({ name: r.name, hidden: !!r.hidden, ...(r.hidden ? { won: 0, lost: 0, rating: null } : score(r)), followers: r.followers, following: !!r.following });
// a name somebody had before still leads to them for sixty days
const KEPT = 60 * DAY;
async function find(db, name) { const k = NAME.test(name || "") && name.toLowerCase(), u = k && (await one(db, "SELECT id, name, hidden, made FROM users WHERE key = ?", k) || await one(db, "SELECT u.id, u.name, u.hidden, u.made FROM olds o JOIN users u ON u.id = o.user WHERE o.key = ? AND o.made > ?", k, now() - KEPT)); if (!u) throw new No(404, "Nobody has that name"); return u; }
const blocked = async (db, a, b) => !!(await one(db, "SELECT 1 x FROM blocks WHERE (a = ? AND b = ?) OR (a = ? AND b = ?)", a, b, b, a));
async function enter(env, user) { const t = random(32); await run(env.DB, "INSERT INTO sessions (token, user, seen) VALUES (?, ?, ?)", await sha(t), user, now()); return cookie(t); }
const lock = async (key) => { const salt = random(16); return [salt, await sha(salt + key)]; };
async function check(db, me, key) { const u = await one(db, "SELECT salt, hash FROM users WHERE id = ?", me.id); if (!KEY.test(key || "") || !same(await sha(u.salt + key), u.hash)) throw new No(403, "That's not your password"); }
async function mine(env, me) {
  const [n, f, g, w, code, mail, room] = await env.DB.batch(["SELECT count(*) n, (SELECT title FROM notes WHERE user = ?1 AND seen = 0 ORDER BY id DESC LIMIT 1) last FROM notes WHERE user = ?1 AND seen = 0", "SELECT count(*) n FROM follows WHERE a = ?", "SELECT count(*) n FROM follows WHERE b = ?", `SELECT u.dm, u.shy, ${TALLY} FROM users u WHERE u.id = ?`, "SELECT code IS NOT NULL n FROM users WHERE id = ?", "SELECT count(*) n FROM msgs m WHERE b = ?1 AND seen = 0 AND (till IS NULL OR till > unixepoch() * 1000) AND NOT EXISTS (SELECT 1 FROM ways w WHERE w.user = ?1 AND w.chat = 'u' || m.a AND w.mute > unixepoch() * 1000) AND NOT EXISTS (SELECT 1 FROM blocks k WHERE k.a = ?1 AND k.b = m.a)", G.FRESH].map((q) => env.DB.prepare(q).bind(me.id)));
  return { name: me.name, hidden: !!me.hidden, unread: n.results[0].n, last: n.results[0].last, follows: f.results[0].n, followers: g.results[0].n, ...score(w.results[0]), dm: !!w.results[0].dm, shy: !!w.results[0].shy, mail: mail.results[0].n + room.results[0].n, code: !!code.results[0].n };
}

const DO = {
  /* anyone */
  // a slip's booking code for SportyBet
  "POST ticket": async ({ env, body, ip }) => {
    const l = (Array.isArray(body.legs) ? body.legs : []).slice(0, HOLDS).map((x) => [String(x?.[0] ?? ""), String(x?.[1] ?? "")]); if (!l.length) throw new No(400, "There is nothing on that slip"); await calm(env.DB, `ticket ${ip}`, 40, 36e5, "That's a lot of codes. Wait an hour.");
    const { wrong, ...x } = await book(env, l); if (wrong) throw new No(409, wrong); return x;
  },
  "GET tick": ({ env }) => tick(env),
  // how many, never who: a phone says "opened today", "a slip saved". Which town and what kind of phone are only added to that day's totals (people/desk.js).
  "POST hello": async ({ env, body, ip, at }) => { const w = heard(body, at); if (w.length) { await calm(env.DB, `hello ${ip}`, 1500, DAY, "Enough for today"); await count(env.DB, w); } return { ok: true }; },
  "POST oops": async ({ env, body, ip }) => { const t = (x, n) => String(x ?? "").replace(/\s+/g, " ").slice(0, n), said = t(body.said, 200), place = t(body.place, 80), mark = t(body.mark, 12).replace(/[^\w-]/g, ""); if (said) { await calm(env.DB, `oops ${ip}`, 40, DAY, "Enough for today"); await problem(env.DB, (await sha(said + place)).slice(0, 16), { said, place, phone: t(body.phone, 40), mark }); } return { ok: true }; },
  // how to reach whoever runs Nod: written in the owner's app, never in the code
  "GET contact": async ({ env }) => ({ email: "", phone: "", ...(await mark(env.DB, "contact")) }),
  // moving from the browser into the app: what this phone knows waits here ten minutes, under a key that works once. Signed in there, signed in here; and the old address for alerts ends
  "POST move": async ({ env, me, body, ip }) => { await calm(env.DB, `move ${ip}`, 20, 36e5, "Enough for now. Try again in an hour."); const d = JSON.stringify({ data: Object.fromEntries(Object.entries(body.data || {}).filter(([k, v]) => /^nod\.[\w.*-]{1,40}$/.test(k) && typeof v === "string")), endpoint: String(body.endpoint || "").slice(0, 900) }), token = random(16); await run(env.DB, "INSERT INTO moves (token, user, data, made) VALUES (?, ?, ?, ?)", await sha(token), me?.id ?? null, d, now()); return { token }; },
  "POST arrive": async ({ env, body, ip }) => {
    await calm(env.DB, `arrive ${ip}`, 40, 36e5, "Too many tries. Wait an hour."); const r = /^[0-9a-f]{32}$/.test(body.token || "") && await one(env.DB, "DELETE FROM moves WHERE token = ? AND made > ? RETURNING user, data", await sha(body.token), now() - 6e5); if (!r) throw new No(404, "That took too long. Start again from the old Nod.");
    const { data, endpoint } = JSON.parse(r.data); if (endpoint) await run(env.DB, "DELETE FROM subs WHERE endpoint = ? AND user IS ?", endpoint, r.user); return { data, ...(r.user ? { _cookie: await enter(env, r.user) } : {}) };
  },
  "GET alertkey": async ({ env }) => ({ key: (await identity(env.DB)).pub }),
  // this phone wants alerts, and of these kinds. With a profile they are its owner's; without one, its own slips' and the day's picks.
  "POST alerts": async ({ env, me, body, ip }) => {
    const { endpoint, keys } = body.sub || {}, prefs = KINDS.filter((k) => body.prefs?.[k] !== false).join(); if (!known(endpoint, env.TRY) || String(endpoint).length > 900 || !/^[\w-]{80,100}$/.test(keys?.p256dh || "") || !/^[\w-]{16,40}$/.test(keys?.auth || "")) throw new No(400, "This browser can't take alerts");
    await calm(env.DB, `alerts ${ip}`, 300, DAY, "Enough for today"); await phone(env.DB, body.sub, me?.id ?? null, prefs);
    if (body.old && body.old !== endpoint) await run(env.DB, "DELETE FROM subs WHERE endpoint = ?", String(body.old)); return { ok: true };
  },
  "POST silence": async ({ env, body }) => { const s = await one(env.DB, "SELECT id FROM subs WHERE endpoint = ?", String(body.endpoint)); if (s) await env.DB.batch(["DELETE FROM watch WHERE sub = ?", "DELETE FROM outbox WHERE sub = ?", "DELETE FROM subs WHERE id = ?"].map((q) => env.DB.prepare(q).bind(s.id))); return { ok: true }; },
  "POST watch": async ({ env, body }) => {
    const s = await one(env.DB, "SELECT id FROM subs WHERE endpoint = ?", String(body.endpoint)), x = s && await one(env.DB, "SELECT id FROM slips WHERE id = ?", String(body.sid)); if (!x) throw new No(404, "That slip is gone");
    if (body.off) await run(env.DB, "DELETE FROM watch WHERE slip = ? AND sub = ?", x.id, s.id); else { await calm(env.DB, `watch ${s.id}`, 150, DAY, "Enough for today"); await run(env.DB, "INSERT INTO watch (slip, sub, label) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", x.id, s.id, body.label === "climb" ? "climb" : ""); } return { ok: true };
  },
  "POST join": async ({ env, body, ip }) => {
    const { name, key } = body; if (!NAME.test(name || "")) throw new No(400, "3 to 16 letters, numbers or _"); if (!KEY.test(key || "")) throw new No(400, "Something is off with that password");
    if (TAKEN.has(name.toLowerCase())) throw new No(409, "That name is taken");
    if (await mark(env.DB, "doors") === "closed") throw new No(403, "New profiles are paused for now. Nod works without one.");
    await calm(env.DB, `join ${ip}`, env.TRY ? 1e6 : 120, DAY, "Too many new profiles from here today. Try again tomorrow.");
    if (await one(env.DB, "SELECT 1 x FROM olds WHERE key = ? AND made > ?", name.toLowerCase(), now() - KEPT)) throw new No(409, "That name is taken");
    const [salt, hash] = await lock(key), r = await run(env.DB, "INSERT INTO users (name, key, salt, hash, made) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING", name, name.toLowerCase(), salt, hash, now());
    if (!r.meta.changes) throw new No(409, "That name is taken");
    const u = await one(env.DB, "SELECT id, name, hidden FROM users WHERE key = ?", name.toLowerCase());
    await greet(env.DB, u).catch((e) => console.error(e)); return { me: await mine(env, u), _cookie: await enter(env, u.id) };
  },
  "POST in": async ({ env, body, ip }) => {
    const n = String(body.name || "").toLowerCase(), wrong = new No(403, "Wrong name or password");
    if (!NAME.test(n) || !KEY.test(body.key || "")) throw wrong;
    await calm(env.DB, `in ${ip} ${n}`, 8, 15 * 60e3, "Too many tries. Wait 15 minutes."); await calm(env.DB, `in ${n}`, 40, 36e5, "Too many tries. Wait an hour.");
    const u = await one(env.DB, "SELECT id, name, hidden, salt, hash FROM users WHERE key = ?", n); if (!same(await sha((u?.salt || "") + body.key), u?.hash || "0".repeat(64))) throw wrong;
    await run(env.DB, "DELETE FROM tries WHERE k = ?", `in ${ip} ${n}`);
    return { me: await mine(env, u), _cookie: await enter(env, u.id) };
  },
  "POST reset": async ({ env, body, ip }) => {
    const n = String(body.name || "").toLowerCase(), code = String(body.code || "").toUpperCase().replace(/[^A-Z0-9]/g, ""); if (!NAME.test(n) || !KEY.test(body.key || "")) throw new No(403, "Wrong name or code");
    await calm(env.DB, `reset ${n}`, 6, 36e5, "Too many tries. Wait an hour."); await calm(env.DB, `reset ${ip}`, 60, 36e5, "Too many tries. Wait an hour.");
    const u = await one(env.DB, "SELECT id, name, hidden, code FROM users WHERE key = ?", n); if (!u?.code || !same(await sha(code), u.code)) throw new No(403, "Wrong name or code");
    const [salt, hash] = await lock(body.key); await env.DB.batch([env.DB.prepare("UPDATE users SET salt = ?, hash = ?, code = NULL WHERE id = ?").bind(salt, hash, u.id), env.DB.prepare("DELETE FROM sessions WHERE user = ?").bind(u.id)]);
    return { me: await mine(env, u), _cookie: await enter(env, u.id) };
  },
  "GET me": async ({ env, me, token }) => {
    if (!me) return { me: null };
    let _cookie; if (now() - me.seen > DAY / 2) { await run(env.DB, "UPDATE sessions SET seen = ? WHERE token = ?", now(), await sha(token)); _cookie = cookie(token); }
    return { me: await mine(env, me), _cookie };
  },
  "GET s": async ({ env, me, arg }) => {
    const r = /^[0-9a-f]{10}$/.test(arg || "") && await one(env.DB, `SELECT ${COLS}, ${LIKED(me)}, ${TALLY}, u.name by, u.hidden shy FROM slips s LEFT JOIN users u ON u.id = s.user WHERE s.id = ? AND s.gone = 0`, arg); if (!r) throw new No(404, "That slip is gone");
    return { slip: { ...shape((await settle(env, [r]))[0]), mine: !!me && r.user === me.id } };
  },
  "POST share": async ({ env, me, body, ip }) => { const s = await build(env, body.legs); await calm(env.DB, `share ${ip}`, 200, DAY, "Too many slips today"); return { slip: await keep(env, me && !body.apart ? me.id : null, s) }; },
  "GET u": async ({ env, me, arg }) => {
    const u = await find(env.DB, arg), own = me?.id === u.id; if (me && !own && await blocked(env.DB, me.id, u.id)) { const b = await one(env.DB, "SELECT 1 x FROM blocks WHERE a = ? AND b = ?", me.id, u.id); if (b) return { person: { name: u.name, blocked: true }, slips: [] }; throw new No(404, "Nobody has that name"); }
    const show = own || !u.hidden, rows = show ? await settle(env, await all(env.DB, `SELECT ${COLS}, ${LIKED(me)} FROM slips s WHERE s.user = ? AND s.proved = 1 AND s.gone = 0 ORDER BY s.made DESC LIMIT 40`, u.id)) : [];
    const p = await one(env.DB, `SELECT u.name, u.hidden, ${TALLY}, EXISTS (SELECT 1 FROM follows f WHERE f.a = ? AND f.b = u.id) following, EXISTS (SELECT 1 FROM follows f WHERE f.b = ? AND f.a = u.id) back, (SELECT count(*) FROM follows f WHERE f.a = u.id) follows FROM users u WHERE u.id = ?`, me?.id ?? -1, me?.id ?? -1, u.id);
    return { person: { ...person(p), ...(own ? score(p) : {}), follows: p.follows, back: !!p.back, own, ...(me && !own ? { write: await may(env.DB, me.id, u.id) } : {}) }, slips: rows.map(shape) };
  },
  "GET find": async ({ env, me, q }) => {
    const id = me?.id ?? -1, w = q.replace(/[^A-Za-z0-9_]/g, "").toLowerCase().slice(0, 16).replace(/_/g, "\\_");
    return { people: (await all(env.DB, `SELECT u.name, u.hidden, ${TALLY}, EXISTS (SELECT 1 FROM follows f WHERE f.a = ?1 AND f.b = u.id) following FROM users u WHERE u.id != ?1 AND ${w ? "u.key LIKE ?2 ESCAPE '\\'" : "u.hidden = 0 AND ?2 = ?2"} AND NOT EXISTS (SELECT 1 FROM blocks b WHERE (b.a = u.id AND b.b = ?1) OR (b.a = ?1 AND b.b = u.id)) AND u.key != 'nod' ORDER BY ${w ? "length(u.key), u.key" : "followers DESC, won DESC, u.id DESC"} LIMIT 20`, id, `${w}%`)).map(person) };
  },
  // everybody's: the newest slips, and who picks best. Only of people who show theirs.
  "GET latest": async ({ env, me }) => { const slips = (await settle(env, await all(env.DB, `SELECT ${COLS}, ${LIKED(me)}, ${TALLY}, u.name by FROM slips s JOIN users u ON u.id = s.user AND u.hidden = 0 WHERE s.proved = 1 AND s.gone = 0 AND s.made > ?2 AND s.user != ?1 AND NOT EXISTS (SELECT 1 FROM blocks b WHERE (b.a = u.id AND b.b = ?1) OR (b.a = ?1 AND b.b = u.id)) ORDER BY s.made DESC LIMIT 40`, me?.id ?? -1, now() - 7 * DAY))).map(shape); return { slips, hot: hot(slips) }; },
  "GET best": async ({ env, me }) => {
    const id = me?.id ?? -1, p = (await all(env.DB, `SELECT u.name, u.hidden, ${TALLY}, EXISTS (SELECT 1 FROM follows f WHERE f.a = ?1 AND f.b = u.id) following FROM users u WHERE u.hidden = 0 AND u.key != 'nod' AND NOT EXISTS (SELECT 1 FROM blocks b WHERE (b.a = u.id AND b.b = ?1) OR (b.a = ?1 AND b.b = u.id)) ORDER BY won + lost DESC, u.id DESC LIMIT 300`, id)).map(person);
    return { people: p.sort((a, b) => (b.rating || 0) - (a.rating || 0) || b.won + b.lost - a.won - a.lost || b.followers - a.followers).slice(0, 50) };
  },
};
// what more than one person has on, of the matches still to start: the three most of them share
function hot(slips) {
  const by = new Map(); for (const s of slips) for (const l of s.legs) if (Date.parse(l.kickoff) > now()) { const k = `${l.id}.${l.bet}`, x = by.get(k) || { id: l.id, bet: l.bet, say: l.say, who: new Set() }; x.who.add(s.by); by.set(k, x); }
  return [...by.values()].filter((x) => x.who.size > 1).sort((a, b) => b.who.size - a.who.size).slice(0, 3).map(({ who, ...x }) => ({ ...x, n: who.size }));
}
// who has a picture, and since when: the app shows theirs in place of the dots
DO["GET pics"] = async ({ env, me }) => ({ pics: Object.fromEntries((await all(env.DB, "SELECT u.name, p.made FROM pics p JOIN users u ON u.id = p.user WHERE u.hidden = 0 OR ? ORDER BY p.made DESC LIMIT 3000", me ? 1 : 0)).map((r) => [r.name.toLowerCase(), r.made])) });
const kind = (b) => (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff ? "image/jpeg" : String.fromCharCode(...b.slice(0, 4), ...b.slice(8, 12)) === "RIFFWEBP" ? "image/webp" : "");
const raw = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const photo = (x) => { const s = String(x || ""); let b; try { b = raw(s); } catch { b = []; } if (b.length < 200 || b.length > 92160 || !kind(b)) throw new No(400, "That picture can't be used. Try another."); return s; }, picture = (data) => { const b = raw(data); return new Response(b, { headers: { "Content-Type": kind(b), "Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'" } }); };
DO["GET gpic"] = async ({ env, arg }) => { const r = /^[0-9a-f]{10}$/.test(arg || "") && await one(env.DB, "SELECT pic FROM rooms WHERE id = ?", arg); if (!r?.pic) throw new No(404, "No picture"); return picture(r.pic); };
DO["GET pic"] = async ({ env, arg }) => { const u = await find(env.DB, arg), p = await one(env.DB, "SELECT data FROM pics WHERE user = ?", u.id); if (!p) throw new No(404, "No picture"); return picture(p.data); };
DO["GET invite"] = async ({ env, me, arg }) => { const g = await G.byLink(env.DB, arg); if (!g) throw new No(404, "That invite no longer works"); return { group: { name: g.name, people: g.people, by: g.host, ...(g.picat ? { gid: g.id, pic: g.picat } : {}), about: g.about || "", ...(me && await G.seat(env.DB, g.id, me.id) ? { id: g.id } : {}) } }; };
// words somebody wrote, tidied: for a person or a group
const words = (x) => { const t = String(x ?? "").replace(/\r/g, "").replace(/\n{3,}/g, "\n\n").trim(); if (!t) throw new No(400, "Write something first"); if (t.length > LONG) throw new No(400, `${LONG} letters at most`); return t; };
// what is being said, beside or instead of words: a voice note, a photo, a sticker, a poll, or something passed on from another chat
async function parcel(env, me, body) {
  if (body.fwd) { const c = await spot(env, me, body.fwd), x = await c.has(body.fwd.msg) && await Chat.again(env.DB, c.k, Math.trunc(+body.fwd.msg)); if (!x) throw new No(404, "That message is gone"); const e = x.extra ? JSON.parse(x.extra) : {}; delete e.go; return { text: x.text, slip: x.slip, media: x.media, extra: { ...e, f: 1 } }; }
  const extra = Chat.extraOf(body); if (extra === null) throw new No(400, body.poll ? "A poll needs a question and two answers" : "That can't be sent"); if (extra) return { text: "", extra };
  if (!body.media) return null; await calm(env.DB, `media ${me.id}`, 120, DAY, "That's enough photos and voice notes for today"); const m = await Chat.keep(env.DB, me.id, body.media); if (!m) throw new No(400, "That couldn't be read. Try another one."); return { text: body.text ? words(body.text) : "", media: m.id };
}
const gistOf = async (env, p) => { const v = p.media && await one(env.DB, "SELECT kind vk, secs FROM media WHERE id = ?", p.media); return Chat.gist({ ...p, ...v }); };
// a conversation as the phone shows it
const dm = async (env, me, u, before = 0) => ({ ...await talk(env.DB, me.id, u.id, before), ...(before ? {} : await Chat.state(env.DB, Chat.two(me.id, u.id), "m", `u${u.id}`, me.id)) });
const room = async (env, me, g, before = 0) => ({ ...await G.talk(env.DB, g, me.id, before), ...(before ? {} : await Chat.state(env.DB, `g${g.id}`, "l", `g${g.id}`, me.id)) });
// which conversation something is about: a group (id) or a person (with). `has`: this message is theirs to see
async function spot(env, me, body) {
  if (body.id) { const g = await inside(env, me, body.id); return { g, k: "l", chat: `g${g.id}`, way: `g${g.id}`, has: (m) => G.heard(env.DB, g, me.id, m), show: async () => ({ group: await room(env, me, await inside(env, me, g.id)) }) }; }
  const u = await find(env.DB, body.with); if (u.id === me.id || await blocked(env.DB, me.id, u.id)) throw new No(404, "Nobody has that name"); return { u, k: "m", chat: Chat.two(me.id, u.id), way: `u${u.id}`, has: (m) => ours(env.DB, me.id, u.id, m), show: () => dm(env, me, u) };
}
const inside = async (env, me, id) => { const g = await G.seat(env.DB, String(id ?? ""), me.id); if (!g) throw new No(404, "You're not in that group"); return g; };
const spoke = (env, me) => calm(env.DB, `write ${me.id}`, 240, 36e5, "That's a lot of messages. Take a short break.");
const added = async (env, me, g, names) => { const l = await G.add(env.DB, g, me.id, names); for (const u of l) await tell(env, u.id, "people", { ref: `group-${g.id}`, title: `${me.name} added you to ${g.name}`, body: "Share slips and codes, or just talk.", url: `/#/group/${g.id}` }); return l.length; };
// the matches on a slip as a phone kept it, before the server knew of it: only what belongs there
const legsOf = (s) => { const text = (x, n) => String(x ?? "").slice(0, n), logo = (u) => (/^https:\/\/a\.espncdn\.com\//.test(u || "") ? text(u, 200) : null); return s.legs.map((l) => ({ id: text(l.id, 24), bet: text(l.bet, 40), say: text(l.say, 90), odds: Math.min(1e4, Math.max(1, +l.odds || 1)), home: text(l.home, 50), away: text(l.away, 50), kickoff: /^\d{4}-\d\d-\d\dT[\d:+.Z-]{5,20}$/.test(l.kickoff) ? l.kickoff : `${s.day}T12:00+01:00`, sport: text(l.sport || "football", 12), logo_h: logo(l.logo_h), logo_a: logo(l.logo_a), ...(["won", "lost", "void"].includes(l.result) ? { result: l.result, final: text(l.final, 12) } : {}) })); };
/* climbs together */
const on = async (env, me, id) => { const c = await C.seat(env.DB, String(id ?? ""), me.id); if (!c || !["in", "asked"].includes(c.state)) throw new No(404, "You're not on that climb"); return c; };
async function invite(env, me, c, names) {
  const l = [...new Set((Array.isArray(names) ? names : []).map(String))].slice(0, 50); if (!l.length) return 0; await calm(env.DB, `climb ${me.id}`, 200, DAY, "That's a lot of invites for one day. Try again tomorrow."); let n = 0, why = "";
  for (const name of l) {
    const u = await find(env.DB, name).catch(() => null); if (!u || u.id === me.id || u.name.toLowerCase() === "nod" || await blocked(env.DB, me.id, u.id)) { why = "Nobody has that name"; continue; } if (await may(env.DB, me.id, u.id) === "off") { why = `${u.name} isn't taking anything from new people`; continue; }
    const s = await one(env.DB, "SELECT state FROM mates WHERE climb = ? AND user = ?", c.id, u.id); if (s) { why = s.state === "no" ? `${u.name} said no to this one` : s.state === "out" ? `${u.name} left. Send them the link.` : `${u.name} already has it`; continue; }
    if (await C.people(env.DB, c.id) >= C.MOST) { why = `${C.MOST} people at most`; break; } await C.put(env.DB, c.id, u.id, "asked"); await tell(env, u.id, "people", { ref: `climb-${c.id}`, title: `${me.name} wants to climb with you`, body: `${C.saying(JSON.parse(c.data))} Say yes or no.`, url: `/#/climb/${c.id}` }); n++;
  }
  if (!n) throw new No(400, why || "Pick someone first"); return n;
}
DO["GET rope"] = async ({ env, me, arg }) => { const r = await C.byLink(env.DB, arg); if (!r) throw new No(404, "That climb is over"); const s = me && await C.seat(env.DB, r.id, me.id); return { climb: { ...await C.look(env, r), ...(s?.state === "in" ? { id: r.id } : {}) } }; };
// call the score: the day's five, how the last ones ended, and the week's table
DO["GET calls"] = async ({ env, me }) => Calls.page(env, me?.id);
// an alert was tapped: which one, never by whom
DO["POST tap"] = async ({ env, body, ip }) => { await calm(env.DB, `tap ${ip}`, 200, DAY, "Enough for today"); await run(env.DB, "UPDATE told SET taps = taps + 1 WHERE id = ?", String(body.id || "").slice(0, 40)); return { ok: true }; };
// only with a profile
const MINE = {
  "POST call": async ({ env, me, body }) => { await calm(env.DB, `call ${me.id}`, 200, DAY, "Enough for today"); const no = await Calls.call(env, me.id, String(body.game), body.h, body.a); if (no) throw new No(409, no); return Calls.page(env, me.id); },
  "GET climbs": async ({ env, me }) => C.mine(env, me.id),
  // a climb on this phone becomes one that several people are on
  "POST climb": async ({ env, me, body, soon }) => {
    const d = C.tidy(body.climb, legsOf); if (!d || JSON.stringify(d).length > 9e4) throw new No(400, "That climb can't be read"); if (/fell|top/.test(far(d).state)) throw new No(400, "That climb is over"); if ((await one(env.DB, "SELECT count(*) n FROM mates WHERE user = ? AND state = 'in' AND shut = 0", me.id)).n >= C.HAVE) throw new No(400, `${C.HAVE} shared climbs at most`);
    const to = Array.isArray(body.to) ? body.to : []; await calm(env.DB, `rope ${me.id}`, 20, DAY, "Enough new climbs for today"); const id = await C.begin(env, me.id, d); let sent = 0, note = ""; if (to.length) try { sent = await invite(env, me, await C.seat(env.DB, id, me.id), to); } catch (e) { if (!(e instanceof No)) throw e; note = e.message; } soon(drain(env, 25, true)); return { climb: await C.back(env, id, me.id), sent, note };
  },
  // to a whole group: the climb stands in their conversation, and whoever wants to gets on
  "POST climb-room": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id); if (c.state !== "in") throw new No(403, "Say yes to it first"); const d = JSON.parse(c.data), f = far(d); if (d.end || /fell|top/.test(f.state)) throw new No(409, "That climb is over"); const l = [...new Set((Array.isArray(body.rooms) ? body.rooms : []).map(String))].slice(0, 10); let n = 0;
    for (const id of l) {
      const g = await G.seat(env.DB, id, me.id); if (!g || (g.hush && !G.runs(g, me.id))) continue; await calm(env.DB, `climb-room ${me.id}`, 20, DAY, "Enough groups for one day. Try again tomorrow.");
      await spoke(env, me); await G.line(env.DB, g.id, me.id, `Climb with me: ${C.saying(d)}`, { extra: { climb: [c.link, d.stake, d.odds, d.steps, f.won, d.safe ? 1 : 0] } }); await G.ring(env, g, me, "climb with me", (await face(env.DB, me)).icon); n++;
    }
    if (!n) throw new No(403, l.length === 1 ? "Only whoever runs that group can write in it" : "Pick a group first"); soon(drain(env, 25, true)); return { sent: n, climb: await C.back(env, c.id, me.id) };
  },
  "POST climb-ask": async ({ env, me, body, soon }) => { const c = await on(env, me, body.id); if (c.state !== "in") throw new No(403, "Say yes to it first"); const sent = await invite(env, me, c, body.to); soon(drain(env, 25, true)); return { climb: await C.back(env, c.id, me.id), sent }; },
  // yes or no to an invite; or in by the link
  "POST climb-in": async ({ env, me, body, soon }) => {
    let c; if (body.link) { const r = await C.byLink(env.DB, String(body.link)); if (!r || await blocked(env.DB, me.id, r.lead)) throw new No(404, "That climb is over"); const s = await C.seat(env.DB, r.id, me.id); if (s?.state !== "in" && s?.state !== "asked" && await C.people(env.DB, r.id) >= C.MOST) throw new No(400, "That climb is full"); await calm(env.DB, `enter ${me.id}`, 40, DAY, "Enough for today"); c = { ...r, state: s?.state }; } else c = await on(env, me, body.id);
    if (c.state === "in") return { climb: await C.back(env, c.id, me.id) }; const yes = body.yes !== false;
    if (yes && (await one(env.DB, "SELECT count(*) n FROM mates WHERE user = ? AND state = 'in' AND shut = 0", me.id)).n >= C.HAVE) throw new No(400, `${C.HAVE} shared climbs at most`);
    await C.put(env.DB, c.id, me.id, yes ? "in" : "no"); await run(env.DB, "UPDATE notes SET seen = 1 WHERE user = ? AND ref = ?", me.id, `climb-${c.id}`); if (yes) await C.others(env, c.id, me.id, { title: `${me.name} is climbing with you`, body: "You both see every step from here." }); else await tell(env, c.lead, "people", { ref: `climb-${c.id}`, title: `${me.name} can't climb this time`, body: "Ask someone else, or carry on.", url: `/#/climb/${c.id}` }); soon(drain(env, 10, true)); return yes ? { climb: await C.back(env, c.id, me.id) } : { ok: true };
  },
  "POST climb-out": async ({ env, me, body, soon }) => { const c = await on(env, me, body.id); if (c.lead === me.id) throw new No(400, "You started it. Stop the climb instead."); await C.put(env.DB, c.id, me.id, "out"); if (c.state === "in") await C.others(env, c.id, me.id, { title: `${me.name} left the climb`, body: "The climb goes on." }); soon(drain(env, 10, true)); return { ok: true }; },
  // the next step, picked by whoever started the climb. `n`: how many steps that phone knew of, so it can't be picked twice; `played`: they have staked it too
  "POST climb-stake": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id); if (c.state !== "in") throw new No(403, "Say yes to it first"); if (c.lead !== me.id) throw new No(403, "Whoever started the climb picks the steps"); await C.settleClimbs(env, [c]); const d = JSON.parse(c.data), late = new No(409, "This step is already picked"), f = far(d); if (d.end || f.state !== "next") throw f.state === "on" ? late : new No(409, "That climb is over"); if (d.rungs.length !== +body.n) throw late;
    const s = await build(env, body.legs); if (!s.proved) throw new No(409, "One of those has started. Make the step again."); d.rungs.push({ day: s.day, made: now(), by: me.id, legs: s.legs }); if (!await C.change(env.DB, c, d)) throw late;
    await run(env.DB, "DELETE FROM plays WHERE climb = ? AND n = ?", c.id, +body.n); if (body.played) await C.played(env.DB, c.id, +body.n, me.id).run();
    const say = s.legs.map((l) => l.say), list = say.length > 3 ? `${say.slice(0, 2).join(", ")} and ${say.length - 2} more` : say.join(", ");
    await C.others(env, c.id, me.id, { title: `${me.name} picked step ${f.won + 1}`, body: `${list}, at ${s.odds.toFixed(2)}. Play it, then tap "I've played it".` }); soon(drain(env, 25, true)); return { climb: await C.back(env, c.id, me.id) };
  },
  // "I've played it", so the others know. They hear of it while it is a small company
  "POST climb-played": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id); if (c.state !== "in") throw new No(403, "Say yes to it first"); const d = JSON.parse(c.data), n = d.rungs.length - 1, f = far(d); if (d.end || f.state !== "on" || n !== +body.n) throw new No(409, "That step is over. Look again.");
    if (body.off) await run(env.DB, "DELETE FROM plays WHERE climb = ? AND n = ? AND user = ?", c.id, n, me.id);
    else if ((await C.played(env.DB, c.id, n, me.id).run()).meta.changes) { const l = await C.crew(env.DB, c.id, n), done = l.filter((x) => x.played).length; if (l.length > 1 && l.length <= 12) for (const x of l) if (x.user !== me.id) await tell(env, x.user, "people", { ref: `climb-${c.id}`, url: `/#/climb/${c.id}`, title: `${me.name} has played step ${f.won + 1}`, body: done === l.length ? "Everybody has played it now." : x.played ? `${done} of ${l.length} have played it.` : "You haven't yet. Play it, then say so." }); soon(drain(env, 15, true)); }
    return { climb: await C.back(env, c.id, me.id) };
  },
  // a word to whoever the climb is waiting for: the one who picks, or those who haven't played. Once an hour
  "POST climb-poke": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id); if (c.state !== "in") throw new No(403, "Say yes to it first"); const d = JSON.parse(c.data), f = far(d), step = f.won + 1, legs = d.rungs.at(-1)?.legs || []; if (d.end || /fell|top/.test(f.state)) throw new No(409, "That climb is over"); if (f.state === "on" && legs.some((l) => Date.parse(l.kickoff) <= now())) throw new No(409, "It has started");
    const to = (f.state === "on" ? (await C.crew(env.DB, c.id, d.rungs.length - 1)).filter((x) => !x.played).map((x) => x.user) : [c.lead]).filter((u) => u !== me.id).slice(0, 50); if (!to.length) throw new No(400, "Nobody to remind"); await calm(env.DB, `poke ${c.id} ${me.id}`, 1, 36e5, "You reminded them not long ago");
    for (const u of to) await tell(env, u, "people", { ref: `climb-${c.id}`, url: `/#/climb/${c.id}`, title: `${me.name} is waiting for you`, body: f.state === "on" ? `Step ${step} starts at ${legs.map((l) => l.kickoff).sort()[0].slice(11, 16)}. Play it, then say so.` : `Pick step ${step}, and everybody on the climb sees it at once.` }); soon(drain(env, 25, true)); return { sent: to.length };
  },
  "POST climb-undo": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id), d = JSON.parse(c.data), r = d.rungs.at(-1); if (!r || (r.by !== me.id && c.lead !== me.id)) throw new No(403, "Only whoever picked it can change it"); if (r.legs.some((l) => l.result || Date.parse(l.kickoff) <= now())) throw new No(409, "It has started"); d.rungs.pop(); if (!await C.change(env.DB, c, d)) throw new No(409, "It has just changed. Look again.");
    await run(env.DB, "DELETE FROM plays WHERE climb = ? AND n = ?", c.id, d.rungs.length); await C.others(env, c.id, me.id, { title: `${me.name} is changing step ${far(d).won + 1}`, body: "Don't play the last one. You'll hear when the new one is picked." }); soon(drain(env, 25, true)); return { climb: await C.back(env, c.id, me.id) };
  },
  // the leader stops it for everybody; anyone puts a finished one away for themselves
  // off my own list. The others keep theirs
  "POST climb-gone": async ({ env, me, body }) => { const c = await on(env, me, body.id); await C.settleClimbs(env, [c]); const d = JSON.parse(c.data); if (!d.end && !/fell|top/.test(far(d).state)) throw new No(409, "It's still going. Stop it first."); await run(env.DB, "UPDATE mates SET shut = 2 WHERE climb = ? AND user = ?", c.id, me.id); return { ok: true }; },
  "POST climb-end": async ({ env, me, body, soon }) => {
    const c = await on(env, me, body.id), d = JSON.parse(c.data), f = far(d); if (/fell|top/.test(f.state)) { await run(env.DB, "UPDATE mates SET shut = 1 WHERE climb = ? AND user = ?", c.id, me.id); return { climb: await C.back(env, c.id, me.id) }; }
    if (c.lead !== me.id) throw new No(403, "Only whoever started it can stop it"); if (!d.end) { d.end = "stopped"; if (!await C.change(env.DB, c, d)) throw new No(409, "It has just changed. Look again."); await C.others(env, c.id, me.id, { title: `${me.name} stopped the climb`, body: f.won ? `After ${f.won} ${f.won === 1 ? "step" : "steps"}. It's with your earlier ones.` : "Before the first step landed." }); await run(env.DB, "DELETE FROM mates WHERE climb = ? AND state = 'asked'", c.id); soon(drain(env, 10, true)); } return { climb: await C.back(env, c.id, me.id) };
  },
  /* groups */
  "GET group": async ({ env, me, arg, before }) => ({ group: await room(env, me, await inside(env, me, arg), before) }),
  "POST group": async ({ env, me, body, soon }) => {
    const name = G.named(body.name); if (name.length < 2) throw new No(400, "Give it a name"); if ((await one(env.DB, "SELECT count(*) n FROM seats WHERE user = ? AND gone = 0", me.id)).n >= G.MINE) throw new No(400, `${G.MINE} groups at most. Leave one first.`);
    await calm(env.DB, `group ${me.id}`, 10, DAY, "Enough new groups for today"); const g = await G.start(env.DB, me.id, name); await added(env, me, g, body.people); soon(drain(env, 25, true)); return { group: await room(env, me, g) };
  },
  // something said: words, a slip, or a booking code
  "POST say": async ({ env, me, body, soon }) => {
    const g = await inside(env, me, body.id); if (g.hush && !G.runs(g, me.id)) throw new No(403, "Only whoever runs this group can write in it"); let text = "", slip = null, tells, p = null;
    if (body.media || body.sticker || body.poll || body.fwd) { p = await parcel(env, me, body); ({ text } = p); slip = p.slip || null; tells = await gistOf(env, p); } else
    if (body.sid) { const s = await one(env.DB, "SELECT id, odds, legs FROM slips WHERE id = ? AND gone = 0", String(body.sid)); if (!s) throw new No(404, "That slip is gone"); const k = JSON.parse(s.legs).length; slip = s.id; if (body.text) text = words(body.text); const f = JSON.parse(s.legs)[0]; tells = text ? `${text.slice(0, 80)} ${k === 1 ? `${f.say} at ${f.odds.toFixed(2)}` : `${k} matches at ${s.odds.toFixed(2)}`}` : `a slip at ${s.odds.toFixed(2)}, ${k} ${k === 1 ? "match" : "matches"}`; }
    else if ("code" in body) { const c = String(body.code ?? "").toUpperCase().replace(/[\s-]/g, ""); if (!G.CODE.test(c)) throw new No(400, "A booking code has 4 to 12 letters and numbers"); text = `Code ${c}`; tells = `booking code ${c}`; }
    else tells = text = words(body.text);
    await spoke(env, me); await G.line(env.DB, g.id, me.id, text, { slip, extra: p?.extra, media: p?.media, re: body.re && await G.heard(env.DB, g, me.id, body.re) ? Math.trunc(+body.re) : null }); await G.ring(env, g, me, tells, (await face(env.DB, me)).icon, p ? "" : text); soon(drain(env, 25, true)); return { group: await room(env, me, g) };
  },
  "POST enter": async ({ env, me, body }) => {
    const g = await G.byLink(env.DB, body.link); if (!g || (g.owner != null && await blocked(env.DB, me.id, g.owner))) throw new No(404, "That invite no longer works"); await calm(env.DB, `enter ${me.id}`, 40, DAY, "Enough for today");
    if (!await G.seat(env.DB, g.id, me.id)) { if (g.people >= G.MOST) throw new No(400, "That group is full"); if ((await one(env.DB, "SELECT count(*) n FROM seats WHERE user = ? AND gone = 0", me.id)).n >= G.MINE) throw new No(400, `${G.MINE} groups at most. Leave one first.`); } await G.enter(env.DB, g, me.id); return { id: g.id };
  },
  "POST bring": async ({ env, me, body, soon }) => { const g = await inside(env, me, body.id); await calm(env.DB, `bring ${me.id}`, 60, DAY, "Enough for today"); const n = await added(env, me, g, body.people); if (!n) throw new No(400, "They can't be added. Send them the link."); soon(drain(env, 25, true)); return { added: n, group: await room(env, me, g) }; },
  "POST quiet": async ({ env, me, body }) => { const g = await inside(env, me, body.id); await run(env.DB, "UPDATE seats SET quiet = ? WHERE room = ? AND user = ?", body.on ? 1 : 0, g.id, me.id); await Chat.way(env.DB, me.id, `g${g.id}`, { mute: body.on ? -1 : 0 }); return { ok: true }; },
  "POST leave": async ({ env, me, body }) => { await G.leave(env.DB, await inside(env, me, body.id), me.id); return { ok: true }; },
  // whoever runs it, and whoever they chose to help: its name, picture, what it is about, who may write, who is out (and then the old link is dead). Only the first: who helps, and the end of it
  "POST manage": async ({ env, me, body }) => {
    const g = await inside(env, me, body.id), only = new No(403, "Only whoever runs the group can do that"); if (!G.runs(g, me.id) || ((body.end || body.boss) && g.owner !== me.id)) throw only;
    if (body.boss) { const u = await find(env.DB, body.boss), r = await run(env.DB, "UPDATE seats SET boss = ? WHERE room = ? AND user = ? AND gone = 0", body.on ? 1 : 0, g.id, u.id); if (!r.meta.changes) throw new No(404, "They're not in the group"); }
    if ("pic" in body) { await calm(env.DB, `gpic ${g.id}`, 20, DAY, "Enough new pictures for today"); const s = body.pic ? photo(body.pic) : null; await run(env.DB, "UPDATE rooms SET pic = ?, picat = ? WHERE id = ?", s, s ? now() : null, g.id); await G.line(env.DB, g.id, me.id, s ? "1" : "", { kind: "pic" }); }
    if ("about" in body) await run(env.DB, "UPDATE rooms SET about = ? WHERE id = ?", String(body.about || "").replace(/\r/g, "").trim().slice(0, 300) || null, g.id);
    if ("hush" in body) { await run(env.DB, "UPDATE rooms SET hush = ? WHERE id = ?", body.hush ? 1 : 0, g.id); await G.line(env.DB, g.id, me.id, body.hush ? "1" : "", { kind: "hush" }); }
    if (body.end) { await G.end(env.DB, g.id); return { ok: true }; }
    if (body.out) { const u = await find(env.DB, body.out); if (u.id === me.id || !await G.seat(env.DB, g.id, u.id)) throw new No(404, "They're not in the group"); if (u.id === g.owner) throw only; await G.leave(env.DB, g, u.id); await G.relink(env.DB, g.id); }
    if ("name" in body) { const n = G.named(body.name); if (n.length < 2) throw new No(400, "Give it a name"); await calm(env.DB, `name ${g.id}`, 20, DAY, "Enough for today"); await run(env.DB, "UPDATE rooms SET name = ? WHERE id = ?", n, g.id); await G.line(env.DB, g.id, me.id, n, { kind: "name" }); }
    if (body.relink) await G.relink(env.DB, g.id); return { group: await room(env, me, await inside(env, me, g.id)) };
  },
  "POST out": async ({ env, me, token, body }) => { if (body.endpoint) await run(env.DB, "UPDATE subs SET user = NULL WHERE endpoint = ? AND user = ?", String(body.endpoint), me.id); await run(env.DB, "DELETE FROM sessions WHERE token = ?", await sha(token)); return { me: null, _cookie: cookie("", 0) }; },
  "GET slips": async ({ env, me }) => ({ slips: (await settle(env, await all(env.DB, `SELECT ${COLS} FROM slips s WHERE s.user = ? AND s.gone = 0 ORDER BY s.made DESC LIMIT 200`, me.id))).map(shape), state: (await one(env.DB, "SELECT state FROM users WHERE id = ?", me.id)).state }),
  "POST slips": async ({ env, me, body, soon }) => {
    const s = await build(env, body.legs); await calm(env.DB, `slips ${me.id}`, 100, DAY, "That's a lot of slips for one day"); const t = now(), slip = await keep(env, me.id, s), k = slip.legs.length;
    // whoever follows them hears of it, but not of every slip: one alert every two hours
    if (slip.proved && slip.made >= t && !me.hidden && !await one(env.DB, "SELECT 1 x FROM notes WHERE ref = ? AND made > ? LIMIT 1", `saved-${me.id}`, t - 2 * 36e5)) { await tellAll(env, me.id, { ref: `saved-${me.id}`, title: `${me.name} has a new slip`, body: `${k} ${k === 1 ? "match" : "matches"} at ${slip.odds.toFixed(2)}. Tap to see it.`, url: `/#/s/${slip.sid}` }); soon(drain(env, 25, true)); }
    return { slip };
  },
  // a slip that has started is taken off every screen but still counts in the rating: nobody can throw away their misses
  "POST drop": async ({ env, me, body }) => {
    const s = await one(env.DB, "SELECT id, legs, proved FROM slips WHERE id = ? AND user = ?", String(body.sid), me.id); if (!s) return { ok: true }; const counts = s.proved && JSON.parse(s.legs).some((l) => Date.parse(l.kickoff) <= now());
    await env.DB.batch([env.DB.prepare(counts ? "UPDATE slips SET gone = 1 WHERE id = ?" : "DELETE FROM slips WHERE id = ?"), env.DB.prepare("DELETE FROM sent WHERE slip = ?"), env.DB.prepare("DELETE FROM nods WHERE slip = ?")].map((q) => q.bind(s.id))); return { ok: true, counts: !!counts };
  },
  // slips saved before there was a profile: kept for their owner, never shown to others or counted
  "POST old": async ({ env, me, body }) => {
    const out = []; await calm(env.DB, `old ${me.id}`, 20, DAY, "Enough for today");
    for (const s of (Array.isArray(body.slips) ? body.slips : []).slice(0, 60)) {
      if (!/^\d{4}-\d\d-\d\d$/.test(s?.day) || !Array.isArray(s.legs) || !s.legs.length || s.legs.length > 15) { out.push(null); continue; }
      const legs = legsOf(s);
      out.push((await keep(env, me.id, { day: s.day, legs, odds: legs.reduce((a, l) => a * l.odds, 1), proved: false })).sid);
    }
    return { sids: out };
  },
  "POST state": async ({ env, me, body }) => { const s = JSON.stringify(body.state ?? null); if (s.length > 6e4) throw new No(413, "Too big"); await run(env.DB, "UPDATE users SET state = ? WHERE id = ?", s, me.id); return { ok: true }; },
  // what can go from the phone's own list of alerts, now that Nod is open (read), and what still waits for an answer (wait): js/alerts.js, sweep
  "GET shown": async ({ env, me }) => {
    const t = now() - 5 * DAY, [dm, room, note] = (await env.DB.batch([env.DB.prepare("SELECT m.a, u.key, max(m.seen = 0) wait FROM msgs m JOIN users u ON u.id = m.a WHERE m.b = ? AND m.made > ? GROUP BY m.a").bind(me.id, t), env.DB.prepare("SELECT s.room, EXISTS (SELECT 1 FROM lines l WHERE l.room = s.room AND l.id > s.seen AND l.kind = '' AND l.a != s.user) wait FROM seats s WHERE s.user = ? AND s.gone = 0").bind(me.id), env.DB.prepare("SELECT DISTINCT ref FROM notes WHERE user = ? AND made > ? LIMIT 60").bind(me.id, t)])).map((r) => r.results);
    const l = [...dm.flatMap((x) => [[`chat-${x.a}`, x.wait], ...(x.key === NOD ? [["chat-nod", x.wait]] : [])]), ...room.map((x) => [`group-${x.room}`, x.wait])]; return { read: [...l.filter((x) => !x[1]).map((x) => x[0]), ...note.map((x) => x.ref)], wait: l.filter((x) => x[1]).map((x) => x[0]) };
  },
  "GET notes": async ({ env, me }) => { const rows = await all(env.DB, "SELECT ref, title, body, url, made, seen FROM notes WHERE user = ? ORDER BY id DESC LIMIT 30", me.id); if (rows.some((r) => !r.seen)) await run(env.DB, "UPDATE notes SET seen = 1 WHERE user = ?", me.id); return { notes: rows }; },
  "GET feed": async ({ env, me }) => ({ slips: (await settle(env, await all(env.DB, `SELECT ${COLS}, ${LIKED(me)}, ${TALLY}, u.name by FROM follows f JOIN users u ON u.id = f.b AND u.hidden = 0 JOIN slips s ON s.user = u.id AND s.proved = 1 AND s.gone = 0 WHERE f.a = ? ORDER BY s.made DESC LIMIT 40`, me.id))).map(shape) }),
  "GET inbox": async ({ env, me }) => { const rows = await all(env.DB, `SELECT ${COLS}, u.name "from", t.seen, t.made at FROM sent t JOIN slips s ON s.id = t.slip AND s.gone = 0 JOIN users u ON u.id = t.a WHERE t.b = ? ORDER BY t.made DESC LIMIT 50`, me.id); await settle(env, rows); if (rows.some((r) => !r.seen)) await env.DB.batch([env.DB.prepare("UPDATE sent SET seen = 1 WHERE b = ?").bind(me.id), env.DB.prepare("UPDATE notes SET seen = 1 WHERE user = ? AND ref LIKE 'sent-%'").bind(me.id)]); return { slips: rows.map((r) => ({ ...shape(r), from: r.from, fresh: !r.seen })) }; },
  "GET circle": async ({ env, me }) => { const q = (x, y) => all(env.DB, `SELECT u.name, u.hidden, ${TALLY}, EXISTS (SELECT 1 FROM follows z WHERE z.a = ?1 AND z.b = u.id) following FROM follows f0 JOIN users u ON u.id = f0.${y} WHERE f0.${x} = ?1 ORDER BY f0.made DESC LIMIT 200`, me.id); return { follows: (await q("a", "b")).map(person), followers: (await q("b", "a")).map(person) }; },
  "POST follow": async ({ env, me, body, soon }) => {
    const u = await find(env.DB, body.name); if (u.id === me.id) throw new No(400, "That's you"); if (await blocked(env.DB, me.id, u.id)) throw new No(404, "Nobody has that name");
    if (body.on) { await calm(env.DB, `follow ${me.id}`, 200, DAY, "Enough for today"); const r = await run(env.DB, "INSERT INTO follows (a, b, made) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", me.id, u.id, now()), ref = `follow-${me.id}`; if (r.meta.changes && !await told(env, u.id, ref, 7 * DAY)) { await tell(env, u.id, "people", { ref, title: `${me.name} follows you`, body: "See their slips, or follow them back.", url: `/#/u/${me.name}` }); soon(drain(env, 10, true)); } } else await run(env.DB, "DELETE FROM follows WHERE a = ? AND b = ?", me.id, u.id);
    return { ok: true };
  },
  "POST nod": async ({ env, me, body, soon }) => {
    const s = await one(env.DB, "SELECT s.id, s.user, s.odds FROM slips s WHERE s.id = ? AND s.gone = 0", String(body.sid)); if (!s) throw new No(404, "That slip is gone"); if (s.user === me.id) throw new No(400, "That's your own"); if (s.user != null && await blocked(env.DB, me.id, s.user)) throw new No(404, "That slip is gone");
    if (body.on) { await calm(env.DB, `nod ${me.id}`, 200, DAY, "Enough for today"); const r = await run(env.DB, "INSERT INTO nods (slip, user, made) VALUES (?, ?, ?) ON CONFLICT DO NOTHING", s.id, me.id, now()), ref = `nod-${s.id}-${me.id}`; if (r.meta.changes && s.user != null && !await told(env, s.user, ref, 30 * DAY)) { await tell(env, s.user, "people", { ref, title: `${me.name} gave you a nod`, body: `For your slip at ${s.odds.toFixed(2)}.`, url: `/#/s/${s.id}` }); soon(drain(env, 10, true)); } }
    else await run(env.DB, "DELETE FROM nods WHERE slip = ? AND user = ?", s.id, me.id); return { nods: (await one(env.DB, "SELECT count(*) n FROM nods WHERE slip = ?", s.id)).n };
  },
  /* messages */
  "GET chats": async ({ env, me }) => ({ chats: await chats(env.DB, me.id), groups: await G.groups(env.DB, me.id) }),
  "GET chat": async ({ env, me, arg, before }) => { const u = await find(env.DB, arg); if (u.id === me.id || await blocked(env.DB, me.id, u.id)) throw new No(404, "Nobody has that name"); const no = await may(env.DB, me.id, u.id); return { with: u.name, ...await dm(env, me, u, before), no: NO[no] || "", why: no, known: await fromThem(env.DB, me.id, u.id) }; },
  "POST write": async ({ env, me, body, soon }) => {
    const u = await find(env.DB, body.to); if (u.id === me.id) throw new No(400, "That's you"); if (await blocked(env.DB, me.id, u.id)) throw new No(404, "Nobody has that name"); const rich = body.media || body.sticker || body.poll || body.fwd; if (body.media && !await fromThem(env.DB, me.id, u.id)) throw new No(403, `Photos and voice notes wait until ${u.name} has written to you or follows you`); const p = rich ? await parcel(env, me, body) : null, text = p ? p.text : words(body.text), slip = p?.slip ? await one(env.DB, "SELECT id, odds, legs FROM slips WHERE id = ? AND gone = 0", p.slip) : body.sid ? await one(env.DB, "SELECT id, odds, legs FROM slips WHERE id = ? AND gone = 0", String(body.sid)) : null; if (body.sid && !slip) throw new No(404, "That slip is gone");
    const no = await may(env.DB, me.id, u.id); if (no) throw new No(403, NO[no]); await spoke(env, me); if (!await one(env.DB, "SELECT 1 x FROM msgs WHERE (a = ?1 AND b = ?2) OR (a = ?2 AND b = ?1) LIMIT 1", me.id, u.id)) await calm(env.DB, `new ${me.id}`, 40, DAY, "That's a lot of new people for one day. Try again tomorrow.");
    await write(env.DB, me.id, u.id, text, slip?.id || null, body.re && await ours(env.DB, me.id, u.id, body.re) ? Math.trunc(+body.re) : null, { extra: p?.extra, media: p?.media }); const words_ = p && !slip ? await gistOf(env, p) : text, about = slip && JSON.parse(slip.legs); await ping(env, u.id, { title: me.name, body: about ? `${text.slice(0, 80)} ${about.length === 1 ? `${about[0].say} at ${about[0].odds.toFixed(2)}` : `${about.length} matches at ${slip.odds.toFixed(2)}`}` : words_.length > 120 ? `${words_.slice(0, 117)}...` : words_, url: `/#/chat/${me.name}`, tag: `chat-${me.id}`, from: me.name, ...await face(env.DB, me) }, me.id); if (u.name.toLowerCase() === NOD) await buzz(env, { title: `${me.name} wrote to Nod`, body: words_.slice(0, 120), url: "/#mail", tag: `mail-${me.id}` }); soon(drain(env, 10, true)); return dm(env, me, u);
  },
  // a message taken back, here or in a group; and a whole chat, only for whoever deletes it
  "POST unsay": async ({ env, me, body }) => {
    const id = Math.trunc(+body.msg) || 0, gone = new No(404, "That message can't be deleted");
    if (body.id) { const g = await inside(env, me, body.id); if (!await G.unsay(env.DB, g, me.id, id)) throw gone; return { group: await room(env, me, g) }; }
    const u = await find(env.DB, body.with); if (!await unsay(env.DB, me.id, id)) throw gone; return dm(env, me, u);
  },
  // how you feel about a message; the same again takes it back
  "POST feel": async ({ env, me, body }) => {
    const id = Math.trunc(+body.msg) || 0, e = body.e == null ? null : FEEL(String(body.e)) ? String(body.e) : (() => { throw new No(400, "Not that one"); })(); await calm(env.DB, `feel ${me.id}`, 600, 36e5, "Take a short break");
    if (body.id) { const g = await inside(env, me, body.id); if (!await G.heard(env.DB, g, me.id, id)) throw new No(404, "That message is gone"); await feel(env.DB, "l", id, me.id, e); await Chat.stir(env.DB, `g${g.id}`); return { group: await room(env, me, g) }; }
    const u = await find(env.DB, body.with); if (await blocked(env.DB, me.id, u.id) || !await ours(env.DB, me.id, u.id, id)) throw new No(404, "That message is gone"); await feel(env.DB, "m", id, me.id, e); await Chat.stir(env.DB, Chat.two(me.id, u.id)); return dm(env, me, u);
  },
  // asked every few seconds while a conversation is open: has anything moved, who is typing, is the other one here
  "GET pulse": async ({ env, me, arg, q }) => { const c = await spot(env, me, arg?.[0] === "#" ? { id: arg.slice(1) } : { with: arg }); await Chat.at(env.DB, me.id, q === "t" ? c.chat : null); return Chat.pulse(env.DB, c.chat, me.id, c.u?.id); },
  "GET media": async ({ env, me, arg }) => { const m = await Chat.fetchOne(env.DB, me.id, arg); if (!m?.data) throw new No(404, "It's gone"); return new Response(`${m.type};${m.data}`, { headers: { "Content-Type": "text/plain", "Cache-Control": "private, max-age=2592000, immutable", "X-Content-Type-Options": "nosniff" } }); },
  "POST edit": async ({ env, me, body }) => { const c = await spot(env, me, body), text = words(body.text); if (!await c.has(body.msg) || !await Chat.change(env.DB, c.k, Math.trunc(+body.msg), me.id, text)) throw new No(403, "It can be changed for an hour, by whoever wrote it"); await Chat.stir(env.DB, c.chat); return c.show(); },
  "POST vote": async ({ env, me, body }) => { const c = await spot(env, me, body), id = Math.trunc(+body.msg) || 0, x = await c.has(id) && await Chat.again(env.DB, c.k, id), p = x?.extra && JSON.parse(x.extra).poll; if (!p || (body.o != null && !p.o[body.o])) throw new No(404, "That poll is gone"); await calm(env.DB, `feel ${me.id}`, 600, 36e5, "Take a short break"); await Chat.vote(env.DB, c.k, id, me.id, body.o == null ? null : Math.trunc(+body.o)); await Chat.stir(env.DB, c.chat); return c.show(); },
  "POST star": async ({ env, me, body }) => { const c = await spot(env, me, body); if (!await c.has(body.msg)) throw new No(404, "That message is gone"); await Chat.star(env.DB, me.id, c.k, Math.trunc(+body.msg), !!body.on); return c.show(); },
  "GET stars": async ({ env, me }) => ({ stars: await Chat.starred(env.DB, me.id) }),
  // one message held at the top, for everybody in it
  "POST hold": async ({ env, me, body }) => { const c = await spot(env, me, body); if (c.g && !G.runs(c.g, me.id)) throw new No(403, "Only whoever runs the group can pin"); if (body.msg && !await c.has(body.msg)) throw new No(404, "That message is gone"); await (body.msg ? run(env.DB, "INSERT INTO holds (chat, msg) VALUES (?, ?) ON CONFLICT (chat) DO UPDATE SET msg = excluded.msg", c.chat, Math.trunc(+body.msg)) : run(env.DB, "DELETE FROM holds WHERE chat = ?", c.chat)); await Chat.stir(env.DB, c.chat); return c.show(); },
  "POST fade": async ({ env, me, body }) => { const c = await spot(env, me, body), ms = Chat.FADES.find((x) => x === +body.ms); if (ms == null) throw new No(400, "Not that one"); if (c.g && !G.runs(c.g, me.id)) throw new No(403, "Only whoever runs the group can do that"); await run(env.DB, "INSERT INTO fades (chat, ms) VALUES (?, ?) ON CONFLICT (chat) DO UPDATE SET ms = excluded.ms", c.chat, ms); await Chat.stir(env.DB, c.chat); return c.show(); },
  // how I keep this chat (or, without one, all of them): nobody else sees it
  "POST way": async ({ env, me, body }) => { await calm(env.DB, `way ${me.id}`, 600, 36e5, "Take a short break"); if (!body.id && !body.with) { await Chat.way(env.DB, me.id, "*", { look: body.look ?? null }); return { ok: true }; } const c = await spot(env, me, body); await Chat.way(env.DB, me.id, c.way, body); return { ok: true }; },
  "GET seek": async ({ env, me, arg, q }) => { const w = q.trim().slice(0, 60); if (w.length < 2) return { found: [] }; const c = await spot(env, me, arg?.[0] === "#" ? { id: arg.slice(1) } : { with: arg }); return { found: c.g ? await G.seek(env.DB, c.g, me.id, w) : await seek(env.DB, me.id, c.u.id, w) }; },
  "GET saw": async ({ env, me, arg, q }) => ({ saw: (await G.saw(env.DB, await inside(env, me, arg), me.id, Math.trunc(+q) || 0)).map((r) => r.name) }),
  // a quick look while Nod is open: how many wait, and the newest of them
  "GET peek": async ({ env, me }) => {
    const m = await one(env.DB, `SELECT m.id, m.text, m.slip, m.extra, m.media, v.kind vk, v.secs, m.made, u.name FROM msgs m JOIN users u ON u.id = m.a ${Chat.JOIN("m")} WHERE ${Chat.LIVE("m")} AND NOT EXISTS (SELECT 1 FROM ways w WHERE w.user = ?1 AND w.chat = 'u' || m.a AND w.mute > unixepoch() * 1000) AND m.b = ?1 AND m.seen = 0 AND NOT EXISTS (SELECT 1 FROM blocks k WHERE k.a = ?1 AND k.b = m.a) ORDER BY m.id DESC LIMIT 1`, me.id), l = await G.newest(env.DB, me.id), x = m && (!l || m.made > l.made) ? { key: `m${m.id}`, title: m.name, from: m.name, body: m.slip ? "Sent you a slip" : Chat.gist(m).slice(0, 140), url: `/#/chat/${m.name}`, at: m.made } : l ? { key: `l${l.id}`, title: l.title, from: l.name, room: l.room, body: `${l.name}: ${l.slip ? "a slip" : Chat.gist(l).slice(0, 130)}`, url: `/#/group/${l.room}`, at: l.made } : null;
    const [a, b, n, p] = await env.DB.batch([env.DB.prepare("SELECT count(*) n FROM msgs m WHERE b = ?1 AND seen = 0 AND (till IS NULL OR till > unixepoch() * 1000) AND NOT EXISTS (SELECT 1 FROM ways w WHERE w.user = ?1 AND w.chat = 'u' || m.a AND w.mute > unixepoch() * 1000) AND NOT EXISTS (SELECT 1 FROM blocks k WHERE k.a = ?1 AND k.b = m.a)").bind(me.id), env.DB.prepare(G.FRESH).bind(me.id), env.DB.prepare("SELECT count(*) n FROM notes WHERE user = ? AND seen = 0").bind(me.id), env.DB.prepare("SELECT coalesce(max(made), 0) n FROM pics")]).then((r) => r.map((y) => y.results[0].n));
    await Chat.at(env.DB, me.id); return { mail: a + b, unread: n, pics: p, new: x };
  },
  // a new name. The password is mixed with the name on the phone, so it is asked for once more. Once a week; the old name stays theirs for sixty days.
  "POST name": async ({ env, me, body }) => {
    const { name } = body, k = String(name || "").toLowerCase(), was = me.name.toLowerCase(); if (!NAME.test(name || "")) throw new No(400, "3 to 16 letters, numbers or _"); if (name === me.name) throw new No(400, "That's your name already"); if (!KEY.test(body.key || "")) throw new No(400, "Something is off with that password");
    await calm(env.DB, `password ${me.id}`, 10, 36e5, "Too many tries. Wait an hour."); await check(env.DB, me, body.old); if (k !== was) {
      const last = await one(env.DB, "SELECT max(made) at FROM olds WHERE user = ?", me.id); if (last?.at > now() - 7 * DAY) throw new No(429, `You can change it again on ${new Date(last.at + 7 * DAY).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}`);
      if (TAKEN.has(k) || await one(env.DB, "SELECT 1 x FROM users WHERE key = ?", k) || await one(env.DB, "SELECT 1 x FROM olds WHERE key = ? AND user != ? AND made > ?", k, me.id, now() - KEPT)) throw new No(409, "That name is taken");
    }
    const [salt, hash] = await lock(body.key);
    try { await env.DB.batch([env.DB.prepare("UPDATE users SET name = ?, key = ?, salt = ?, hash = ? WHERE id = ?").bind(name, k, salt, hash, me.id), env.DB.prepare("DELETE FROM olds WHERE key = ?").bind(k), ...(k !== was ? [env.DB.prepare("INSERT INTO olds (key, user, made) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET user = excluded.user, made = excluded.made").bind(was, me.id, now())] : [])]); } catch { throw new No(409, "That name is taken"); }
    return { me: await mine(env, { ...me, name }) };
  },
  // a picture, made small on the phone: a photo and nothing else, 90 KB at most
  "POST pic": async ({ env, me, body }) => {
    if (body.off) { await run(env.DB, "DELETE FROM pics WHERE user = ?", me.id); return { at: 0 }; } await calm(env.DB, `pic ${me.id}`, 20, DAY, "Enough new pictures for today"); const s = photo(body.data), at = now(); await run(env.DB, "INSERT INTO pics (user, data, made) VALUES (?, ?, ?) ON CONFLICT (user) DO UPDATE SET data = excluded.data, made = excluded.made", me.id, s, at); return { at };
  },
  "POST wipe": async ({ env, me, body }) => { await wipe(env.DB, me.id, (await find(env.DB, body.name)).id); return { ok: true }; },
  "POST report": async ({ env, me, body, soon }) => { const u = await find(env.DB, body.name); if (u.id === me.id) throw new No(400, "That's you"); await calm(env.DB, `report ${me.id}`, 10, DAY, "Enough for today"); await report(env.DB, me.id, u.id, String(body.why ?? "").replace(/\s+/g, " ").trim().slice(0, 200)); await buzz(env, { title: "Somebody was reported", body: `${me.name} reported ${u.name}.`, url: "/#people", tag: "report" }); soon(drain(env, 5, true)); return { ok: true }; },
  "POST block": async ({ env, me, body }) => {
    const u = await find(env.DB, body.name); if (u.id === me.id) throw new No(400, "That's you");
    if (body.on) await env.DB.batch([env.DB.prepare("INSERT INTO blocks (a, b) VALUES (?, ?) ON CONFLICT DO NOTHING").bind(me.id, u.id), env.DB.prepare("DELETE FROM follows WHERE (a = ?1 AND b = ?2) OR (a = ?2 AND b = ?1)").bind(me.id, u.id), env.DB.prepare("DELETE FROM sent WHERE a = ? AND b = ?").bind(u.id, me.id), env.DB.prepare("DELETE FROM notes WHERE user = ?1 AND (ref = 'follow-' || ?2 OR ref LIKE 'sent-%-' || ?2)").bind(me.id, String(u.id)), env.DB.prepare("DELETE FROM mates WHERE (user = ?1 AND climb IN (SELECT id FROM climbs WHERE lead = ?2)) OR (user = ?2 AND climb IN (SELECT id FROM climbs WHERE lead = ?1))").bind(me.id, u.id)]);
    else await run(env.DB, "DELETE FROM blocks WHERE a = ? AND b = ?", me.id, u.id);
    return { ok: true };
  },
  "POST send": async ({ env, me, body, soon }) => {
    const s = await one(env.DB, "SELECT s.id, s.odds, s.legs FROM slips s WHERE s.id = ? AND s.gone = 0", String(body.sid)); if (!s) throw new No(404, "That slip is gone");
    const to = [...new Set((Array.isArray(body.to) ? body.to : []).map(String))].slice(0, 20); if (!to.length) throw new No(400, "Pick someone first"); await calm(env.DB, `send ${me.id}`, 60, DAY, "That's enough sending for today");
    let n = 0; for (const name of to) { const u = await find(env.DB, name); if (u.id === me.id || await blocked(env.DB, me.id, u.id)) continue; const r = await run(env.DB, "INSERT INTO sent (slip, a, b, made) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING", s.id, me.id, u.id, now()), k = JSON.parse(s.legs).length; if (r.meta.changes) await write(env.DB, me.id, u.id, "", s.id); if (r.meta.changes) await tell(env, u.id, "people", { ref: `sent-${s.id}-${me.id}`, title: `${me.name} sent you a slip`, body: `${k} ${k === 1 ? "match" : "matches"} at ${s.odds.toFixed(2)}. Tap to see it.`, url: `/#/s/${s.id}` }); n++; }
    soon(drain(env, 25, true));
    if (!n) throw new No(404, "Nobody has that name"); return { sent: n };
  },
  "POST set": async ({ env, me, body }) => { if ("dm" in body) await run(env.DB, "UPDATE users SET dm = ? WHERE id = ?", body.dm ? 1 : 0, me.id); if ("shy" in body) await run(env.DB, "UPDATE users SET shy = ? WHERE id = ?", body.shy ? 1 : 0, me.id); if ("hidden" in body) await run(env.DB, "UPDATE users SET hidden = ? WHERE id = ?", body.hidden ? 1 : 0, me.id); return { me: await mine(env, { ...me, hidden: "hidden" in body ? !!body.hidden : me.hidden }) }; },
  "POST password": async ({ env, me, body, token }) => {
    await calm(env.DB, `password ${me.id}`, 10, 36e5, "Too many tries. Wait an hour."); await check(env.DB, me, body.old); if (!KEY.test(body.key || "")) throw new No(400, "Something is off with that password");
    const [salt, hash] = await lock(body.key); await env.DB.batch([env.DB.prepare("UPDATE users SET salt = ?, hash = ? WHERE id = ?").bind(salt, hash, me.id), env.DB.prepare("DELETE FROM sessions WHERE user = ? AND token != ?").bind(me.id, await sha(token))]); return { ok: true };
  },
  "POST code": async ({ env, me }) => ({ code: await wayBack(env.DB, me.id, sha) }),
  "POST delete": async ({ env, me, body }) => {
    await calm(env.DB, `password ${me.id}`, 10, 36e5, "Too many tries. Wait an hour."); await check(env.DB, me, body.key);
    await forget(env.DB, me.id);
    return { me: null, _cookie: cookie("", 0) };
  },
};

export async function onRequest({ request, env, params, waitUntil }) {
  const say = (x, status = 200, c) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", ...(c ? { "Set-Cookie": c } : {}) } });
  try {
    const [what, arg] = params.path || [], name = `${request.method} ${what}`, act = DO[name] || MINE[name], url = new URL(request.url); if (!act) return say({ error: "There is nothing here" }, 404);
    let body = {};
    if (request.method === "POST") {                       // only this app, on this address, may change anything
      const o = request.headers.get("Origin"); if ((o && new URL(o).host !== url.host) || !/^application\/json/.test(request.headers.get("Content-Type") || "")) return say({ error: "Not from here" }, 403);
      const t = await request.text(); if (t.length > (/^(write|say)$/.test(what) ? 1.3e6 : 4e5)) return say({ error: "Too big" }, 413); try { body = JSON.parse(t) || {}; } catch { return say({ error: "That can't be read" }, 400); }
    }
    const token = /(?:^|;\s*)__Host-nod=([0-9a-f]{64})/.exec(request.headers.get("Cookie") || "")?.[1], me = token ? await one(env.DB, "SELECT u.id, u.name, u.hidden, s.seen FROM sessions s JOIN users u ON u.id = s.user WHERE s.token = ?", await sha(token)) : null;
    if (MINE[name] && !me) return say({ error: "Sign in first" }, 401);
    const done = await act({ env, me, body, soon: (p) => waitUntil(p.catch((e) => console.error(e))), arg: arg && decodeURIComponent(arg), token, q: url.searchParams.get("q") || "", before: Math.trunc(+url.searchParams.get("before")) || 0, ip: request.headers.get("CF-Connecting-IP") || "here", at: request.cf });
    if (done instanceof Response) return done; const { _cookie, ...out } = done; return say(out, 200, _cookie);
  } catch (e) { if (e instanceof No) return say({ error: e.message }, e.status); console.error(e); return say({ error: "Something went wrong. Try again." }, 500); }
}
