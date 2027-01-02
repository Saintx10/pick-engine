// LIVE, from the brain to the phones. The brain watches the matches on GitHub (brain/live.py) and keeps one file up to date; here it is fetched every two minutes while matches
// are on, kept where the app can read it (GET /live.json), and a new pick is told to whoever wants to hear it. The brain is started a quarter of an hour before the first match.
import { mark, setMark } from "./desk.js"; import { noted } from "./alerts.js";
const MIN = 6e4, REPO = "Saintx10/pick-engine", run = (db, q, ...x) => db.prepare(q).bind(...x).run(); export const A_DAY = 4;
const football = (b) => (b?.picks || []).filter((p) => (p.sport || "football") === "football");
// is there, or will there soon be, something to watch?
export const on = (b, t, early = 20) => football(b).some((p) => { const s = (t - Date.parse(p.kickoff)) / MIN; return !p.final && s > -early && s < 150; });
export async function start_(env, b, start, t) { if (!on(b, t)) return false; const was = await mark(env.DB, "live"); if (was && t - Date.parse(was.at || 0) < 5 * MIN) return false; await start("live.yml"); return true; }
export async function carry(env, b, t, get = fetch) {
  const was = await mark(env.DB, "live"); if (!on(b, t, 0) && !was?.on?.length && !was?.picks?.some((p) => p.open || !p.result)) return 0;
  const r = await get(`https://api.github.com/repos/${REPO}/contents/live.json?ref=live`, { headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github.raw+json", "User-Agent": "pick-engine-alarm" } }); if (!r.ok) return 0;
  const x = await r.json().catch(() => null); if (!x?.day || !Array.isArray(x.picks) || x.at === was?.at) return 0; if (t - Date.parse(x.at) > 12 * MIN) { x.on = []; for (const p of x.picks) p.open = false; }      // the watcher fell asleep: nothing of it is offered as new
  await setMark(env.DB, "live", x); return speak(env, x, t);
}
// a pick that is open now: told once, never at night, a few a day
export async function speak(env, x, t) {
  const h = new Date(t + 36e5).getUTCHours(); if (h < 8 || h >= 22) return 0; const told = await mark(env.DB, "livetold"), had = told?.day === x.day ? told.ids : []; let n = 0;
  for (const p of x.picks) {
    if (!p.open || had.includes(p.id) || had.length >= A_DAY || t - Date.parse(p.made) > 8 * MIN) continue; had.push(p.id); await setMark(env.DB, "livetold", { day: x.day, ids: had });
    const id = `live-${x.day}-${p.id}`, say = { i: id, title: `Live, ${p.min}': ${p.say}`, body: `${p.match ? `${p.match}. ` : ""}${p.odds.toFixed(2)} now, good down to ${p.take.toFixed(2)}. ${p.why}`.slice(0, 220), url: "/#/live", tag: "live" };
    const r = await run(env.DB, "INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE instr(',' || s.prefs || ',', ',live,') > 0", JSON.stringify(say), t); await noted(env, id, say, r.meta.changes, t).run(); n++;
  }
  return n;
}
