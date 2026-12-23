// The five agents, offline on a real SQLite standing in for D1: node mind.mjs <worker dir> <tmp dir>
// Runs a day of minute beats and prints what /api/mind would show for each agent.
import fs from "fs";
import { DatabaseSync } from "node:sqlite";
const [dir, tmp] = process.argv.slice(2);
fs.copyFileSync(dir + "/lexicon.js", tmp + "/lexicon.js");
fs.writeFileSync(tmp + "/mind.mjs", fs.readFileSync(dir + "/mind.js", "utf8").replace('"./lexicon.js"', '"./lexicon.js"'));
const db = new DatabaseSync(":memory:");
["CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)", "CREATE TABLE outbox (endpoint TEXT, at INTEGER)", "CREATE TABLE audit (at INTEGER, who TEXT, kind TEXT, path TEXT, detail TEXT)",
 "CREATE TABLE strikes (who TEXT PRIMARY KEY, n INTEGER, until INTEGER)", "CREATE TABLE tide (ev TEXT, m INTEGER, v TEXT, at INTEGER)",
 "CREATE TABLE calls (ev TEXT, v TEXT, at INTEGER, home TEXT, away TEXT)", "CREATE TABLE seen (day TEXT, id TEXT)",
 "CREATE TABLE callres (ev TEXT, at TEXT, day TEXT, label TEXT, odds REAL, result TEXT)"].forEach(q => db.exec(q));
const stmt = (q, a = []) => ({ bind: (...b) => stmt(q, b),
  first: async () => db.prepare(q).get(...a) ?? null, all: async () => ({ results: db.prepare(q).all(...a) }),
  run: async () => ({ meta: { changes: Number(db.prepare(q).run(...a).changes) } }) });
const env = { DB: { prepare: q => stmt(q), batch: async l => { for (const s of l) await s.run(); } },
  ASSETS: { fetch: async () => new Response("{}", { status: 404 }) } };
const M = await import("file://" + tmp + "/mind.mjs");
let now = Date.parse("2026-12-23T12:00:00Z");
Date.now = () => now;
const ran = [];
for (let i = 0; i < 24 * 60; i++) { ran.push(await M.pulse(env, {})); now += 60e3; }
const m = await M.minds(env);
console.log(JSON.stringify({ ran: ran.filter(Boolean).length, crew: Object.fromEntries(Object.entries(m.crew).map(([k, v]) =>
  [k, { on: v.on, rounds: v.rounds_today, every: v.every, last: v.memory[0]?.text, fresh: now - (v.memory[0]?.at || 0) < 2 * v.every * 60e3 }])) }));
