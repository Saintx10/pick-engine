// WHAT THE OWNER SEES, and what the owner may do. The owner's app (desk/) shows it; the alarm's knock (alerts.js, "tick") looks at it too,
// so that trouble reaches the owner's phone without anybody looking.
import { file } from "./alerts.js";
import { FORGET } from "./group.js"; import * as Climbs from "./climbs.js"; import { FORGET as CALLS } from "./calls.js"; import { FORGET as CHAT } from "./chat.js";
const DAY = 864e5, HOUR = 36e5, MIN = 6e4, now = () => Date.now(); export const lagos = (t = now()) => new Date(t + HOUR), today = (t) => lagos(t).toISOString().slice(0, 10);
const all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, one = (db, q, ...x) => db.prepare(q).bind(...x).first(), run = (db, q, ...x) => db.prepare(q).bind(...x).run();
export const mark = async (db, k) => { const r = await one(db, "SELECT v FROM marks WHERE k = ?", k); try { return r && JSON.parse(r.v); } catch { return r.v; } };
export const setMark = (db, k, v) => run(db, "INSERT INTO marks (k, v) VALUES (?, ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v", k, JSON.stringify(v));
const many = (n, a, b = `${a}s`) => `${n} ${n === 1 ? a : b}`, ago = (ms) => (ms < 90 * MIN ? many(Math.max(1, Math.round(ms / MIN)), "minute") : many(Math.round(ms / HOUR), "hour"));

/* ---------- counting: how many, never who ---------- */
// Phones that opened Nod today, for the first time ever, as an app, and again the day (or the week) after their first; downloads; slips saved; climb steps staked.
const COUNTED = ["open", "new", "app", "next", "week", "file", "slip", "climb"], SCREENS = ["today", "tailor", "climb", "boom", "live", "card", "people", "history", "you", "chat", "group"], FROM = ["whatsapp", "instagram", "x", "facebook", "tiktok", "telegram", "snapchat", "search", "nod", "other"];
const clean = (x, n = 40) => String(x ?? "").normalize("NFC").replace(/[^\p{L}\p{N} .,'()+/-]/gu, "").replace(/\s+/g, " ").trim().slice(0, n);
// What a phone said, as names of totals to add one to. The first time a phone opens Nod each day it is also added to its town (as far as the network
// shows: Cloudflare's guess, never the phone's own position), its make and its system. Each is a total for that day: nothing ties a town to a phone or a name.
export function heard(body, cf = {}) {
  const w = (Array.isArray(body.what) ? body.what : []).filter((x) => COUNTED.includes(x)), p = body.phone || {}, out = [...w];
  if (w.includes("open")) {
    const land = clean(cf.country, 2); if (land) out.push(`land:${land}`, `place:${land}|${clean(cf.region)}|${clean(cf.city)}`);
    for (const k of ["make", "model", "system", "browser"]) if (clean(p[k])) out.push(`${k}:${clean(p[k])}`); if (FROM.includes(p.from)) out.push(`from:${p.from}`); out.push(`hour:${String(lagos().getUTCHours()).padStart(2, "0")}`);
  }
  if (SCREENS.includes(body.screen)) out.push(`screen:${body.screen}`); return [...new Set(out)];
}
// no more than 600 different totals a day: somebody inventing towns and phones can't fill the book
export const count = (db, what) => db.batch(what.map((w) => db.prepare("INSERT INTO counts (day, what, n) SELECT ?1, ?2, 1 WHERE (SELECT count(*) FROM counts WHERE day = ?1) < 600 OR EXISTS (SELECT 1 FROM counts WHERE day = ?1 AND what = ?2) ON CONFLICT (day, what) DO UPDATE SET n = n + 1").bind(today(), w)));
export async function problem(db, k, { said, place, phone, mark: from = "" }) {
  const t = now(); await run(db, "INSERT INTO problems (k, said, place, phone, n, first, last, mark) SELECT ?1, ?2, ?3, ?4, 1, ?5, ?5, ?6 WHERE (SELECT count(*) FROM problems) < 200 OR EXISTS (SELECT 1 FROM problems WHERE k = ?1) ON CONFLICT (k) DO UPDATE SET n = n + 1, last = ?5, phone = ?4, state = CASE WHEN mark = ?6 THEN state ELSE NULL END, mark = ?6", k, said, place, phone, t, from);      // back in a newer release: whatever was tried didn't help
}

// what could stop Nod one day, from what Steward wrote down (people/helpers.js): [how it is, in words]
export const roots = (r) => { const gb = (r.repo / 1e6).toFixed(1); return [r.key === null ? ["fine", "The robot's key has no end date"] : r.key > 30 ? ["fine", `The robot's key lasts ${r.key} more days`] : [r.key > 7 ? "look" : "wrong", r.key ? `The robot's key ends in ${many(r.key, "day")}. Ask Steward how to renew it` : "The robot's key has ended, so nothing new can start. Ask Steward how to renew it"],
  [r.bytes > 480e6 ? "wrong" : r.bytes > 400e6 ? "look" : "fine", `People's things take ${Math.max(1, Math.round(r.bytes / 1e6))} of 500 MB`], [r.repo > 4.5e6 ? "wrong" : r.repo > 3e6 ? "look" : "fine", `The project takes ${gb} of 5 GB`], [r.phones > 120 ? "look" : "fine", r.phones > 120 ? `${r.phones} phones in one day. The free plan on Cloudflare stops somewhere past that. Ask Steward what to do` : `${many(r.phones, "phone")} on the busiest day of the week. The free plan carries over a hundred`]]; };

/* ---------- is everything well? each line: what, how it is ("fine", "look", "wrong"), and in words ---------- */
export async function health(env, t = now()) {
  const [board, past, robot, study, q, bad, tick, deep] = await Promise.all([file(env, "board.json"), file(env, "results.json"), file(env, "robot.json"), file(env, "learned.json"), one(env.DB, "SELECT count(*) n, min(made) old FROM outbox"), one(env.DB, "SELECT count(*) n, sum(last > ?) fresh FROM problems", t - DAY), mark(env.DB, "tick"), mark(env.DB, "roots")]), h = lagos(t).getUTCHours(), out = [], put = (k, name, how, say, who) => out.push({ k, name, how, say, ...(who ? { who } : {}) });
  if (!board) put("card", "Today's card", "wrong", "It can't be read");
  else if (board.day === today(t) && (board.made || "").slice(0, 10) >= board.day) put("card", "Today's card", board.picks.length ? "fine" : "look", board.picks.length ? `${many(board.picks.length, "pick")}, made at ${board.made.slice(11, 16)}` : "No matches today");
  else put("card", "Today's card", h < 1 ? "fine" : "wrong", h < 1 ? "Being made now" : board.day === today(t) ? "The night's work hasn't finished" : `Still showing ${board.day}`);
  if (board) { const soon = board.picks.some((p) => { const w = Date.parse(p.kickoff) - t; return w > 0 && w < 12 * HOUR; }), old = t - Date.parse(board.priced || board.made || 0); put("prices", "Prices", soon && old > 3 * HOUR ? "wrong" : "fine", soon || old < 3 * HOUR ? `Read ${ago(old)} ago` : "Nothing left to price today"); }
  const late = (past?.days || []).flatMap((d) => d.picks).filter((p) => !p.result && t - Date.parse(p.kickoff) > 8 * HOUR); put("results", "Results", !past ? "wrong" : late.length ? "look" : "fine", !past ? "They can't be read" : late.length ? `${many(late.length, "match", "matches")} without a result, first ${late[0].home} v ${late[0].away}` : "Every finished match is marked");
  const gone = t - (+tick || 0), stuck = q.n && t - q.old > 25 * MIN; put("alerts", "Alerts", gone > 16 * MIN || stuck ? "wrong" : "fine", gone > 16 * MIN ? tick ? `The five-minute check last ran ${ago(gone)} ago` : "The five-minute check hasn't run yet" : stuck ? `${q.n} waiting, the oldest for ${ago(t - q.old)}` : q.n ? `${q.n} on their way` : "Nothing waiting");
  // every sport studies once its day is over; a sport out of season is still looked at
  const taught = Object.entries(study || {}), old = taught.filter(([, x]) => t - x.at > 1.6 * DAY).map(([k]) => k), kept = taught.filter(([, x]) => !x.took).map(([k]) => k);
  if (taught.length) put("study", "Learning", old.length ? "look" : "fine", old.length ? `${old.join(", ")} missed a night's study` : `All ${taught.length} sports studied after their last day of play${kept.length ? `. ${kept.join(", ")} kept the old version, which read recent games better` : ""}`, old);
  const used = robot?.months?.[new Date(t).toISOString().slice(0, 7)] || 0; if (robot) put("robot", "Robot time", "fine", `${used.toLocaleString("en")} minutes this month. No limit while the project is public`);
  if (deep) { const l = roots(deep), w = l.find((x) => x[0] === "wrong") || l.find((x) => x[0] === "look"); put("roots", "Staying alive", w ? w[0] : "fine", w ? w[1] : `${l[0][1]}. Room left everywhere`); }
  put("phones", "On people's phones", bad.fresh ? "look" : "fine", bad.fresh ? `${many(bad.fresh, "problem")} in the last day` : "No problems in the last day"); return { lines: out, board, past, robot };
}

// one line to every phone the owner's app is on
export const buzz = (env, say) => run(env.DB, "INSERT INTO outbox (sub, say, made) SELECT id, ?, ? FROM subs WHERE prefs = 'desk'", JSON.stringify(say), now());
// from the knock: new trouble at once (looked at twice an hour), and the day in one line at ten at night
export async function watchman(env, t = now()) {
  if (!env.TRY && lagos(t).getUTCMinutes() % 30 >= 5) return; if (!await one(env.DB, "SELECT 1 x FROM subs WHERE prefs = 'desk'")) return;
  const { lines, past } = await health(env, t), bad = lines.filter((l) => l.how === "wrong"), was = await mark(env.DB, "trouble") || [], fresh = bad.filter((l) => !was.includes(l.k));
  if (bad.map((l) => l.k).join() !== was.join()) await setMark(env.DB, "trouble", bad.map((l) => l.k)); if (fresh.length) await buzz(env, { title: "Nod needs you", body: fresh.map((l) => `${l.name}: ${l.say}.`).join(" "), url: "/#health", tag: "trouble" });
  const day = today(t); if (lagos(t).getUTCHours() < 22) return; const w = await run(env.DB, "INSERT INTO marks (k, v) VALUES ('wrap', ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE marks.v != excluded.v", JSON.stringify(day)); if (!w.meta.changes) return;
  const c = Object.fromEntries((await all(env.DB, "SELECT what, n FROM counts WHERE day = ?", day)).map((x) => [x.what, x.n])), n = (await one(env.DB, "SELECT count(*) n FROM users WHERE made >= ?", Date.parse(`${day}T00:00+01:00`))).n, d = past?.days.find((x) => x.day === day), r = (k) => (d?.picks || []).filter((p) => p.result === k).length;
  await buzz(env, { title: "Nod today", body: `${many(c.open || 0, "phone")}, ${c.new || 0} new. ${many(n, "new profile")}. Picks so far: ${r("won")} landed, ${r("lost")} missed.`, url: "/#now", tag: "wrap" });
}

/* ---------- a person, gone for good: their profile, slips, follows, everything ---------- */
export const forget = (db, id) => db.batch([...FORGET, ...Climbs.FORGET, ...CALLS, ...CHAT, "DELETE FROM notes WHERE user = ?1 OR ref = 'follow-' || CAST(?1 AS INTEGER) OR ref LIKE 'sent-%-' || CAST(?1 AS INTEGER) OR ref LIKE 'nod-%-' || CAST(?1 AS INTEGER) OR ref = 'saved-' || CAST(?1 AS INTEGER)", "DELETE FROM msgs WHERE a = ?1 OR b = ?1", "DELETE FROM wipes WHERE user = ?1 OR other = ?1", "DELETE FROM pics WHERE user = ?1", "DELETE FROM olds WHERE user = ?1", "DELETE FROM nods WHERE user = ?1 OR slip IN (SELECT id FROM slips WHERE user = ?1)", "DELETE FROM reports WHERE a = ?1 OR b = ?1", "UPDATE subs SET user = NULL WHERE user = ?1", "DELETE FROM sent WHERE a = ?1 OR b = ?1 OR slip IN (SELECT id FROM slips WHERE user = ?1)", "DELETE FROM slips WHERE user = ?1", "DELETE FROM follows WHERE a = ?1 OR b = ?1", "DELETE FROM blocks WHERE a = ?1 OR b = ?1", "DELETE FROM sessions WHERE user = ?1", "DELETE FROM users WHERE id = ?1"].map((q) => db.prepare(q).bind(id)));
// a way back in for someone who forgot the password: shown once, works once
export async function wayBack(db, id, sha) { const A = "ABCDEFGHJKMNPQRSTUVWXYZ23456789", c = [...crypto.getRandomValues(new Uint8Array(16))].map((x) => A[x % A.length]).join(""); await run(db, "UPDATE users SET code = ? WHERE id = ?", await sha(c), id); return c.match(/.{4}/g).join("-"); }
