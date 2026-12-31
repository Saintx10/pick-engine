// You against Nod, the picks sent one by one, and who the owner can write to. Needs a local copy running: tests/people.sh
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import { DatabaseSync } from "node:sqlite"; import { points, choose, settleCalls, page, call } from "../people/calls.js"; import { some, everyone, mail } from "../people/nod.js"; import { story } from "../public/js/story.js"; import { word, size } from "../public/js/words.js";
const mem = () => { const db = new DatabaseSync(":memory:"); db.exec(fs.readFileSync("people/schema.sql", "utf8")); const st = (q, a = []) => ({ bind: (...x) => st(q, x), first: async () => db.prepare(q).get(...a) ?? null, all: async () => ({ results: db.prepare(q).all(...a) }), run: async () => ({ meta: { changes: Number(db.prepare(q).run(...a).changes) } }) }); return { db, DB: { prepare: st, batch: async (l) => { const o = []; for (const x of l) o.push(await x.run()); return o; } } }; };
const H = 36e5, lagos = (t) => new Date(t + H).toISOString(), at = (h) => `${lagos(Date.now() + h * H).slice(0, 16)}+01:00`, pick = (id, h, more = {}) => ({ id, sport: "football", league: "Premier League", home: `H${id}`, away: `A${id}`, kickoff: at(h), score: "2-1", ...more });

test("points: the side, the distance, the score", () => {
  assert.equal(points("football", [2, 1], [2, 1]), 5); assert.equal(points("football", [1, 0], [2, 1]), 3); assert.equal(points("football", [3, 0], [2, 1]), 2); assert.equal(points("football", [1, 1], [2, 1]), 0); assert.equal(points("football", [0, 0], [1, 1]), 3);
  assert.equal(points("basketball", [110, 100], [112, 105]), 5); assert.equal(points("basketball", [130, 100], [112, 105]), 2); assert.equal(points("basketball", [100, 110], [112, 105]), 0);
});
test("the five: football first, never one about to begin or without a score", () => {
  const l = choose({ picks: [pick("a", .1), pick("b", 2), pick("c", 3, { score: undefined }), pick("d", 1, { sport: "basketball", league: "NBA", score: "110-104" }), pick("e", 4), pick("t", 2, { sport: "tennis", score: "2-0" }), pick("f", 5, { final: "1-1" })] }); assert.deepEqual(l.map((x) => x.id), ["d", "b", "e"]);
});
test("a day of it: hidden, called, settled, on the table", async () => {
  const { db, DB } = mem(), day = lagos(Date.now()).slice(0, 10), t = Date.now(), files = {}, env = { DB, SITE: { fetch: async (r) => { const p = new URL(r.url ?? r).pathname.slice(1); return files[p] ? new Response(JSON.stringify(files[p])) : new Response("", { status: 404 }); } } };
  for (const n of ["ada", "ben"]) db.prepare("INSERT INTO users (name, key, salt, hash, made) VALUES (?, ?, 'x', 'x', ?)").run(n, n, t); const g = (id, ko, nod) => ({ id, sport: "football", league: "L", ko, home: "X", away: "Y", nod }), games = [g("1", at(1), [2, 1]), g("2", at(2), [0, 0])];
  db.prepare("INSERT INTO fives VALUES (?, ?)").run(day, JSON.stringify(games)); let p = await page(env, 1); assert.equal(p.games[0].nod, undefined, "nobody can copy Nod");
  assert.equal(await call(env, 1, "1", 3, 1), ""); assert.match(await call(env, 1, "9", 3, 1), /today's five/); assert.match(await call(env, 1, "1", -1, 1), /not a score/); p = await page(env, 1); assert.deepEqual(p.games[0].nod, [2, 1]); assert.deepEqual(p.games[0].mine, [3, 1]); assert.equal(p.games[1].nod, undefined); assert.equal((await page(env, 2)).games[0].nod, undefined); assert.equal(await call(env, 2, "1", 2, 1), "");
  games[0].ko = at(-3); games[1].ko = at(-3); db.prepare("UPDATE fives SET games = ?").run(JSON.stringify(games)); assert.match(await call(env, 1, "1", 2, 1), /kicked off/); files[`claims/${games[0].ko.slice(0, 10)}.json`] = { 1: { final: "2-1" }, 2: { final: "0-0" } };
  await settleCalls(env); assert.deepEqual(db.prepare("SELECT user, pts FROM calls ORDER BY user").all().map((r) => [r.user, r.pts]), [[1, 2], [2, 5]]); p = await page(env, 1); assert.deepEqual(p.table.map((r) => [r.name, r.pts]), [["nod", 10], ["ben", 5], ["ada", 2]]); assert.equal(p.table[2].me, 1); assert.deepEqual(db.prepare("SELECT title FROM notes ORDER BY user").all().map((r) => r.title), ["Nod got you, 10 to 2", "Nod got you, 10 to 5"]);
});
test("the owner: writes to some of them, and sees who read and who answered", async () => {
  const { db, DB } = mem(), t = Date.now(); for (const [n, made] of [["old", t - 9 * 864e5], ["new", t]]) db.prepare("INSERT INTO users (name, key, salt, hash, made) VALUES (?, ?, 'x', 'x', ?)").run(n, n, made); const s = await some(DB); assert.deepEqual([s.all, s.fresh, s.quiet, s.slipless, s.silent], [2, 1, 2, 2, 2]);
  assert.equal(await everyone(DB, "Hey {name}", false, "fresh"), 1); assert.equal(db.prepare("SELECT text FROM msgs").get().text, "Hey new"); await everyone(DB, "All of you"); let m = await mail(DB); assert.equal(m.length, 2); assert.ok(m.every((x) => x.mine && !x.fresh));
  const nod = db.prepare("SELECT id FROM users WHERE key = 'nod'").get().id, old = db.prepare("SELECT id FROM users WHERE key = 'old'").get().id; db.prepare("INSERT INTO msgs (a, b, text, made) VALUES (?, ?, 'I like it', ?)").run(old, nod, t); m = await mail(DB); assert.equal(m[0].name, "old"); assert.equal(m[0].fresh, 1); assert.equal(m[0].last, "I like it");
});
test("why, told in sentences, and always something to tell", () => {
  const s = story({ id: "1", sport: "football", home: "Leeds United", away: "Fulham", pick: "Leeds over 0.5", score: "2-1", why: ["The bookmakers see it the same"], against: [], sides: [] }); assert.match(s.say, /2-1 to Leeds/); assert.match(s.say, /bookmakers agree|same way/); assert.ok(!/%|undefined|null/.test(s.say));
  const e = story({ id: "2", sport: "hockey", home: "A", away: "B", pick: "x", why: ["46 of 64 similar games went this way"], against: [], score: "3-2" }); assert.match(e.say, /46 of them/);
});
test("the words: hundreds, short, clean, and never the same twice in a row", () => {
  const src = fs.readFileSync("public/js/words.js", "utf8"); assert.ok(!/%/.test(src.replace(/%\s*\w+\.length|\s%\s/g, ""))); const kept = {}; globalThis.localStorage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } }; const seen = new Set(); for (let i = 0; i < 120; i++) seen.add(word("day")); delete globalThis.localStorage; assert.equal(seen.size, 120); assert.ok(size > 240);
});
