// CALL THE SCORE: five matches a day, everybody says how they end, and so does Nod. Points for how near you were, a table from Monday to Sunday.
// Nod's own score is only shown once you have said yours, or once it has kicked off: nobody can copy it.
import { names } from "../public/js/names.js";
import { file, tell } from "./alerts.js";
const DAY = 864e5, HOUR = 36e5, now = () => Date.now(), lagos = (t = now()) => new Date(t + HOUR).toISOString().slice(0, 10), one = (db, q, ...x) => db.prepare(q).bind(...x).first(), all = async (db, q, ...x) => (await db.prepare(q).bind(...x).all()).results, run = (db, q, ...x) => db.prepare(q).bind(...x).run();
// how far off still counts as near, where scores are big
const NEAR = { football: 0, hockey: 0, rugby: 5, gridiron: 4, basketball: 6 }, BIG = ["Champions League", "Premier League", "LaLiga", "Serie A", "Bundesliga", "Ligue 1", "Europa League", "FA Cup", "Carabao", "NBA", "NFL", "NHL", "Championship", "Eredivisie", "Primeira"];
export const TOP = 5;
// 2 for the right side (or the draw), 1 more for the right distance between them, 2 more for the score itself
export function points(sport, [h, a], [H, A]) { const n = NEAR[sport] ?? 0, d = h - a, D = H - A; if (Math.sign(d) !== Math.sign(D)) return 0; return 2 + (Math.abs(d - D) <= n ? 1 : 0) + (Math.abs(h - H) <= n && Math.abs(a - A) <= n ? 2 : 0); }
const two = (s) => /^\d+-\d+$/.test(s || "") && s.split("-").map(Number);

// the day's five: football first, the biggest first, and none that is about to begin. Chosen once, by whoever asks first
export function choose(b, t = now()) {
  const size = (p) => { const i = BIG.findIndex((x) => p.league.includes(x)); return (p.sport === "football" ? 0 : 100) + (i < 0 ? 50 : i); }, l = b.picks.filter((p) => p.sport in NEAR && two(p.score) && !p.final && Date.parse(p.kickoff) > t + 20 * 6e4).sort((x, y) => size(x) - size(y) || x.kickoff.localeCompare(y.kickoff));
  return l.slice(0, TOP).sort((x, y) => x.kickoff.localeCompare(y.kickoff)).map((p) => { const [home, away] = names(p); return { id: p.id, sport: p.sport, league: p.league, ko: p.kickoff, home, away, logo_h: p.logo_h, logo_a: p.logo_a, nod: two(p.score) }; });
}
export async function five(env, day = lagos()) {
  const r = await one(env.DB, "SELECT games FROM fives WHERE day = ?", day); if (r) return JSON.parse(r.games); if (day !== lagos()) return [];
  const b = await file(env, "board.json"); if (b?.day !== day || (b.made || "").slice(0, 10) < day) return []; const g = choose(b); if (g.length < 3) return [];
  await run(env.DB, "INSERT INTO fives (day, games) VALUES (?, ?) ON CONFLICT DO NOTHING", day, JSON.stringify(g)); return JSON.parse((await one(env.DB, "SELECT games FROM fives WHERE day = ?", day)).games);
}
const monday = (day) => { const d = new Date(`${day}T12:00Z`); return new Date(d - ((d.getUTCDay() + 6) % 7) * DAY).toISOString().slice(0, 10); };
export async function table(env, me, day = lagos()) {
  const from = monday(day), rows = await all(env.DB, "SELECT u.name, u.id, sum(c.pts) pts, count(c.pts) n, sum(c.pts = 5) exact FROM calls c JOIN users u ON u.id = c.user WHERE c.day >= ?1 AND c.pts IS NOT NULL AND (u.hidden = 0 OR u.id = ?2) GROUP BY u.id ORDER BY pts DESC, exact DESC, n ASC LIMIT 100", from, me ?? -1);
  const done = (await all(env.DB, "SELECT games FROM fives WHERE day >= ?", from)).flatMap((r) => JSON.parse(r.games)).filter((g) => g.final), nod = { name: "nod", pts: done.reduce((a, g) => a + points(g.sport, g.nod, g.final), 0), n: done.length, exact: done.filter((g) => points(g.sport, g.nod, g.final) === 5).length };
  return [...rows.map(({ id, ...r }) => ({ ...r, ...(id === me ? { me: 1 } : {}) })), ...(nod.n ? [nod] : [])].sort((a, b) => b.pts - a.pts || b.exact - a.exact || a.n - b.n);
}
export async function page(env, me) {
  const day = lagos(), t = now(), was = lagos(t - DAY), show = async (d) => {
    const g = await five(env, d), mine = me ? await all(env.DB, "SELECT game, h, a, pts FROM calls WHERE user = ? AND day = ?", me, d) : [], n = Object.fromEntries((await all(env.DB, "SELECT game, count(*) n FROM calls WHERE day = ? GROUP BY game", d)).map((r) => [r.game, r.n]));
    return g.map(({ nod, ...x }) => { const m = mine.find((c) => c.game === x.id), on = Date.parse(x.ko) <= t; return { ...x, n: n[x.id] || 0, ...(m ? { mine: [m.h, m.a], pts: m.pts } : {}), ...(m || on ? { nod, ...(x.final ? { nodPts: points(x.sport, nod, x.final) } : {}) } : {}) }; });
  };
  // the last day's five stay until the last of them has ended; only then are the new ones shown
  const last = await show(was), left = last.some((g) => !g.final && !g.off && t - Date.parse(g.ko) < 6 * HOUR); return { day, ...(left ? { hold: 1, games: last, before: [] } : { games: await show(day), before: last }), table: await table(env, me, day) };
}
export async function call(env, me, game, h, a) {
  const was = lagos(now() - DAY), old = (await five(env, was)).find((x) => x.id === game), g = old || (await five(env)).find((x) => x.id === game), n = [h, a].map((x) => Math.trunc(+x)); if (!g) return "That match isn't one of today's five"; if (Date.parse(g.ko) <= now()) return "It has kicked off"; if (n.some((x) => !(x >= 0 && x <= 250))) return "That's not a score"; if (n[0] === n[1] && !["football", "rugby"].includes(g.sport)) return "This one can't end level";
  await run(env.DB, "INSERT INTO calls (user, day, game, h, a, made) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (user, day, game) DO UPDATE SET h = excluded.h, a = excluded.a, made = excluded.made WHERE calls.pts IS NULL", me, old ? was : lagos(), game, ...n, now()); return "";
}
// how they ended, and the points for it
export async function settleCalls(env) {
  const t = now(); for (const day of [lagos(t), lagos(t - DAY), lagos(t - 2 * DAY)]) {
    const r = await one(env.DB, "SELECT games FROM fives WHERE day = ?", day); if (!r) continue; const g = JSON.parse(r.games), open = g.filter((x) => !x.final && !x.off && t - Date.parse(x.ko) > 100 * 6e4); if (!open.length) continue;
    const files = Object.fromEntries(await Promise.all([...new Set(open.map((x) => x.ko.slice(0, 10)))].map(async (d) => [d, await file(env, `claims/${d}.json`)]))); let n = 0;
    for (const x of open) { const f = files[x.ko.slice(0, 10)]?.[x.id], s = two(f?.final); if (s) { x.final = s; n++; } else if ((f && f.final == null) || t - Date.parse(x.ko) > 30 * HOUR) { x.off = 1; n++; } }
    if (!n) continue; const w = await run(env.DB, "UPDATE fives SET games = ? WHERE day = ? AND games = ?", JSON.stringify(g), day, r.games); if (!w.meta.changes) continue;
    for (const x of open.filter((y) => y.final)) { const c = await all(env.DB, "SELECT user, h, a FROM calls WHERE day = ? AND game = ? AND pts IS NULL", day, x.id); for (let i = 0; i < c.length; i += 80) await env.DB.batch(c.slice(i, i + 80).map((y) => env.DB.prepare("UPDATE calls SET pts = ? WHERE user = ? AND day = ? AND game = ?").bind(points(x.sport, [y.h, y.a], x.final), y.user, day, x.id))); }
    if (g.every((x) => x.final || x.off)) {                         // the day is done: said once to everybody who took part
      const nod = g.filter((x) => x.final).reduce((a, x) => a + points(x.sport, x.nod, x.final), 0); for (const u of await all(env.DB, "SELECT user, sum(pts) pts, count(*) n FROM calls WHERE day = ? AND pts IS NOT NULL GROUP BY user", day)) await tell(env, u.user, "people", { ref: `calls-${day}`, title: u.pts > nod ? `You beat Nod, ${u.pts} to ${nod}` : u.pts === nod ? `You and Nod: ${nod} all` : `Nod got you, ${nod} to ${u.pts}`, body: u.pts > nod ? "Go and tell somebody. Then call tomorrow's." : "Five new scores to call. Get it back.", url: "/#/calls" });
    }
  }
}
export const FORGET = ["DELETE FROM calls WHERE user = ?1"], OLD = ["DELETE FROM calls WHERE made < ?1 - 5184000000", "DELETE FROM fives WHERE day < date((?1 - 5184000000) / 1000, 'unixepoch')"];
