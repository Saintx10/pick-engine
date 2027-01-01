// GROUPS: a few friends in one conversation, sharing slips, booking codes and words. A group is a room, who is in it has a seat, what was said is a line.
// Nobody can be pulled into a group by a stranger: you can only add people who follow you; anyone else comes in by the link, if they want to.

import { answers, felt, PAGE, sent } from "./folk.js";
import * as Chat from "./chat.js";
const now = () => Date.now();
const one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();
export const MOST = 200, MINE = 30, CODE = /^[A-Z0-9]{4,12}$/;                 // people in a group; groups a person; what a booking code looks like
export const named = (x) => String(x ?? "").replace(/[\u0000-\u001f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, "").replace(/\s+/g, " ").trim().slice(0, 30);
const random = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((x) => x.toString(16).padStart(2, "0")).join("");
const apart = (x, y) => `NOT EXISTS (SELECT 1 FROM blocks k WHERE (k.a = ${x} AND k.b = ${y}) OR (k.a = ${y} AND k.b = ${x}))`;      // these two haven't blocked each other

export const seat = (db, id, me) => (/^[0-9a-f]{10}$/.test(id || "") ? one(db, "SELECT r.id, r.name, r.owner, r.link, r.picat, r.about, r.hush, t.boss, t.quiet, t.made since FROM rooms r JOIN seats t ON t.room = r.id AND t.user = ? AND t.gone = 0 WHERE r.id = ?", me, id) : null);
export const seats = async (db, id) => (await one(db, "SELECT count(*) n FROM seats WHERE room = ? AND gone = 0", id)).n;
export const line = async (db, room, a, text, { slip = null, kind = "", re = null, extra = null, media = null } = {}) => { const ms = kind ? 0 : await Chat.fade(db, `g${room}`), r = await run(db, "INSERT INTO lines (room, a, text, slip, kind, made, re, extra, media, till) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", room, a, text, slip, kind, now(), re, extra && JSON.stringify(extra), media, ms ? now() + ms : null); await Chat.stir(db, `g${room}`); return r.meta.last_row_id; };
// whoever runs it, and those they chose to help
export const runs = (g, me) => g.owner === me || !!g.boss;
const sit = (db, room, user) => run(db, "INSERT INTO seats (room, user, made, seen) VALUES (?1, ?2, ?3, (SELECT coalesce(max(id), 0) FROM lines WHERE room = ?1)) ON CONFLICT (room, user) DO UPDATE SET gone = 0, made = excluded.made, seen = excluded.seen", room, user, now());

const said = (r, me) => ({ id: r.id, by: r.name, mine: r.a === me, text: r.text, at: r.made, ...answers(r, me), ...(r.kind ? { kind: r.kind } : {}), ...Chat.shown(r), ...sent(r) });
const LINE = `l.id, l.a, l.text, l.slip, l.kind, l.made, u.name, s.odds, s.state, json_array_length(s.legs) n, CASE WHEN json_array_length(s.legs) = 1 THEN s.legs END one, l.re, ${Chat.MORE("l")}, q.a qa, q.text qtext, q.slip qslip, q.extra qextra, q.media qmedia, qv.kind qk, qv.secs qsecs, q.made qmade, qu.name qn FROM lines l JOIN users u ON u.id = l.a LEFT JOIN slips s ON s.id = l.slip LEFT JOIN lines q ON q.id = l.re AND q.room = l.room LEFT JOIN users qu ON qu.id = q.a LEFT JOIN media qv ON qv.id = q.media ${Chat.JOIN("l")}`;
// what is new for somebody, over all their groups; a quiet group waits without a mark
export const FRESH = `SELECT count(*) n FROM seats t JOIN lines l ON l.room = t.room AND l.id > t.seen AND l.kind = '' AND l.a != t.user AND ${Chat.LIVE("l")} WHERE t.user = ?1 AND t.gone = 0 AND t.quiet = 0 AND ${apart("t.user", "l.a")}`;
export async function groups(db, me) {
  const rows = await all(db, `SELECT r.id, r.name title, r.picat, t.quiet, (SELECT count(*) FROM seats x WHERE x.room = r.id AND x.gone = 0) people, (SELECT count(*) FROM lines l WHERE l.room = r.id AND l.id > t.seen AND l.kind = '' AND l.a != ?1 AND ${Chat.LIVE("l")} AND ${apart("?1", "l.a")}) fresh,
    (SELECT max(l.id) FROM lines l WHERE l.room = r.id AND l.made >= t.made AND ${Chat.LIVE("l")} AND ${apart("?1", "l.a")}) last, (SELECT group_concat(name) FROM (SELECT u.name FROM seats x JOIN users u ON u.id = x.user WHERE x.room = r.id AND x.gone = 0 ORDER BY x.user = ?1, x.made DESC LIMIT 2)) faces, r.made FROM seats t JOIN rooms r ON r.id = t.room WHERE t.user = ?1 AND t.gone = 0`, me);
  if (!rows.length) return []; const last = new Map((await all(db, `SELECT ${LINE} WHERE l.id IN (SELECT value FROM json_each(?))`, JSON.stringify(rows.map((r) => r.last).filter(Boolean)))).map((l) => [l.id, said(l, me)])), w = await Chat.ways(db, me);
  return rows.map((r) => ({ id: r.id, name: r.title, people: r.people, faces: (r.faces || "").split(","), fresh: r.fresh, quiet: !!r.quiet, last: last.get(r.last) || null, ...(r.picat ? { pic: r.picat } : {}), ...w.get(`g${r.id}`), at: last.get(r.last)?.at || r.made }));
}
// the newest line somebody hasn't seen, in a group that isn't quiet
export const newest = (db, me) => one(db, `SELECT l.id, l.text, l.slip, l.extra, l.media, v.kind vk, v.secs, l.made, l.room, u.name, r.name title FROM seats t JOIN lines l ON l.room = t.room AND l.id > t.seen AND l.kind = '' AND l.a != t.user JOIN users u ON u.id = l.a JOIN rooms r ON r.id = l.room ${Chat.JOIN("l")} WHERE ${Chat.LIVE("l")} AND t.user = ?1 AND t.gone = 0 AND t.quiet = 0 AND ${apart("t.user", "l.a")} ORDER BY l.id DESC LIMIT 1`, me);
// what was said since they came in: nobody reads what a group said before them
export async function talk(db, g, me, before = 0) {
  const rows = (await all(db, `SELECT ${LINE} WHERE l.room = ?1 AND l.made >= ?3 AND (?4 = 0 OR l.id < ?4) AND ${Chat.LIVE("l")} AND ${apart("?2", "l.a")} ORDER BY l.id DESC LIMIT ${PAGE}`, g.id, me, g.since, before)).map((r) => (r.re && r.qmade < g.since ? { ...r, qa: null } : r)), who = await all(db, `SELECT u.name, t.user, t.boss, t.seen, u.shy, (SELECT h.at FROM here h WHERE h.user = u.id AND u.shy = 0) here FROM seats t JOIN users u ON u.id = t.user WHERE t.room = ?1 AND t.gone = 0 AND ${apart("?2", "u.id")} ORDER BY t.user = ?3 DESC, t.made`, g.id, me, g.owner);
  const was = who.find((p) => p.user === me), from = before ? 0 : rows.filter((r) => r.a !== me && !r.kind && r.id > (was?.seen || 0)).at(-1)?.id; if (!before) await run(db, "UPDATE seats SET seen = max(seen, (SELECT coalesce(max(id), 0) FROM lines WHERE room = ?1)) WHERE room = ?1 AND user = ?2", g.id, me);
  return { id: g.id, name: g.name, link: g.link, quiet: !!g.quiet, own: g.owner === me, runs: runs(g, me), more: rows.length === PAGE, ...(from ? { from } : {}), ...(g.picat ? { pic: g.picat } : {}), about: g.about || "", hush: !!g.hush, people: who.map((p) => ({ name: p.name, ...(p.user === g.owner ? { owner: true } : p.boss ? { boss: true } : {}), ...(p.here && !was?.shy && now() - p.here < 9e4 ? { here: 1 } : {}), ...(p.user === me ? { me: true } : {}) })), said: await Chat.dress(db, "l", await felt(db, "l", rows.reverse().map((r) => said(r, me)), me), me) };
}
// An alert to everybody else's phones. In a lively group one is enough until you have looked, or ten minutes have gone by.
export async function ring(env, g, me, body, icon, words = "") {
  // whoever is called by name hears it, however quiet they keep the group
  const called = [...new Set([...words.matchAll(/@([A-Za-z0-9_]{3,16})/g)].map((m) => m[1].toLowerCase()))].slice(0, 20), names = JSON.stringify(called);
  if (called.length) await run(env.DB, `INSERT INTO outbox (sub, say, made) SELECT s.id, ?4, ?5 FROM seats t JOIN users u ON u.id = t.user JOIN subs s ON s.user = u.id WHERE t.room = ?1 AND t.gone = 0 AND u.id != ?2 AND u.key IN (SELECT value FROM json_each(?3)) AND instr(',' || s.prefs || ',', ',people,') > 0 AND ${apart("?2", "u.id")}`, g.id, me.id, names, JSON.stringify({ title: `${me.name} called you in ${g.name}`, body: body.slice(0, 110), url: `/#/group/${g.id}`, tag: `group-${g.id}`, room: g.id, from: me.name, ...(icon ? { icon } : {}) }), now());
  const t = now(), to = "room = ?1 AND user != ?2 AND gone = 0 AND quiet = 0 AND (told = 0 OR seen >= told OR toldat < ?3)", say = JSON.stringify({ title: g.name, body: `${me.name}: ${body.length > 110 ? `${body.slice(0, 107)}...` : body}`, url: `/#/group/${g.id}`, tag: `group-${g.id}`, room: g.id, from: me.name, ...(icon ? { icon } : {}) });
  await env.DB.batch([env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?4, ?5 FROM seats JOIN subs s ON s.user = seats.user WHERE ${to.replace(/\b(user|gone|quiet)\b/g, "seats.$1")} AND instr(',' || s.prefs || ',', ',people,') > 0 AND ${apart("?2", "seats.user")} AND seats.user NOT IN (SELECT id FROM users WHERE key IN (SELECT value FROM json_each(?6)))`).bind(g.id, me.id, t - 6e5, say, t, names),
    env.DB.prepare(`UPDATE seats SET told = (SELECT max(id) FROM lines WHERE room = ?1), toldat = ?4 WHERE ${to}`).bind(g.id, me.id, t - 6e5, t)]);
}

// a line this person can see and answer
export const heard = async (db, g, me, id) => !!(await one(db, `SELECT 1 x FROM lines l WHERE l.id = ?3 AND l.room = ?1 AND l.kind = '' AND l.made >= ?4 AND ${apart("?2", "l.a")}`, g.id, me, Math.trunc(+id) || 0, g.since));
// taken back by whoever said it, or taken down by whoever runs the group
export async function unsay(db, g, me, id) { const l = await one(db, "SELECT media FROM lines WHERE id = ?1 AND room = ?2 AND kind = '' AND (a = ?3 OR ?4 = 1)", id, g.id, me, runs(g, me) ? 1 : 0); if (!l) return false; await db.batch([["DELETE FROM lines WHERE id = ?", id], ["DELETE FROM feels WHERE k = 'l' AND msg = ?", id], ...Chat.gone("l", id)].map(([q, ...x]) => db.prepare(q).bind(...x))); await Chat.loose(db, l.media); await Chat.stir(db, `g${g.id}`); return true; }
export const seek = (db, g, me, q) => all(db, `SELECT l.id, l.text, l.made at, l.a = ?2 mine, u.name by FROM lines l JOIN users u ON u.id = l.a WHERE l.room = ?1 AND l.kind = '' AND l.made >= ?3 AND ${Chat.LIVE("l")} AND ${apart("?2", "l.a")} AND l.text LIKE ?4 ESCAPE '\\' ORDER BY l.id DESC LIMIT 50`, g.id, me, g.since, Chat.escape(q));
// who has seen a line, of those who let it be known
export const saw = (db, g, me, id) => all(db, `SELECT u.name FROM seats t JOIN users u ON u.id = t.user WHERE t.room = ?1 AND t.gone = 0 AND t.user != ?2 AND t.seen >= ?3 AND u.shy = 0 AND ${apart("?2", "u.id")} ORDER BY u.name`, g.id, me, id);
export async function start(db, me, name) { const id = random(5); await run(db, "INSERT INTO rooms (id, name, owner, link, made) VALUES (?, ?, ?, ?, ?)", id, name, me, random(8), now()); await sit(db, id, me); await line(db, id, me, "", { kind: "made" }); return seat(db, id, me); }
// people who follow you, haven't blocked you, take new messages, and didn't walk out of this group before. Returns who was added.
export async function add(db, g, me, names) {
  const ask = [...new Set((Array.isArray(names) ? names : []).map((x) => String(x).toLowerCase()))].slice(0, MOST); if (!ask.length) return [];
  const can = await all(db, `SELECT u.id, u.name FROM users u JOIN follows f ON f.a = u.id AND f.b = ?1 WHERE u.key IN (SELECT value FROM json_each(?2)) AND u.dm = 1 AND ${apart("u.id", "?1")} AND NOT EXISTS (SELECT 1 FROM seats t WHERE t.room = ?3 AND t.user = u.id) AND (SELECT count(*) FROM seats t WHERE t.user = u.id AND t.gone = 0) < ${MINE}`, me, JSON.stringify(ask), g.id), left = MOST - await seats(db, g.id), out = can.slice(0, Math.max(0, left));
  for (const u of out) { await sit(db, g.id, u.id); await line(db, g.id, u.id, "", { kind: "in" }); } return out;
}
export const byLink = (db, link) => (/^[0-9a-f]{16}$/.test(link || "") ? one(db, "SELECT r.id, r.name, r.owner, r.link, r.picat, r.about, u.name host, (SELECT count(*) FROM seats t WHERE t.room = r.id AND t.gone = 0) people FROM rooms r LEFT JOIN users u ON u.id = r.owner WHERE r.link = ?", link) : null);
export async function enter(db, g, me) { if (await seat(db, g.id, me)) return; await sit(db, g.id, me); await line(db, g.id, me, "", { kind: "in" }); }
export const relink = (db, id) => run(db, "UPDATE rooms SET link = ? WHERE id = ?", random(8), id);
export const end = (db, id) => db.batch(["DELETE FROM lines WHERE room = ?", "DELETE FROM seats WHERE room = ?", "DELETE FROM rooms WHERE id = ?", "DELETE FROM ways WHERE chat = 'g' || ?", "DELETE FROM holds WHERE chat = 'g' || ?", "DELETE FROM fades WHERE chat = 'g' || ?"].map((q) => db.prepare(q).bind(id)));
// out, by choice or by the owner's. Whoever starts a group and leaves hands it to the one who has been there longest; the last one out ends it.
export async function leave(db, g, user) {
  await run(db, "UPDATE seats SET gone = 1, boss = 0 WHERE room = ? AND user = ?", g.id, user); await line(db, g.id, user, "", { kind: "out" }); if (!await seats(db, g.id)) return end(db, g.id);
  if (g.owner === user) await run(db, "UPDATE rooms SET owner = (SELECT user FROM seats WHERE room = ?1 AND gone = 0 ORDER BY boss DESC, made, user LIMIT 1) WHERE id = ?1", g.id);
}
// a person gone for good (people/desk.js, "forget"): their words go, their groups go on without them
export const FORGET = ["UPDATE rooms SET owner = (SELECT t.user FROM seats t WHERE t.room = rooms.id AND t.gone = 0 AND t.user != ?1 ORDER BY t.made, t.user LIMIT 1) WHERE owner = ?1", "DELETE FROM feels WHERE user = ?1", "DELETE FROM lines WHERE a = ?1", "DELETE FROM seats WHERE user = ?1", "DELETE FROM lines WHERE ?1 = ?1 AND room IN (SELECT id FROM rooms WHERE owner IS NULL)", "DELETE FROM seats WHERE ?1 = ?1 AND room IN (SELECT id FROM rooms WHERE owner IS NULL)", "DELETE FROM rooms WHERE ?1 = ?1 AND owner IS NULL"];
export const OLD = "DELETE FROM lines WHERE made < ?1 - 12960000000";                // five months, like messages

