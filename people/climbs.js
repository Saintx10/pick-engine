// CLIMBS TOGETHER: one climb, any number of people, each of them seeing every step. Whoever started it picks each step; everybody on it sees it at once, plays it, and says so.
// Nobody is in until they say yes. A step is always built from Nod's own card; steps taken before it was shared come from the phone, and their results are read again here.
import { faded, far, goal, naira_, verdict } from "../public/js/ladder.js";
import { file, news, tell } from "./alerts.js";
const DAY = 864e5, now = () => Date.now(), one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();
export const MOST = 5000, HAVE = 100;                       // as many people as want to; climbs a person can be on at once
const hex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((x) => x.toString(16).padStart(2, "0")).join("");

// a climb as a phone keeps it, tidied. Nothing in it is taken on trust that can be looked up.
export function tidy(c, legsOf) {
  const n = (x, lo, hi) => { const v = +x; return v >= lo && v <= hi ? v : null; }, stake = n(c?.stake, 10, 1e8), odds = n(c?.odds, 1.3, 50), steps = Number.isInteger(c?.steps) ? n(c.steps, 1, 20) : null; if (!stake || !odds || !steps || !Array.isArray(c.rungs ?? [])) return null;
  const rungs = []; for (const r of (c.rungs || []).slice(-40)) { if (!/^\d{4}-\d\d-\d\d$/.test(r?.day) || !Array.isArray(r.legs) || !r.legs.length || r.legs.length > 15) return null; rungs.push({ day: r.day, made: n(r.made, 1e12, now() + DAY) || now(), legs: legsOf(r) }); }
  return { stake, odds, steps, safe: !!c.safe, made: n(c.made, 1e12, now() + DAY) || now(), rungs };
}

/* ---------- results ---------- */
const due = (l) => !l.result && now() - Date.parse(l.kickoff) > 90 * 60e3;
// the results Nod has for these climbs, written on them. Returns what is new on each one's last step.
async function read(env, list) {
  const days = [...new Set(list.flatMap((d) => d.rungs.flatMap((r) => r.legs.filter(due).map((l) => l.kickoff.slice(0, 10)))))].sort().slice(-8); if (!days.length) return list.map(() => []);
  const files = Object.fromEntries(await Promise.all(days.map(async (d) => [d, await file(env, `claims/${d}.json`)])));
  return list.map((d) => { const fresh = []; for (const r of d.rungs) for (const l of r.legs.filter(due)) { const f = files[l.kickoff.slice(0, 10)]?.[l.id], got = f?.claims?.[l.bet] || (now() - Date.parse(l.kickoff) > 9 * DAY ? "void" : null); if (got) { l.result = got; if (f?.final) l.final = f.final; if (r === d.rungs.at(-1)) fresh.push(l); } } return fresh; });
}
const members = (db, id) => all(db, "SELECT user FROM mates WHERE climb = ? AND state = 'in'", id);
export async function settleClimbs(env, rows) {
  const l = rows.map((r) => JSON.parse(r.data)); if (!l.some((d) => d.rungs.some((r) => r.legs.some(due)))) return rows; const fresh = await read(env, l);
  for (const [i, r] of rows.entries()) {
    const data = JSON.stringify(l[i]); if (data === r.data) continue; const w = await run(env.DB, "UPDATE climbs SET data = ?, changed = ? WHERE id = ? AND data = ?", data, now(), r.id, r.data); r.data = data; if (!w.meta.changes || !fresh[i].length || l[i].end) continue;
    const s = l[i].rungs.at(-1), f = far(l[i]), odds = s.legs.reduce((a, x) => a * x.odds, 1), say = f.state === "top" ? { title: "You made it to the top", body: `All ${l[i].steps} steps landed. ${naira_(l[i].stake)} became ${naira_(paid(l[i]))}.` } : news({ legs: s.legs, odds, state: verdict(s.legs) }, fresh[i], true);
    for (const m of await members(env.DB, r.id)) await tell(env, m.user, "slips", { ref: `climb-${r.id}`, url: `/#/climb/${r.id}`, ...say });
  }
  return rows;
}
// what is there now, from what really happened
export function paid(d) { let have = d.stake, out = 0, won = 0; for (const r of d.rungs) { const v = verdict(r.legs); if (v === "lost") return out; if (v !== "won") continue; have *= r.legs.reduce((a, l) => a * (l.result === "void" ? 1 : l.odds), 1); if (++won < d.steps && d.safe && !out && have >= 2 * d.stake - .5) { out = d.stake; have -= out; } } return have + out; }
export const open = (db) => all(db, "SELECT id, lead, data FROM climbs WHERE changed > ? ORDER BY changed DESC LIMIT 200", now() - 30 * DAY);

/* ---------- as a phone sees it ---------- */
async function shape(env, rows, me) {
  if (!rows.length) return []; await settleClimbs(env, rows); const who = await all(env.DB, "SELECT m.climb, m.user, m.state, u.name, (SELECT p.made FROM plays p JOIN climbs c ON c.id = p.climb WHERE p.climb = m.climb AND p.user = m.user AND p.n = json_array_length(c.data, '$.rungs') - 1) played FROM mates m JOIN users u ON u.id = m.user WHERE m.climb IN (SELECT value FROM json_each(?)) AND m.state IN ('in', 'asked') ORDER BY m.made", JSON.stringify(rows.map((r) => r.id))), names = new Map(who.map((x) => [x.user, x.name]));
  return rows.map((r) => { const { end, ...d } = JSON.parse(r.data), l = who.filter((x) => x.climb === r.id); return { ...d, id: r.id, shared: 1, link: r.link, lead: names.get(r.lead) || "", own: r.lead === me, rungs: d.rungs.map((s) => ({ ...s, by: names.get(s.by) || "" })), people: l.map((x) => ({ name: x.name, in: x.state === "in" ? 1 : 0, ...(x.played ? { played: x.played } : {}) })), ...(end === "stopped" || r.shut ? { end: end || ({ fell: "fell", top: "top" })[far(d).state] || "stopped" } : {}) }; });
}
const ROW = "c.id, c.lead, c.link, c.data, c.made, m.state, m.shut FROM climbs c JOIN mates m ON m.climb = c.id AND m.user = ?1";
export const seat = (db, id, me) => (/^[0-9a-f]{10}$/.test(id || "") ? one(db, `SELECT ${ROW} WHERE c.id = ?2`, me, id) : null);
export async function mine(env, me) {
  const rows = await all(env.DB, `SELECT ${ROW} WHERE m.state IN ('in', 'asked') AND m.shut < 2 AND NOT EXISTS (SELECT 1 FROM blocks k WHERE m.state = 'asked' AND ((k.a = ?1 AND k.b = c.lead) OR (k.a = c.lead AND k.b = ?1))) ORDER BY c.changed DESC LIMIT 60`, me), l = await shape(env, rows, me);
  return { climbs: l.filter((c, i) => rows[i].state === "in" && !faded(c)), asked: l.filter((c, i) => rows[i].state === "asked" && !c.end && !/fell|top/.test(far(c).state)) };
}
export const back = async (env, id, me) => (await shape(env, [await seat(env.DB, id, me)], me))[0];
export const byLink = (db, k) => (/^[0-9a-f]{16}$/.test(k || "") ? one(db, "SELECT c.id, c.lead, c.link, c.data, u.name, (SELECT count(*) FROM mates m WHERE m.climb = c.id AND m.state = 'in') n FROM climbs c JOIN users u ON u.id = c.lead WHERE c.link = ?", k) : null);
export async function look(env, r) { await settleClimbs(env, [r]); const { end, ...d } = JSON.parse(r.data); return { ...d, rungs: d.rungs.map(({ by, ...s }) => s), lead: r.name, n: r.n, ...(end ? { end } : {}) }; }

/* ---------- what can be done with it ---------- */
export async function begin(env, me, d) {
  const was = d.rungs.map((r) => r.legs.map((l) => { const x = [l.result, l.final]; delete l.result; delete l.final; return x; })); await read(env, [d]);
  d.rungs.forEach((r, i) => { r.by = me; r.legs.forEach((l, j) => { if (!l.result && was[i][j][0]) { [l.result, l.final] = was[i][j]; } }); });
  const id = hex(5), t = now(); await env.DB.batch([env.DB.prepare("INSERT INTO climbs (id, lead, link, data, made, changed) VALUES (?, ?, ?, ?, ?, ?)").bind(id, me, hex(8), JSON.stringify(d), t, t), env.DB.prepare("INSERT INTO mates (climb, user, state, made) VALUES (?, ?, 'in', ?)").bind(id, me, t), ...(d.rungs.length ? [played(env.DB, id, d.rungs.length - 1, me)] : [])]); return id;
}
// somebody has played step `n`, or hasn't after all
export const played = (db, id, n, me) => db.prepare("INSERT INTO plays (climb, n, user, made) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING").bind(id, n, me, now());
export const crew = (db, id, n) => all(db, "SELECT m.user, p.made played FROM mates m LEFT JOIN plays p ON p.climb = m.climb AND p.n = ?2 AND p.user = m.user WHERE m.climb = ?1 AND m.state = 'in'", id, n);
export const people = async (db, id) => (await one(db, "SELECT count(*) n FROM mates WHERE climb = ? AND state IN ('in', 'asked')", id)).n;
export const saying = (d) => { const f = far(d); return `${naira_(d.stake)} to ${naira_(goal(d))} in ${d.steps} ${d.steps === 1 ? "step" : "steps"}, now on step ${Math.min(d.steps, f.won + 1)}.`; };
export const put = (db, id, me, state) => run(db, "INSERT INTO mates (climb, user, state, made) VALUES (?, ?, ?, ?) ON CONFLICT (climb, user) DO UPDATE SET state = excluded.state, shut = 0", id, me, state, now());
export async function others(env, id, me, say) { for (const m of await members(env.DB, id)) if (m.user !== me) await tell(env, m.user, "people", { ref: `climb-${id}`, url: `/#/climb/${id}`, ...say }); }
// changed only if nobody else changed it in the meantime
export const change = async (db, r, d) => !!(await run(db, "UPDATE climbs SET data = ?, changed = ? WHERE id = ? AND data = ?", JSON.stringify(d), now(), r.id, r.data)).meta.changes;
export const FORGET = ["DELETE FROM plays WHERE user = ?1 OR climb IN (SELECT id FROM climbs WHERE lead = ?1)", "DELETE FROM mates WHERE user = ?1 OR climb IN (SELECT id FROM climbs WHERE lead = ?1)", "DELETE FROM climbs WHERE lead = ?1"];
export const OLD = ["DELETE FROM climbs WHERE changed < ?1 - 7776000000", "DELETE FROM mates WHERE climb NOT IN (SELECT id FROM climbs) OR ?1 < 0", "DELETE FROM plays WHERE climb NOT IN (SELECT id FROM climbs) OR ?1 < 0"];
