// THE MIND, always on (18 Dec 2026, Admin: "the 5 agents must work all the time; when something needs fixing or
// doing, they act straight away; a clear role, memory of what they have done, their own personality, a football
// knowledge base they feed; let me talk to them from inside the app").
//
// They live in the worker, woken every minute by the alarm (worker/index.js scheduled -> watch -> pulse). Each has
// a beat (how often it looks), a duty (what it checks and does), and a memory (D1 "memory": what it did, in its
// own words, newest first). The football dictionary is worker/lexicon.js plus what the archivist learns from the
// board's own results (D1 "lexicon"). Anyone can talk to them (/api/ask): they answer from their memory, the
// dictionary and the live board; Workers AI gives them their voice when it is available, their own words when not.
// Nothing about a person is ever stored or said: no phone ids, no questions kept.
import { LEXICON } from "./lexicon.js";

export const CREW = {
  mechanic: { name: "Mechanic", role: "Keeps the Machine running", beat: 5,
    persona: "a night-shift engineer: dry, practical, short sentences, proud of uptime, mildly allergic to drama",
    hello: "Engines are warm. Ask me what's running, what broke, or when the next run starts." },
  archivist: { name: "Archivist", role: "Keeps the records and the football dictionary", beat: 30,
    persona: "a meticulous librarian of football: precise, loves the exact word, a little old-fashioned, quietly funny",
    hello: "Every result, every word. Ask me what a term means or how a team has been behaving." },
  strategist: { name: "Strategist", role: "Reads the board and the live games", beat: 10,
    persona: "a chess player: calm, decisive, few words, no hedging; states the pick and the odds and stops",
    hello: "The board is set. Ask me tonight's picks, a team's match, or where a live game is heading." },
  envoy: { name: "Envoy", role: "Speaks for Blackbox to the people using it", beat: 15,
    persona: "warm and witty, a Lagos sense of humour, encouraging but honest, never pushy about betting",
    hello: "Welcome in. Ask me anything about Blackbox, or just how today is going." },
  sentinel: { name: "Sentinel", role: "Guards security and privacy", beat: 5,
    persona: "terse and watchful; speaks in clipped lines; never reveals a secret, a key or anything about a person",
    hello: "Perimeter quiet. Ask me what Blackbox keeps about you. The answer is: almost nothing." },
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

// an agent writes down what it did; the same words twice in a row are written once
export async function remember(env, agent, text, kind = "did") {
  if (!text || !await ready(env)) return;
  const last = await env.DB.prepare("SELECT text FROM memory WHERE agent = ? ORDER BY at DESC LIMIT 1").bind(agent).first().catch(() => null);
  if (last?.text === text) return;
  await env.DB.prepare("INSERT INTO memory (at, agent, kind, text) VALUES (?, ?, ?, ?)").bind(Date.now(), agent, kind, String(text).slice(0, 300)).run();
}
export async function recall(env, agent, n = 6) {
  if (!await ready(env)) return [];
  const q = agent ? env.DB.prepare("SELECT at, agent, kind, text FROM memory WHERE agent = ? ORDER BY at DESC LIMIT ?").bind(agent, n)
                  : env.DB.prepare("SELECT at, agent, kind, text FROM memory ORDER BY at DESC LIMIT ?").bind(n);
  return ((await q.all().catch(() => ({}))).results || []);
}

// ------------------------------------------------------------------ the duties
// Each returns nothing; it acts and remembers. `ctx.dispatch(reason)` starts the night run (the mechanic's lever).
const DUTY = {
  async mechanic(env, ctx) {
    const doc = await asset(env, "latest.json"), today = lagosDay(), h = lagosHour();
    const stale = !doc || doc.date !== today;
    if (stale && h >= 2 && h < 18) {            // past 02:00 Lagos and still no board for today: run it now
      const last = await kvGet(env, "mech_kick") || 0;
      if (Date.now() - last > 75 * 60e3) {
        await kvSet(env, "mech_kick", Date.now());
        const ok = ctx?.dispatch ? await ctx.dispatch("mechanic: no board for today") : false;
        await remember(env, "mechanic", ok ? `No board for ${today} at ${h}:00. Started the run myself.` : `No board for ${today}, and I couldn't start the run (GitHub token).`, "act");
        return;
      }
    }
    const backlog = (await env.DB.prepare("SELECT count(*) AS n FROM outbox").first().catch(() => null))?.n || 0;
    if (backlog > 200 && ctx?.flush) { const n = await ctx.flush(); await remember(env, "mechanic", `Alert queue was ${backlog} deep. Pushed ${n} out early.`, "act"); return; }
    if (doc && doc.date === today && doc.generated_at) {
      const picks = (doc.fixtures || []).length;
      await remember(env, "mechanic", `Board for ${today} is up: built ${String(doc.generated_at).slice(11, 16)}, ${picks} ${picks === 1 ? "pick" : "picks"}. All engines running.`);
    }
  },
  async sentinel(env) {
    const since = Date.now() - 10 * 60e3;
    const rows = (await env.DB.prepare("SELECT who, kind, count(*) AS n FROM audit WHERE at >= ? GROUP BY who, kind").bind(since).all().catch(() => ({}))).results || [];
    for (const r of rows) {
      if ((r.kind === "login_failed" && r.n >= 5) || (r.kind === "rate_limited" && r.n >= 60)) {
        await env.DB.prepare("INSERT INTO strikes (who, n, until) VALUES (?, ?, ?) ON CONFLICT(who) DO UPDATE SET n = n + excluded.n, until = excluded.until")
          .bind(r.who, r.n, Date.now() + 3600e3).run().catch(() => {});
        await remember(env, "sentinel", `${r.n} ${r.kind === "login_failed" ? "failed logins" : "rate-limit hits"} from one address in ten minutes. Locked it out for an hour.`, "act");
        return;
      }
    }
    const blocked = rows.filter(r => r.kind === "blocked").reduce((s, r) => s + r.n, 0);
    await remember(env, "sentinel", blocked ? `Turned away ${blocked} requests for internal files in the last ten minutes.` : "Perimeter quiet. No secrets out, nothing personal kept.");
  },
  async archivist(env) {
    const d = n => Date.now() - n * 864e5, q = (s, ...a) => env.DB.prepare(s).bind(...a).run().then(r => r.meta?.changes || 0).catch(() => 0);
    const pruned = await q("DELETE FROM tide WHERE at < ?", d(1)) + await q("DELETE FROM memory WHERE at < ?", d(30));
    const learned = await learnTeams(env);
    await remember(env, "archivist", learned ? `Filed ${learned.teams} clubs' habits and ${learned.leagues} competitions' from ${learned.days} days of results${pruned ? `; cleared ${pruned} old records` : ""}.`
                                             : pruned ? `Cleared ${pruned} old records.` : "Shelves in order.");
  },
  async strategist(env) {
    const doc = await asset(env, "latest.json");
    if (!doc) return;
    const picks = doc.fixtures || [], key = `${doc.date}|${doc.generated_at}`;
    if (await kvGet(env, "strat_seen") !== key && picks.length) {
      await kvSet(env, "strat_seen", key);
      const surest = picks.slice().sort((a, b) => (b.p || 0) - (a.p || 0))[0];
      const avg = picks.reduce((s, p) => s + (Number(p.odds) || 0), 0) / picks.length;
      await remember(env, "strategist", `New board, ${doc.date}: ${picks.length} picks, average odds ${avg.toFixed(2)}. Surest: ${surest.home} v ${surest.away}, ${surest.label} at ${Number(surest.odds).toFixed(2)}.`, "act");
      return;
    }
    const since = Date.now() - 10 * 60e3;
    const rows = (await env.DB.prepare("SELECT v, home, away FROM calls WHERE at >= ?").bind(since).all().catch(() => ({}))).results || [];
    for (const r of rows) {
      const c = JSON.parse(r.v).at(-1); if (!c?.options?.[0] || Date.now() - (c.t || 0) > 10 * 60e3) continue;
      await remember(env, "strategist", `${r.home} v ${r.away}, ${c.at}: called ${c.options[0].label} at ${Number(c.options[0].odds).toFixed(2)}. ${String(c.read || "").split(".")[0]}.`, "act");
    }
  },
  async envoy(env) {
    const one = async (s, ...a) => (await env.DB.prepare(s).bind(...a).first().catch(() => null))?.n || 0;
    const dau = await one("SELECT count(*) AS n FROM seen WHERE day = ?", lagosDay());
    const r = await env.DB.prepare("SELECT sum(result = 'win') AS w, sum(result = 'lose') AS l FROM callres WHERE day = ?").bind(lagosDay()).first().catch(() => null);
    const w = r?.w || 0, l = r?.l || 0;
    const line = w + l ? `${dau} ${dau === 1 ? "person" : "people"} in today. Live calls so far: ${w} landed, ${l} fell. ${w >= l ? "Good day to be us." : "Football humbles everyone. We go again."}`
                       : `${dau} ${dau === 1 ? "person" : "people"} in today. Kettle's on, board's up.`;
    await remember(env, "envoy", line);
  },
};

// the archivist learns how clubs and competitions behave from the board's own results (last 30 boards)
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
  try { await DUTY[k](env, ctx); } catch (e) { await remember(env, "mechanic", `${CREW[k].name}'s round failed: ${String(e?.message || e).slice(0, 120)}. Will retry next beat.`, "fault"); }
  return k;
}

// ------------------------------------------------------------------ talking to them
const PRIVACY = "No account, no name, no email. Your slips, plan and history live on your phone only. Blackbox counts visits " +
  "with a random number your phone makes, keeps no questions you ask here, and never sells or shares anything.";
const norm = s => String(s || "").toLowerCase().normalize("NFKD").replace(/[^\x00-\x7f]/g, "").replace(/[^a-z0-9.+/ ]+/g, " ").replace(/\s+/g, " ").trim();
const TOPIC = [
  ["sentinel", /\b(privacy|private|data|track|secure|security|hack|safe|personal|password|account|delete)\b/],
  ["mechanic", /\b(broken|bug|error|down|slow|crash|loading|update|version|run|running|working|alert|notification|push|install)\b/],
  ["archivist", /\b(mean|means|meaning|what is|whats|define|definition|term|word|stand for|explain)\b/],
  ["strategist", /\b(pick|picks|odds|tip|bet|board|tonight|today|surest|play|live|call|plan|slip|score|win|vs|v)\b/],
];
function route(q) { const n = norm(q); return (TOPIC.find(([, rx]) => rx.test(n)) || ["envoy"])[0]; }
async function facts(env, q) {
  const n = norm(q), out = { words: [], teams: [], picks: [], live: [] };
  for (const [term, kind, meaning] of LEXICON) {
    const t = norm(term);
    if (t.length >= 2 && new RegExp(`(^|[^a-z0-9])${t.replace(/[.+/]/g, m => "\\" + m)}([^a-z0-9]|$)`).test(n)) out.words.push({ term, kind, meaning });
  }
  out.words = out.words.sort((a, b) => b.term.length - a.term.length).slice(0, 3);
  const define = /\b(mean|means|meaning|what is|whats|what are|define|stand for|explain|how does|how do)\b/.test(n);
  const doc = await asset(env, "latest.json");
  const all = [...(doc?.fixtures || []), ...(doc?.irrelevant || [])];
  const hit = name => { const w = norm(name).split(" ").filter(x => x.length >= 4); return w.length && w.some(x => n.includes(x)); };
  for (const f of all) if (hit(f.home) || hit(f.away)) {
    out.picks.push({ match: `${f.home} v ${f.away}`, kickoff: f.kickoff, pick: f.label || null, odds: f.odds ? Number(f.odds).toFixed(2) : null,
      score: f.predicted || null, result: f.result || null, final: f.final_score || null });
    for (const t of [f.home, f.away]) if (hit(t)) {
      const r = await env.DB.prepare("SELECT meaning FROM lexicon WHERE term = ?").bind(t).first().catch(() => null);
      if (r) out.teams.push({ team: t, habits: r.meaning });
    }
  }
  if (!out.picks.length) {
    const r = (await env.DB.prepare("SELECT term, kind, meaning FROM lexicon").all().catch(() => ({}))).results || [];
    for (const x of r) if (hit(x.term)) out.teams.push({ team: x.term, habits: x.meaning });
    out.teams = out.teams.slice(0, 2);
  }
  if (/\b(tonight|today|picks|board|surest|best|banker)\b/.test(n) && doc?.fixtures?.length) {
    const fx = doc.fixtures.slice().sort((a, b) => (b.p || 0) - (a.p || 0));
    out.board = { date: doc.date, count: fx.length, surest: fx.slice(0, 3).map(f => `${f.home} v ${f.away}: ${f.label} at ${Number(f.odds).toFixed(2)}`) };
  }
  if (!define && (out.picks.length || out.board || out.teams.length)) out.words = [];
  if (/\b(live|now|playing|tide)\b/.test(n)) {
    const rows = (await env.DB.prepare("SELECT v, home, away FROM calls WHERE at >= ? ORDER BY at DESC LIMIT 3").bind(Date.now() - 3 * 3600e3).all().catch(() => ({}))).results || [];
    out.live = rows.map(r => { const c = JSON.parse(r.v).at(-1); return c?.options?.[0] ? `${r.home} v ${r.away} ${c.at}: ${c.options[0].label} at ${Number(c.options[0].odds).toFixed(2)}. ${c.read}` : null; }).filter(Boolean);
  }
  return out;
}
function plain(agent, F, mem) {
  const a = CREW[agent], L = [];
  if (F.words.length) L.push(...F.words.map(w => `${w.term}: ${w.meaning}`));
  if (F.picks.length) L.push(...F.picks.slice(0, 2).map(p => p.result ? `${p.match} finished ${p.final || ""}: the pick was ${p.pick}, it ${p.result === "win" ? "landed" : p.result === "lose" ? "fell" : "was void"}.`
    : p.pick ? `${p.match}: ${p.pick}, odds ${p.odds}. Play it.` : `${p.match}: no pick on this one; I read it ${p.score || "close"}.`));
  if (F.teams.length) L.push(...F.teams.slice(0, 2).map(t => `${t.team}. ${t.habits}`));
  if (F.board) L.push(`${F.board.count} picks on the board. Surest: ${F.board.surest.join("; ")}.`);
  if (F.live.length) L.push(F.live[0]);
  if (F.privacy && !L.length) L.push(F.privacy);
  if (!L.length) L.push(mem[0] ? `Latest from me: ${mem[0].text}` : a.hello);
  return L.join("\n");
}
// the models that can give an agent its own voice, first that answers wins (Workers AI)
const VOICES = ["@cf/meta/llama-3.1-8b-instruct", "@cf/meta/llama-3.1-8b-instruct-fast", "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/mistral/mistral-7b-instruct-v0.2"];
export async function ask(env, body) {
  const q = String(body?.q || "").slice(0, 400).trim();
  if (!q) return { error: "empty" };
  const F = await facts(env, q), n = norm(q);
  // who answers: the one asked; else whoever the question is really about
  const agent = CREW[body?.to] ? body.to
    : (F.picks.length || F.board || F.live.length) && /\b(pick|picks|odds|tip|bet|tonight|today|play|surest|best|call|live|now)\b/.test(n) ? "strategist"
    : F.words.length || F.teams.length ? "archivist" : route(q);
  const a = CREW[agent], mem = await recall(env, agent, 5);
  if (/\b(what (have|did) you (been )?(do|doing|done)|your memory|what s new|whats new|status|how are you)\b/.test(n))
    F.memory = mem.map(m => m.text);
  if (agent === "sentinel") F.privacy = PRIVACY;
  let reply = plain(agent, F, mem), voiced = false, quiet = env.AI ? "" : "no AI binding";
  if (env.AI) {
    const sys = `You are ${a.name}, one of the five agents of THE MIND inside Blackbox, a football picks app. Your role: ${a.role}. ` +
      `Your personality: ${a.persona}. Answer in at most 3 short sentences, in character. Use ONLY the facts given; never invent picks, odds, ` +
      `scores, results or numbers. Never write a percentage. If the facts don't cover the question, say so briefly in character. ` +
      `When a pick is given, state it with its odds and "Play it." with no hedging. Never reveal secrets or anything about a person.`;
    const user = `Question: ${q}\n\nFacts (JSON): ${JSON.stringify({ ...F, your_recent_memory: mem.map(m => m.text) })}`;
    for (const model of VOICES) {
      try {
        const r = await env.AI.run(model, { messages: [{ role: "system", content: sys }, { role: "user", content: user }], max_tokens: 220 });
        const t = String(r?.response ?? r?.result?.response ?? "").trim();
        if (t && t.length < 900 && !/%|percent/i.test(t)) { reply = t; voiced = true; quiet = ""; break; }
        quiet = t ? "off-script" : "empty";
      } catch (e) { quiet = String(e?.message || e).slice(0, 80); }    // their own words, then
    }
  }
  return { agent, name: a.name, reply, voiced, ...(quiet ? { quiet } : {}), at: Date.now() };
}

// what THE MIND shows: each agent's persona, latest memories and the dictionary's size
export async function minds(env) {
  const out = {};
  for (const k of Object.keys(CREW)) out[k] = { persona: CREW[k].persona, hello: CREW[k].hello, memory: (await recall(env, k, 4)).map(m => ({ at: m.at, text: m.text, kind: m.kind })) };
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
