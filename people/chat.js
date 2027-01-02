// WHAT A CHAT CAN HOLD besides words, for two people and for groups alike: voice notes, photos, stickers, polls; a message changed, passed on, pinned, saved;
// how each person keeps their chats; who is here and who is typing. `k`: m for a message between two, l for a line in a group. A conversation's own name
// (`chat`): d and both ids, or g and the group's id.
import { STICKERS } from "../public/js/stickers.js";
const DAY = 864e5, HOUR = 36e5, now = () => Date.now(), one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();
const TABLE = { m: "msgs", l: "lines" }, random = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((x) => x.toString(16).padStart(2, "0")).join("");
export const two = (a, b) => `d${Math.min(a, b)}-${Math.max(a, b)}`, FOREVER = 9e15;
export const LIVE = (x) => `(${x}.till IS NULL OR ${x}.till > unixepoch() * 1000)`;                       // not faded yet

/* ---------- what came with the words ---------- */
const BIG = { voice: 9e5, photo: 6e5 };
// the first bytes say what it is; nothing else gets in
export function typeOf(b) {
  const t = String.fromCharCode(...b.slice(0, 16)); if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return ["photo", "image/jpeg"]; if (t.startsWith("RIFF") && t.slice(8, 12) === "WEBP") return ["photo", "image/webp"];
  if (b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return ["voice", "audio/webm"]; if (t.slice(4, 8) === "ftyp") return ["voice", "audio/mp4"]; if (t.startsWith("OggS")) return ["voice", "audio/ogg"]; return [];
}
const num = (x, lo, hi) => Math.min(hi, Math.max(lo, Math.round(+x || 0)));
// { data, secs, wave } or { data, w, h, wave }: put away, and its id. null: it can't be used
export async function keep(db, user, m) {
  const data = String(m?.data || ""); if (data.length < 100 || data.length % 4 || !/^[A-Za-z0-9+/]+={0,2}$/.test(data)) return null; const [kind, type] = typeOf(Uint8Array.from(atob(data.slice(0, 32)), (c) => c.charCodeAt(0))), size = Math.floor(data.length * .75); if (!kind || size > BIG[kind]) return null;
  const id = random(8), wave = kind === "voice" ? String(m.wave || "").replace(/[^0-9]/g, "").slice(0, 64) : /^data:image\/(jpeg|webp);base64,[A-Za-z0-9+/=]{20,1500}$/.test(m.wave || "") ? m.wave : ""; await run(db, "INSERT INTO media (id, user, kind, type, secs, wave, w, h, size, data, made) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", id, user, kind, type, kind === "voice" ? Math.min(180, Math.max(.3, +m.secs || 1)) : null, wave, kind === "photo" ? num(m.w, 1, 4000) : null, kind === "photo" ? num(m.h, 1, 4000) : null, size, data, now()); return { id, kind };
}
// only for whoever is in a conversation it was said in
export const fetchOne = (db, me, id) => one(db, `SELECT type, data FROM media v WHERE v.id = ?1 AND (EXISTS (SELECT 1 FROM msgs m WHERE m.media = ?1 AND (m.a = ?2 OR m.b = ?2) AND ${LIVE("m")}) OR EXISTS (SELECT 1 FROM lines l JOIN seats t ON t.room = l.room AND t.user = ?2 AND t.gone = 0 AND l.made >= t.made WHERE l.media = ?1 AND ${LIVE("l")}))`, String(id || ""), me);
// a poll, a sticker: what may be in `extra`
export function extraOf(body) {
  if (body.sticker) return STICKERS[body.sticker] ? { s: String(body.sticker) } : null;
  if (body.poll) { const t = (x, n) => String(x ?? "").replace(/\s+/g, " ").trim().slice(0, n), q = t(body.poll.q, 120), o = [...new Set((Array.isArray(body.poll.o) ? body.poll.o : []).map((x) => t(x, 50)).filter(Boolean))].slice(0, 8); return q.length > 1 && o.length > 1 ? { poll: { q, o } } : null; }
  return undefined;
}
// a few words for a line in a list, an alert, or a message being answered
export const gist = (r) => { const x = typeof r.extra === "string" ? JSON.parse(r.extra) : r.extra || {}; return r.slip ? "A slip" : r.vk === "voice" ? `Voice note, ${clock(r.secs)}` : r.vk === "photo" ? `Photo${r.text ? `: ${r.text}` : ""}` : x.s ? "Sticker" : x.poll ? `Poll: ${x.poll.q}` : x.climb ? "A climb" : r.media ? "Something that has gone" : r.text; };
export const clock = (s) => `${Math.floor(Math.round(s || 0) / 60)}:${String(Math.round(s || 0) % 60).padStart(2, "0")}`;
// columns and joins a message needs to be shown; `t`: its name in the query
export const MORE = (t) => `${t}.extra, ${t}.media, ${t}.edited, ${t}.till, v.kind vk, v.secs, v.wave, v.w, v.h, v.data IS NULL lost`, JOIN = (t) => `LEFT JOIN media v ON v.id = ${t}.media`;
export const shown = (r) => { const x = r.extra ? JSON.parse(r.extra) : {}; return { ...(r.edited ? { edited: 1 } : {}), ...(r.till ? { till: r.till } : {}), ...(x.f ? { fwd: 1 } : {}), ...(x.s ? { sticker: x.s } : {}), ...(x.poll ? { poll: { q: x.poll.q, o: x.poll.o.map((t) => [t, 0]) } } : {}), ...(x.go ? { go: x.go } : {}), ...(x.climb ? { climb: x.climb } : {}), ...(r.media ? (r.vk && !r.lost ? { [r.vk]: r.vk === "voice" ? { id: r.media, secs: r.secs, wave: r.wave } : { id: r.media, w: r.w, h: r.h, blur: r.wave } } : { lost: 1 }) : {}) }; };
// votes and saves, put on the messages shown
export async function dress(db, k, list, me) {
  const polls = list.filter((m) => m.poll), ids = JSON.stringify(polls.map((m) => m.id)), by = new Map(list.map((m) => [m.id, m]));
  if (polls.length) for (const r of await all(db, "SELECT msg, o, count(*) n, max(user = ?2) my FROM votes WHERE k = ?1 AND msg IN (SELECT value FROM json_each(?3)) GROUP BY msg, o", k, me, ids)) { const p = by.get(r.msg)?.poll; if (p?.o[r.o]) { p.o[r.o][1] = r.n; if (r.my) p.my = r.o; } }
  if (list.length) for (const r of await all(db, "SELECT msg FROM stars WHERE user = ? AND k = ? AND msg >= ?", me, k, list[0].id)) { const m = by.get(r.msg); if (m) m.star = 1; }
  return list;
}
export const vote = (db, k, msg, user, o) => (o == null ? run(db, "DELETE FROM votes WHERE k = ? AND msg = ? AND user = ?", k, msg, user) : run(db, "INSERT INTO votes (k, msg, user, o) VALUES (?, ?, ?, ?) ON CONFLICT (k, msg, user) DO UPDATE SET o = excluded.o", k, msg, user, o));
export const star = (db, user, k, msg, on) => (on ? run(db, "INSERT INTO stars (user, k, msg, made) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING", user, k, msg, now()) : run(db, "DELETE FROM stars WHERE user = ? AND k = ? AND msg = ?", user, k, msg));
// everything this person saved that is still there, and where it was said
export async function starred(db, me) {
  const row = (r) => ({ id: r.id, k: r.k, in: r.k === "l" ? `#${r.room}` : r.who, where: r.k === "l" ? r.title : r.who, by: r.mine ? "You" : r.by, text: gist(r), at: r.made });
  const m = await all(db, `SELECT 'm' k, m.id, m.text, m.slip, m.made, m.extra, m.media, v.kind vk, v.secs, m.a = ?1 mine, u.name who, u.name by, s.made smade FROM stars s JOIN msgs m ON m.id = s.msg AND (m.a = ?1 OR m.b = ?1) AND ${LIVE("m")} JOIN users u ON u.id = CASE WHEN m.a = ?1 THEN m.b ELSE m.a END ${JOIN("m")} WHERE s.user = ?1 AND s.k = 'm' ORDER BY s.made DESC LIMIT 100`, me);
  const l = await all(db, `SELECT 'l' k, l.id, l.text, l.slip, l.made, l.extra, l.media, l.room, r.name title, v.kind vk, v.secs, l.a = ?1 mine, u.name by, s.made smade FROM stars s JOIN lines l ON l.id = s.msg AND ${LIVE("l")} JOIN seats t ON t.room = l.room AND t.user = ?1 AND t.gone = 0 AND l.made >= t.made JOIN rooms r ON r.id = l.room JOIN users u ON u.id = l.a ${JOIN("l")} WHERE s.user = ?1 AND s.k = 'l' ORDER BY s.made DESC LIMIT 100`, me);
  return [...m, ...l].sort((a, b) => b.smade - a.smade).map(row);
}
// a message's words changed, by whoever said them, within the hour
export async function change(db, k, id, me, text) { const r = await run(db, `UPDATE ${TABLE[k]} SET text = ?, edited = ? WHERE id = ? AND a = ? AND made > ? AND slip IS NULL AND text != '' AND text NOT LIKE 'Code %'${k === "l" ? " AND kind = ''" : ""}`, text, now(), id, me, now() - HOUR); return !!r.meta.changes; }
// what has to be said again somewhere else: the words, and whatever came with them
export const again = (db, k, id) => one(db, `SELECT text, slip, media, extra FROM ${TABLE[k]} WHERE id = ?`, id);
// when nobody has a message with this voice note or photo any more, it goes too
export const loose = (db, id) => (id ? run(db, "DELETE FROM media WHERE id = ?1 AND NOT EXISTS (SELECT 1 FROM msgs WHERE media = ?1) AND NOT EXISTS (SELECT 1 FROM lines WHERE media = ?1)", id) : null);
export const gone = (k, id) => [["DELETE FROM votes WHERE k = ? AND msg = ?", k, id], ["DELETE FROM stars WHERE k = ? AND msg = ?", k, id]];

/* ---------- a conversation as it stands ---------- */
export const stir = (db, chat) => run(db, "INSERT INTO stirs (chat, v) VALUES (?, 1) ON CONFLICT (chat) DO UPDATE SET v = v + 1", chat);
export const fade = async (db, chat) => (await one(db, "SELECT ms FROM fades WHERE chat = ?", chat))?.ms || 0;
export const state = async (db, chat, k, way, me) => {
  const r = await one(db, `SELECT (SELECT v FROM stirs WHERE chat = ?1) v, (SELECT ms FROM fades WHERE chat = ?1) ms, (SELECT msg FROM holds WHERE chat = ?1) held, w.pin, w.mute, w.arch, w.nick, w.look, (SELECT look FROM ways WHERE user = ?2 AND chat = '*') looks FROM (SELECT 1) LEFT JOIN ways w ON w.user = ?2 AND w.chat = ?3`, chat, me, way);
  const h = r.held && await one(db, `SELECT x.id, x.text, x.slip, x.extra, x.media, v.kind vk, v.secs FROM ${TABLE[k]} x ${JOIN("x")} WHERE x.id = ? AND ${LIVE("x")}`, r.held); return { v: r.v || 0, fade: r.ms || 0, ...(h ? { held: { id: h.id, text: gist(h).slice(0, 120) } } : {}), way: { pin: !!r.pin, mute: r.mute > now() ? r.mute : 0, arch: !!r.arch, nick: r.nick || "", look: look(r.look), all: look(r.looks) } };
};
const look = (s) => { try { return JSON.parse(s) || null; } catch { return null; } };
export const FADES = [0, DAY, 7 * DAY, 30 * DAY];
// how this person keeps this chat. Only what belongs there
export async function way(db, me, chat, x) {
  const set = {}; if ("pin" in x) set.pin = x.pin ? now() : 0; if ("mute" in x) set.mute = x.mute === -1 ? FOREVER : x.mute > 0 ? now() + Math.min(365 * DAY, +x.mute) : 0; if ("arch" in x) { set.arch = x.arch ? 1 : 0; if (x.arch) set.pin = 0; } if ("mark" in x) set.mark = x.mark ? 1 : 0; if ("nick" in x) set.nick = String(x.nick || "").replace(/[\u0000-\u001f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, "").trim().slice(0, 24) || null;
  if ("look" in x) { const l = x.look && Object.fromEntries(Object.entries(x.look).filter(([k, v]) => /^(ink|back|shape|size|quick)$/.test(k) && typeof v === "string" && v.length < 13)); set.look = l && Object.keys(l).length ? JSON.stringify(l) : null; } const k = Object.keys(set); if (!k.length) return;
  await run(db, `INSERT INTO ways (user, chat, ${k.join()}) VALUES (?, ?, ${k.map(() => "?").join()}) ON CONFLICT (user, chat) DO UPDATE SET ${k.map((c) => `${c} = excluded.${c}`).join()}`, me, chat, ...k.map((c) => set[c]));
  if ("mute" in set && chat[0] === "g") await run(db, "UPDATE seats SET quiet = ? WHERE room = ? AND user = ?", set.mute ? 1 : 0, chat.slice(1), me);
}
export const ways = async (db, me) => new Map((await all(db, "SELECT * FROM ways WHERE user = ?", me)).map((w) => [w.chat, { ...(w.pin ? { pin: w.pin } : {}), ...(w.mute > now() ? { mute: w.mute } : {}), ...(w.arch ? { arch: 1 } : {}), ...(w.mark ? { mark: 1 } : {}), ...(w.nick ? { nick: w.nick } : {}) }]));
// this person has just been here (and is typing there). Written at most every twenty seconds, or when the typing changes
export const at = (db, me, typing = null) => run(db, "INSERT INTO here (user, at, typing, tat) VALUES (?1, ?2, ?3, ?4) ON CONFLICT (user) DO UPDATE SET at = ?2, typing = ?3, tat = ?4 WHERE here.at < ?2 - 20000 OR here.typing IS NOT ?3 OR (?3 IS NOT NULL AND here.tat < ?2 - 3000)", me, now(), typing, typing ? now() : 0);
// how a conversation stands right now: its number, who is typing in it, and when the other one was last here
export async function pulse(db, chat, me, other = null) {
  const t = now(), r = await one(db, "SELECT v FROM stirs WHERE chat = ?", chat), w = await all(db, "SELECT u.name FROM here h JOIN users u ON u.id = h.user WHERE h.typing = ? AND h.tat > ? AND h.user != ? LIMIT 3", chat, t - 7000, me), h = other && await one(db, "SELECT h.at FROM here h JOIN users u ON u.id = h.user WHERE h.user = ?1 AND u.shy = 0 AND EXISTS (SELECT 1 FROM users z WHERE z.id = ?2 AND z.shy = 0) AND EXISTS (SELECT 1 FROM msgs WHERE a = ?1 AND b = ?2)", other, me);
  return { v: r?.v || 0, ...(w.length ? { typing: w.map((x) => x.name) } : {}), ...(h ? { here: h.at } : {}) };
}
export const escape = (q) => `%${q.replace(/[\\%_]/g, "\\$&")}%`;

/* ---------- what goes by itself ---------- */
const ROOM = 28e7;                                          // as much as the free database has room for, with some to spare: the oldest go first
export async function tidy(db) {
  const t = now(); await db.batch(["DELETE FROM msgs WHERE till IS NOT NULL AND till < ?1", "DELETE FROM lines WHERE till IS NOT NULL AND till < ?1", "UPDATE seats SET quiet = 0 WHERE quiet = 1 AND EXISTS (SELECT 1 FROM ways w WHERE w.user = seats.user AND w.chat = 'g' || seats.room AND w.mute > 0 AND w.mute < ?1)", "UPDATE ways SET mute = 0 WHERE mute > 0 AND mute < ?1", "DELETE FROM moves WHERE made < ?1 - 600000", "DELETE FROM media WHERE made < ?1 - 3600000 AND NOT EXISTS (SELECT 1 FROM msgs WHERE media = media.id) AND NOT EXISTS (SELECT 1 FROM lines WHERE media = media.id)", "UPDATE media SET data = NULL, size = 0 WHERE made < ?1 - 7776000000 AND data IS NOT NULL"].map((q) => db.prepare(q).bind(t)));
  let n = (await one(db, "SELECT total(size) n FROM media")).n; while (n > ROOM) { const l = await all(db, "SELECT id, size FROM media WHERE data IS NOT NULL ORDER BY made LIMIT 50"); if (!l.length) break; await run(db, "UPDATE media SET data = NULL, size = 0 WHERE id IN (SELECT value FROM json_each(?))", JSON.stringify(l.map((x) => x.id))); n -= l.reduce((a, x) => a + x.size, 0); }
}
export const FORGET = ["DELETE FROM ways WHERE user = ?1 OR chat = 'u' || CAST(?1 AS INTEGER)", "DELETE FROM here WHERE user = ?1", "DELETE FROM votes WHERE user = ?1", "DELETE FROM stars WHERE user = ?1", "DELETE FROM media WHERE user = ?1", "DELETE FROM moves WHERE user = ?1"];
