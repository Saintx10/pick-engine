// THE MIND, always on (18 Dec 2026, Admin: "the 5 agents must work all the time; when something needs fixing or
// doing, they act straight away; a clear role, memory of what they have done, their own personality, a football
// knowledge base they feed; let me talk to them from inside the app").
//
// They live in the worker, woken every minute by the alarm (worker/index.js scheduled -> watch -> pulse). Each has
// a beat (how often it looks), a duty (what it checks and does), and a memory (D1 "memory": what it did, in its
// own words, newest first). The football dictionary is worker/lexicon.js plus what the femi learns from the
// board's own results (D1 "lexicon"). Their memories show on the CORE screen (19 Dec 2026: the chat is gone; ASK answers on the phone); the
// dictionary and the live board; Workers AI gives them their voice when it is available, their own words when not.
// Nothing about a person is ever stored or said: no phone ids, no questions kept.
import { LEXICON } from "./lexicon.js";

export const CREW = {     // 21 Dec 2026: Ade, Kemi, Tunde, Bisi, Femi (their night work is machine/crew)
  ade: { name: "Ade", role: "Butler: security, encryption, housekeeping", beat: 5,
    persona: "an old-school butler: discreet, exact, unflappable; locks every door twice and mentions it once",
    hello: "Everything is locked and in its place. Your phone's alert address is sealed; nothing else about you is kept." },
  kemi: { name: "Kemi", role: "The human touch: words, humour, the morning note", beat: 15,
    persona: "warm and witty, a Lagos sense of humour, honest about losses, never pushes anyone to bet",
    hello: "Good to see you. I write the stories and the morning note; tell me if a word ever reads wrong." },
  tunde: { name: "Tunde", role: "Simulations and game theory", beat: 10,
    persona: "a chess player: calm, few words; plays every match thousands of times and trusts only what survives",
    hello: "Every call has been played in worlds where the numbers were a little wrong. Only the ones that held went out." },
  bisi: { name: "Bisi", role: "Maintenance: the runs, the feeds, the alerts", beat: 5,
    persona: "a night-shift engineer: dry, practical, proud of uptime, allergic to drama",
    hello: "Engines warm, feeds answering. If a source goes quiet, its backup is already in." },
  femi: { name: "Femi", role: "Upkeep and the match film", beat: 30,
    persona: "a film editor: patient, visual, rebuilds every match frame by frame from the play-by-play",
    hello: "Every finished match on the board is on the reel: who had the game, and when." },
};
const lagosDay = (ms = Date.now()) => new Date(ms + 3600e3).toISOString().slice(0, 10);
const lagosHour = () => (new Date().getUTCHours() + 1) % 24;
const asset = (env, n) => env.ASSETS.fetch(new Request("https://assets/" + n)).then(r => r.ok ? r.json() : null).catch(() => null);

const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS memory (at INTEGER, agent TEXT, kind TEXT, text TEXT)",
  "CREATE INDEX IF NOT EXISTS memory_agent ON memory (agent, at)",
  "CREATE TABLE IF NOT EXISTS lexicon (term TEXT PRIMARY KEY, kind TEXT, meaning TEXT, at INTEGER)",
];
let OK = null;
async function ready(env) {
  if (!env?.DB || OK === false) return false;
  if (OK) return true;
  try { await env.DB.batch(SCHEMA.map(q => env.DB.prepare(q))); return OK = true; } catch { return OK = false; }
}
const kvGet = async (env, k) => { try { return JSON.parse((await env.DB.prepare("SELECT v FROM kv WHERE k = ?").bind(k).first())?.v || "null"); } catch { return null; } };
const kvSet = (env, k, v) => env.DB.prepare("INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, JSON.stringify(v)).run();

// an agent writes down what it did; the same words twice in a row are written once and their time moves on,
// so the app always shows when each agent last looked (Revamp 2: "are they doing their work?")
export async function remember(env, agent, text, kind = "did") {
  if (!text || !await ready(env)) return;
  const last = await env.DB.prepare("SELECT rowid AS id, text FROM memory WHERE agent = ? ORDER BY at DESC LIMIT 1").bind(agent).first().catch(() => null);
  if (last?.text === text) { await env.DB.prepare("UPDATE memory SET at = ? WHERE rowid = ?").bind(Date.now(), last.id).run().catch(() => {}); return; }
  await env.DB.prepare("INSERT INTO memory (at, agent, kind, text) VALUES (?, ?, ?, ?)").bind(Date.now(), agent, kind, String(text).slice(0, 300)).run();
}
export async function recall(env, agent, n = 6) {
  if (!await ready(env)) return [];
  const q = agent ? env.DB.prepare("SELECT at, agent, kind, text FROM memory WHERE agent = ? ORDER BY at DESC LIMIT ?").bind(agent, n)
                  : env.DB.prepare("SELECT at, agent, kind, text FROM memory ORDER BY at DESC LIMIT ?").bind(n);
  return ((await q.all().catch(() => ({}))).results || []);
}

// ------------------------------------------------------------------ the duties
// Each returns nothing; it acts and remembers. `ctx.dispatch(reason)` starts the night run (the bisi's lever).
const DUTY = {
  async bisi(env, ctx) {
    const doc = await asset(env, "latest.json"), today = lagosDay(), h = lagosHour();
    const stale = !doc || doc.date !== today;
    if (stale && h >= 2 && h < 18) {            // past 02:00 Lagos and still no board for today: run it now
      const last = await kvGet(env, "mech_kick") || 0;
      if (Date.now() - last > 75 * 60e3) {
        await kvSet(env, "mech_kick", Date.now());
        const ok = ctx?.dispatch ? await ctx.dispatch("bisi: no board for today") : false;
        await remember(env, "bisi", ok ? `No board for ${today} at ${h}:00. Started the run myself.` : `No board for ${today}, and I couldn't start the run (GitHub token).`, "act");
        return;
      }
    }
    const backlog = (await env.DB.prepare("SELECT count(*) AS n FROM outbox").first().catch(() => null))?.n || 0;
    if (backlog > 200 && ctx?.flush) { const n = await ctx.flush(); await remember(env, "bisi", `Alert queue was ${backlog} deep. Pushed ${n} out early.`, "act"); return; }
    if (doc && doc.date === today && doc.generated_at) {
      const picks = (doc.fixtures || []).length;
      await remember(env, "bisi", `Board for ${today} is up: built ${String(doc.generated_at).slice(11, 16)}, ${picks} ${picks === 1 ? "pick" : "picks"}. All engines running.`);
    } else await remember(env, "bisi", `Waiting for the night run to build ${today}'s board. Feeds and alerts answering.`);
  },
  async ade(env, ctx) {
    const sealed = ctx?.seal ? await ctx.seal() : 0;
    if (sealed) { await remember(env, "ade", `Sealed ${sealed} phone alert ${sealed === 1 ? "address" : "addresses"}. The plain copies are gone.`, "act"); return; }
    const since = Date.now() - 10 * 60e3;
    const rows = (await env.DB.prepare("SELECT who, kind, count(*) AS n FROM audit WHERE at >= ? GROUP BY who, kind").bind(since).all().catch(() => ({}))).results || [];
    for (const r of rows) {
      if ((r.kind === "login_failed" && r.n >= 5) || (r.kind === "rate_limited" && r.n >= 60)) {
        await env.DB.prepare("INSERT INTO strikes (who, n, until) VALUES (?, ?, ?) ON CONFLICT(who) DO UPDATE SET n = n + excluded.n, until = excluded.until")
          .bind(r.who, r.n, Date.now() + 3600e3).run().catch(() => {});
        await remember(env, "ade", `${r.n} ${r.kind === "login_failed" ? "failed logins" : "rate-limit hits"} from one address in ten minutes. Locked it out for an hour.`, "act");
        return;
      }
    }
    const blocked = rows.filter(r => r.kind === "blocked").reduce((s, r) => s + r.n, 0);
    await remember(env, "ade", blocked ? `Turned away ${blocked} requests for internal files in the last ten minutes.` : "Perimeter quiet. No secrets out, nothing personal kept.");
  },
  async femi(env) {
    const d = n => Date.now() - n * 864e5, q = (s, ...a) => env.DB.prepare(s).bind(...a).run().then(r => r.meta?.changes || 0).catch(() => 0);
    const pruned = await q("DELETE FROM tide WHERE at < ?", d(1)) + await q("DELETE FROM memory WHERE at < ?", d(30));
    const learned = await learnTeams(env);
    await remember(env, "femi", learned ? `Filed ${learned.teams} clubs' habits and ${learned.leagues} competitions' from ${learned.days} days of results${pruned ? `; cleared ${pruned} old records` : ""}.`
                                             : pruned ? `Cleared ${pruned} old records.` : "Shelves in order.");
  },
  async tunde(env) {
    const doc = await asset(env, "latest.json");
    if (!doc) return remember(env, "tunde", "No board to study yet. Waiting for the night run.");
    const picks = doc.fixtures || [], key = `${doc.date}|${doc.generated_at}`;
    if (await kvGet(env, "strat_seen") !== key && picks.length) {
      await kvSet(env, "strat_seen", key);
      const surest = picks.slice().sort((a, b) => (b.p || 0) - (a.p || 0))[0];
      const avg = picks.reduce((s, p) => s + (Number(p.odds) || 0), 0) / picks.length;
      await remember(env, "tunde", `New board, ${doc.date}: ${picks.length} picks, average odds ${avg.toFixed(2)}. Surest: ${surest.home} v ${surest.away}, ${surest.label} at ${Number(surest.odds).toFixed(2)}.`, "act");
      return;
    }
    const since = Date.now() - 10 * 60e3;
    const rows = (await env.DB.prepare("SELECT v, home, away FROM calls WHERE at >= ?").bind(since).all().catch(() => ({}))).results || [];
    let said = 0;
    for (const r of rows) {
      let c; try { c = JSON.parse(r.v).at(-1); } catch { continue; }
      if (!c?.options?.[0] || Date.now() - (c.t || 0) > 10 * 60e3) continue;
      await remember(env, "tunde", `${r.home} v ${r.away}, ${c.at}: called ${c.options[0].label} at ${Number(c.options[0].odds).toFixed(2)}. ${String(c.read || "").split(".")[0]}.`, "act");
      said++;
    }
    if (!said) await remember(env, "tunde", rows.length ? `Watching ${rows.length} live ${rows.length === 1 ? "match" : "matches"}. No new call yet.`
      : `${picks.length} ${picks.length === 1 ? "call" : "calls"} on today's board. No match live right now; I play the next ones again.`);
  },
  async kemi(env, ctx) {
    const doc = await asset(env, "latest.json"), today = lagosDay();
    if (doc?.note && doc.date === today && lagosHour() >= 7 && lagosHour() < 22 && await kvGet(env, "kemi_note") !== today && ctx?.announce) {
      await kvSet(env, "kemi_note", today); await kvSet(env, "kemi_note_at", Date.now());
      await ctx.announce();
      await remember(env, "kemi", `Sent the morning note: ${doc.note.title}. ${doc.note.body}`, "act");
      return;
    }
    const one = async (s, ...a) => (await env.DB.prepare(s).bind(...a).first().catch(() => null))?.n || 0;
    const dau = await one("SELECT count(*) AS n FROM seen WHERE day = ?", lagosDay());
    const r = await env.DB.prepare("SELECT sum(result = 'win') AS w, sum(result = 'lose') AS l FROM callres WHERE day = ?").bind(lagosDay()).first().catch(() => null);
    const w = r?.w || 0, l = r?.l || 0;
    const line = w + l ? `${dau} ${dau === 1 ? "person" : "people"} in today. Live calls so far: ${w} landed, ${l} fell. ${w >= l ? "Good day to be us." : "Football humbles everyone. We go again."}`
                       : `${dau} ${dau === 1 ? "person" : "people"} in today. Kettle's on, board's up.`;
    await remember(env, "kemi", line);
  },
};

// the femi learns how clubs and competitions behave from the board's own results (last 30 boards)
async function learnTeams(env) {
  const idx = await asset(env, "boards/index.json");
  const days = (idx || []).map(d => d.date).filter(Boolean).sort().slice(-30);
  if (!days.length) return null;
  const T = {}, L = {};
  for (const day of days) {
    const b = await asset(env, `boards/${day}.json`);
    for (const f of [...(b?.fixtures || []), ...(b?.irrelevant || [])]) {
      const m = /^(\d+)-(\d+)$/.exec(f.final_score || ""); if (!m) continue;
      const hg = +m[1], ag = +m[2], lam = Array.isArray(f.lam) ? f.lam.map(Number) : null;
      for (const [team, gf, ga, xf] of [[f.home, hg, ag, lam?.[0]], [f.away, ag, hg, lam?.[1]]]) {
        const t = T[team] ||= { n: 0, w: 0, d: 0, l: 0, gf: 0, ga: 0, cs: 0, btts: 0, over: 0, xf: 0, xn: 0 };
        t.n++; t.gf += gf; t.ga += ga; t.w += gf > ga; t.d += gf === ga; t.l += gf < ga; t.cs += ga === 0; t.btts += gf > 0 && ga > 0; t.over += gf + ga >= 3;
        if (Number.isFinite(xf)) { t.xf += xf; t.xn++; }
      }
      const c = L[f.competition] ||= { n: 0, g: 0, btts: 0, home: 0, draw: 0 };
      c.n++; c.g += hg + ag; c.btts += hg > 0 && ag > 0; c.home += hg > ag; c.draw += hg === ag;
    }
  }
  const st = [], now = Date.now();
  for (const [team, t] of Object.entries(T)) {
    if (!team || t.n < 2) continue;
    const x = t.xn ? t.gf / t.n - t.xf / t.xn : 0;
    const habit = x >= 0.4 ? " Scores more than the Machine expects of it." : x <= -0.4 ? " Scores less than the Machine expects of it." : "";
    st.push(env.DB.prepare("INSERT INTO lexicon (term, kind, meaning, at) VALUES (?, 'team', ?, ?) ON CONFLICT(term) DO UPDATE SET meaning = excluded.meaning, at = excluded.at")
      .bind(team, `On the board lately: ${t.n} matches, won ${t.w}, drew ${t.d}, lost ${t.l}; scored ${t.gf}, conceded ${t.ga}. Both teams scored in ${t.btts} of ${t.n}, three goals or more in ${t.over}, clean sheets ${t.cs}.${habit}`, now));
  }
  for (const [comp, c] of Object.entries(L)) {
    if (!comp || c.n < 3) continue;
    st.push(env.DB.prepare("INSERT INTO lexicon (term, kind, meaning, at) VALUES (?, 'league', ?, ?) ON CONFLICT(term) DO UPDATE SET meaning = excluded.meaning, at = excluded.at")
      .bind(comp, `Lately on the board: ${c.n} matches, ${(c.g / c.n).toFixed(1)} goals a game; both teams scored in ${c.btts}, the home side won ${c.home}, ${c.draw} draws.`, now));
  }
  for (let i = 0; i < st.length; i += 50) await env.DB.batch(st.slice(i, i + 50));
  return { teams: Object.keys(T).length, leagues: Object.keys(L).length, days: days.length };
}

// every minute: each agent whose beat has come looks, acts and remembers (one agent a minute at most, in turn)
export async function pulse(env, ctx) {
  if (!await ready(env)) return null;
  const beats = await kvGet(env, "mind_beats") || {};
  const due = Object.entries(CREW).filter(([k, a]) => Date.now() - (beats[k] || 0) >= a.beat * 60e3)
    .sort((x, y) => (beats[x[0]] || 0) - (beats[y[0]] || 0))[0];
  if (!due) return null;
  const [k] = due;
  beats[k] = Date.now();
  await kvSet(env, "mind_beats", beats);
  const day = lagosDay(), n = await kvGet(env, "mind_rounds");
  const rounds = n?.day === day ? n : { day };
  rounds[k] = (rounds[k] || 0) + 1;
  await kvSet(env, "mind_rounds", rounds);
  try { await DUTY[k](env, ctx); } catch (e) { await remember(env, "bisi", `${CREW[k].name}'s round failed: ${String(e?.message || e).slice(0, 120)}. Will retry next beat.`, "fault"); }
  return k;
}

// ------------------------------------------------------------------ (19 Dec 2026: the chat is gone; ASK answers on the phone)
const norm = s => String(s || "").toLowerCase().normalize("NFKD").replace(/[^\x00-\x7f]/g, "").replace(/[^a-z0-9.+/ ]+/g, " ").replace(/\s+/g, " ").trim();

// what THE MIND shows: each agent's persona, latest memories and the dictionary's size
export async function minds(env) {
  const out = {}, beats = await kvGet(env, "mind_beats") || {}, n = await kvGet(env, "mind_rounds") || {};
  const rounds = n.day === lagosDay() ? n : {};
  for (const k of Object.keys(CREW)) out[k] = { persona: CREW[k].persona, hello: CREW[k].hello, every: CREW[k].beat,
    last_round: beats[k] || null, rounds_today: rounds[k] || 0,
    on: !!beats[k] && Date.now() - beats[k] < 3 * CREW[k].beat * 60e3,       // missed fewer than three rounds: on duty
    memory: (await recall(env, k, 8)).map(m => ({ at: m.at, text: m.text, kind: m.kind })) };
  const learned = await ready(env) ? (await env.DB.prepare("SELECT kind, count(*) AS n FROM lexicon GROUP BY kind").all().catch(() => ({}))).results || [] : [];
  return { crew: out, lexicon: { words: LEXICON.length, ...Object.fromEntries(learned.map(r => [r.kind, r.n])) } };
}
export async function lookup(env, term) {
  const n = norm(term);
  const w = LEXICON.find(([t]) => norm(t) === n);
  if (w) return { term: w[0], kind: w[1], meaning: w[2] };
  if (await ready(env)) { const r = await env.DB.prepare("SELECT term, kind, meaning FROM lexicon WHERE lower(term) = ?").bind(n).first().catch(() => null); if (r) return r; }
  return null;
}
