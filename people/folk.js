// PEOPLE TOGETHER: what somebody's rating is, and messages between two people.
const DAY = 864e5, HOUR = 36e5, now = () => Date.now();
const one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();

import * as Chat from "./chat.js";

/* ---------- the rating: out of 10, from finished slips only ---------- */
// The odds say how often a slip like yours should land. 6.0 is landing exactly that often; more goes up, less goes down. So one safe slip after
// another earns little, a long shot that misses costs little, and luck alone doesn't get far: it takes many slips to move a lot.
// `fair`: how often a slip at this price really lands. Every match on it leaves the bookmaker his share (about 6 kobo in the naira).
export const fair = (odds, legs) => Math.min(.95, .94 ** legs / Math.max(1.01, odds));
export const NEED = 3;
export function rating({ won, lost, e, v }) { if ((won || 0) + (lost || 0) < NEED) return null; const z = (won - e) / Math.sqrt(v + .75); return Math.round(Math.min(10, Math.max(1, 6 + 1.6 * z)) * 10) / 10; }
// for a query about users "u": what a rating is worked out from. A slip its owner removed after it started still counts.
const sum = (what) => `(SELECT ${what} FROM slips x WHERE x.user = u.id AND x.proved = 1 AND x.state IN ('won', 'lost'))`;
export const TALLY = `${sum("total(x.state = 'won')")} won, ${sum("total(x.state = 'lost')")} lost, ${sum("total(x.fair)")} e, ${sum("total(x.fair * (1 - x.fair))")} v, (SELECT count(*) FROM follows f WHERE f.b = u.id) followers`;

/* ---------- messages ---------- */
export const LONG = 500, FIRST = 10;                         // a message this long at most; and this many to somebody who hasn't answered yet
const pair = "((m.a = ?1 AND m.b = ?2) OR (m.a = ?2 AND m.b = ?1))";
// the message this one answers: whose, and its first words. Taken back since: only that it was there.
export const answers = (r, me) => (r.re ? { re: r.qa == null ? { gone: true } : { id: r.re, mine: r.qa === me, ...(r.qn ? { by: r.qn } : {}), text: Chat.gist({ text: r.qtext, slip: r.qslip, extra: r.qextra, media: r.qmedia, vk: r.qk, secs: r.qsecs }).slice(0, 90) } } : {});
// how people feel about these messages, put on them. `k`: m, between two; l, in a group.
// one emoji, whichever it is
export const FEEL = (e) => /^(\p{Extended_Pictographic}|\p{Emoji_Component})+$/u.test(e) && !/^[0-9#*]+$/.test(e) && [...new Intl.Segmenter("en", { granularity: "grapheme" }).segment(e)].length === 1 && e.length < 24;
export async function felt(db, k, list, me) {
  if (!list.length) return list; const by = new Map(list.map((m) => [m.id, m]));
  for (const r of await all(db, "SELECT msg, e, count(*) n, max(user = ?2) my FROM feels WHERE k = ?1 AND msg IN (SELECT value FROM json_each(?3)) GROUP BY msg, e ORDER BY n DESC, e", k, me, JSON.stringify([...by.keys()]))) { const m = by.get(r.msg); (m.felt ||= []).push([r.e, r.n]); if (r.my) m.my = r.e; }
  return list;
}
export const feel = (db, k, id, me, e) => (e ? run(db, "INSERT INTO feels (k, msg, user, e) VALUES (?, ?, ?, ?) ON CONFLICT (k, msg, user) DO UPDATE SET e = excluded.e", k, id, me, e) : run(db, "DELETE FROM feels WHERE k = ? AND msg = ? AND user = ?", k, id, me));
// a slip in a message; one match on it is shown as the pick it is
export const sent = (r) => (r.slip ? { slip: r.slip, odds: r.odds, legs: r.n, state: r.state, ...(r.one ? { one: JSON.parse(r.one)[0] } : {}) } : {});
const shape = (r, me) => ({ id: r.id, mine: r.a === me, text: r.text, at: r.made, ...(r.shy ? {} : { seen: !!r.seen }), ...Chat.shown(r), ...answers(r, me), ...sent(r) });
const SAID = (more = "") => `m.id, m.a, m.b, m.text, m.slip, m.made, m.seen, m.re, ${Chat.MORE("m")}, (SELECT max(z.shy) FROM users z WHERE z.id IN (m.a, m.b)) shy, q.a qa, q.text qtext, q.slip qslip, q.extra qextra, q.media qmedia, qv.kind qk, qv.secs qsecs, s.odds, s.state, json_array_length(s.legs) n, CASE WHEN json_array_length(s.legs) = 1 THEN s.legs END one${more} FROM msgs m LEFT JOIN slips s ON s.id = m.slip LEFT JOIN msgs q ON q.id = m.re LEFT JOIN media qv ON qv.id = q.media ${Chat.JOIN("m")}`;
// may this person write to that one? Anybody may, unless they take no new messages; and ten to somebody who hasn't answered is enough. Says what is in the way.
export async function may(db, me, u) {
  const r = await one(db, `SELECT (SELECT dm FROM users WHERE id = ?2) dm, EXISTS (SELECT 1 FROM follows WHERE a = ?2 AND b = ?1) back, EXISTS (SELECT 1 FROM msgs WHERE a = ?2 AND b = ?1) wrote, (SELECT count(*) FROM msgs WHERE a = ?1 AND b = ?2) sent`, me, u);
  if (r.wrote) return ""; if (!r.dm) return "off"; return !r.back && r.sent >= FIRST ? "wait" : "";
}
export const NO = { off: "They aren't taking new messages", wait: "Wait for them to answer first" };
export async function chats(db, me) {
  const rows = await all(db, `SELECT ${SAID(`, u.name, (SELECT count(*) FROM msgs z WHERE z.a = u.id AND z.b = ?1 AND z.seen = 0 AND ${Chat.LIVE("z")}) fresh, (SELECT h.at FROM here h WHERE h.user = u.id AND u.shy = 0) here, u.id uid`)} JOIN users u ON u.id = CASE WHEN m.a = ?1 THEN m.b ELSE m.a END
    WHERE m.id IN (SELECT max(id) FROM msgs WHERE (a = ?1 OR b = ?1) AND ${Chat.LIVE("msgs")} AND id > coalesce((SELECT upto FROM wipes w WHERE w.user = ?1 AND w.other = CASE WHEN msgs.a = ?1 THEN msgs.b ELSE msgs.a END), 0) GROUP BY CASE WHEN a = ?1 THEN b ELSE a END) AND NOT EXISTS (SELECT 1 FROM blocks k WHERE (k.a = ?1 AND k.b = u.id) OR (k.a = u.id AND k.b = ?1)) ORDER BY m.id DESC LIMIT 200`, me), w = await Chat.ways(db, me), me_ = await one(db, "SELECT shy FROM users WHERE id = ?", me);
  return rows.map((r) => ({ with: r.name, fresh: r.fresh, last: shape(r, me), ...(r.here && !me_?.shy && now() - r.here < 9e4 ? { here: 1 } : {}), ...w.get(`u${r.uid}`) }));
}
export const PAGE = 80;
export async function talk(db, me, u, before = 0) {
  const rows = await all(db, `SELECT ${SAID()} WHERE ${pair} AND ${Chat.LIVE("m")} AND (?3 = 0 OR m.id < ?3) AND m.id > coalesce((SELECT upto FROM wipes WHERE user = ?1 AND other = ?2), 0) ORDER BY m.id DESC LIMIT ${PAGE}`, me, u, before), from = rows.filter((r) => r.b === me && !r.seen).at(-1)?.id; if (from && !before) { await run(db, "UPDATE msgs SET seen = 1 WHERE a = ? AND b = ? AND seen = 0", u, me); await Chat.stir(db, Chat.two(me, u)); }
  return { said: await Chat.dress(db, "m", await felt(db, "m", rows.reverse().map((r) => shape(r, me)), me), me), more: rows.length === PAGE, ...(from ? { from } : {}) };
}
// is this message one of theirs? For answering it, or saying how you feel about it
export const ours = async (db, me, u, id) => !!(await one(db, `SELECT 1 x FROM msgs m WHERE m.id = ?3 AND ${pair}`, me, u, Math.trunc(+id) || 0));
export const write = async (db, me, u, text, slip = null, re = null, { extra = null, media = null } = {}) => {
  const chat = Chat.two(me, u), ms = await Chat.fade(db, chat), r = await run(db, "INSERT INTO msgs (a, b, text, slip, made, re, extra, media, till) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", me, u, text, slip, now(), re, extra && JSON.stringify(extra), media, ms ? now() + ms : null);
  await Chat.stir(db, chat); await run(db, "UPDATE ways SET arch = 0 WHERE chat = ? AND user = ? AND mute < ?", `u${me}`, u, now()); return r.meta.last_row_id;                     // a chat that was put away comes back with something new in it, unless it is muted
};
export const fromThem = (db, me, u) => one(db, "SELECT EXISTS (SELECT 1 FROM msgs WHERE a = ?2 AND b = ?1) OR EXISTS (SELECT 1 FROM follows WHERE a = ?2 AND b = ?1) x", me, u).then((r) => !!r.x);
export const seek = (db, me, u, q) => all(db, `SELECT m.id, m.text, m.made at, m.a = ?1 mine FROM msgs m WHERE ${pair} AND ${Chat.LIVE("m")} AND m.text LIKE ?3 ESCAPE '\\' AND m.id > coalesce((SELECT upto FROM wipes WHERE user = ?1 AND other = ?2), 0) ORDER BY m.id DESC LIMIT 50`, me, u, Chat.escape(q));
// taken back: gone for both, and so is the slip it sent
export async function unsay(db, me, id) { const m = await one(db, "SELECT id, b, slip, media FROM msgs WHERE id = ? AND a = ?", id, me); if (!m) return false; await db.batch([db.prepare("DELETE FROM msgs WHERE id = ?").bind(m.id), db.prepare("DELETE FROM feels WHERE k = 'm' AND msg = ?").bind(m.id), ...Chat.gone("m", m.id).map(([q, ...x]) => db.prepare(q).bind(...x)), ...(m.slip ? [db.prepare("DELETE FROM sent WHERE slip = ? AND a = ? AND b = ?").bind(m.slip, me, m.b)] : [])]); await Chat.loose(db, m.media); await Chat.stir(db, Chat.two(me, m.b)); return true; }
// the whole chat, for one of the two
export const wipe = (db, me, u) => db.batch([db.prepare("INSERT INTO wipes (user, other, upto) VALUES (?1, ?2, (SELECT coalesce(max(id), 0) FROM msgs WHERE (a = ?1 AND b = ?2) OR (a = ?2 AND b = ?1))) ON CONFLICT (user, other) DO UPDATE SET upto = excluded.upto").bind(me, u), db.prepare("UPDATE msgs SET seen = 1 WHERE a = ?2 AND b = ?1").bind(me, u)]);
// what the owner sees when somebody is reported: who, why, and the last things that person wrote to whoever reported them. Nothing else, ever.
export async function report(db, me, u, why) {
  const said = (await all(db, "SELECT text, made FROM (SELECT text, made FROM msgs WHERE a = ?1 AND b = ?2 AND text != '' UNION ALL SELECT l.text, l.made FROM lines l JOIN seats t ON t.room = l.room AND t.user = ?2 AND l.made >= t.made WHERE l.a = ?1 AND l.kind = '' AND l.text != '') ORDER BY made DESC LIMIT 15", u, me)).reverse();
  await run(db, "INSERT INTO reports (a, b, why, said, made) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT (a, b) DO UPDATE SET why = ?3, said = ?4, made = ?5, done = 0", me, u, why, JSON.stringify(said), now());
}
