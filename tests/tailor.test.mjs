import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { blend, cut, total, cloth, FLOOR, only } from "../public/js/tailor.js";
import { ladder, stepsFor, oneIn, words, where, ask, goal } from "../public/js/climb.js";
import { money } from "../public/js/ui.js";
import { facts, game, judge } from "../public/js/live.js";

const board = JSON.parse(fs.readFileSync(new URL("./board.sample.json", import.meta.url))), now = Date.parse(board.day + "T14:45+01:00");

test("the slip comes to the odds asked for", () => {
  for (const want of [1.5, 2, 3, 5, 7.5, 10, 20, 50, 100, 500, 1000]) { const s = cut(board.picks, want, now); assert.ok(s.odds >= want * .96 && s.odds <= want * 1.2, `${want}: ${s.odds}`); assert.ok(!s.far); }
});
test("one claim a match, never below the floor, nothing that has started", () => {
  const s = cut(board.picks, 200, now); assert.equal(new Set(s.legs.map((l) => l.m.id)).size, s.legs.length);
  for (const l of s.legs) { assert.ok(l.c.odds >= FLOOR); assert.ok(Date.parse(l.m.kickoff) > now); }
});
test("no other single claim swap is surer at the same odds", () => {
  const s = cut(board.picks, 5, now), w = s.legs.reduce((a, l) => a + l.c.weight + 1, 0), on = new Set(s.legs.map((l) => l.m.id));
  for (const u of cloth(board.picks, now)) if (!on.has(u.m.id)) for (const c of u.fit) for (const l of s.legs) { const o = s.odds / l.c.odds * c.odds; if (o >= 5 && o <= s.odds) assert.ok(w - l.c.weight + c.weight >= w - 1e-6); }
});
test("out of reach: the closest, and it says so; nothing left: an empty slip", () => {
  assert.ok(cut(board.picks, 1e6, now).far); assert.equal(cut(board.picks, 5, now + 864e5).legs.length, 0); assert.equal(total([]), 1);
});

test("one sport: the slip keeps to it", () => {
  for (const sport of new Set(board.picks.map((p) => p.sport))) { const l = cut(only(board.picks, [sport]), 2, now).legs; assert.ok(l.every((x) => x.m.sport === sport), sport); if (cloth(only(board.picks, [sport]), now).length) assert.ok(l.length, sport); }
  assert.equal(only(board.picks, ["football", "basketball", "hockey", "gridiron", "tennis"]).length, board.picks.length); assert.equal(only(board.picks, []).length, 0); assert.ok(only(board.picks, ["football"]).length < board.picks.length);
});
test("several sports: nothing else on it, something from each where the odds have room, and still the odds asked for", () => {
  const have = [...new Set(cloth(board.picks, now).map((u) => u.m.sport))], sets = have.flatMap((a, i) => have.slice(i + 1).map((b) => [a, b])).concat([have]); assert.ok(have.length > 2);
  for (const kinds of sets) for (const want of [1.5, 2, 3, 5, 10, 50]) { const s = blend(board.picks, kinds, want, now), on = new Set(s.legs.map((l) => l.m.sport)); assert.ok(s.legs.length && s.legs.length <= 15); assert.ok(s.legs.every((l) => kinds.includes(l.m.sport) && l.c.odds >= FLOOR), kinds.join()); assert.equal(new Set(s.legs.map((l) => l.m.id)).size, s.legs.length); if (!s.far) assert.ok(s.odds >= want * .95 && s.odds <= want * 1.25, `${kinds} ${want}: ${s.odds}`); if (want >= 10 && kinds.length === 2 && !s.far) assert.equal(on.size, 2, `${kinds} at ${want}: ${[...on]}`); }
  assert.deepEqual(blend(board.picks, ["football"], 5, now).legs.map((l) => l.m.id), cut(only(board.picks, ["football"]), 5, now).legs.map((l) => l.m.id)); assert.equal(blend(board.picks, [], 5, now).legs.length, 0);
});

// a match being played, made by hand
const match = (o = {}) => facts({ id: "1", status: { clock: (o.min ?? 30) * 60, displayClock: `${o.min ?? 30}'`, period: (o.min ?? 30) > 45 ? 2 : 1, type: { name: o.name || "STATUS_IN_PROGRESS", state: o.state || "in" } },
  competitions: [{ competitors: [["home", "H", 0], ["away", "A", 1]].map(([homeAway, id, i]) => ({ homeAway, team: { id }, score: String((o.goals || []).filter((g) => g[1] === id).length), statistics: [{ name: "wonCorners", displayValue: String((o.corners || [0, 0])[i]) }] })),
    details: [...(o.goals || []).map(([m, id]) => ({ clock: { displayValue: `${m}'` }, team: { id }, scoringPlay: true })), ...(o.cards || []).map(([m, id]) => ({ clock: { displayValue: `${m}'` }, team: { id }, yellowCard: true }))] }] });
const j = (bet, o) => { const x = judge(bet, match(o)); return [x.good, x.done]; };

test("green while it is good, red when it isn't, settled as soon as it is", () => {
  assert.deepEqual(j("home", { goals: [[10, "H"]] }), [true, false]);
  assert.deepEqual(j("home", {}), [false, false]);
  assert.deepEqual(j("goals_over25", { min: 10 }), [true, false]);                     // early, and on pace
  assert.deepEqual(j("goals_over25", { min: 60 }), [false, false]);                    // an hour without a goal
  assert.deepEqual(j("goals_over15", { min: 40, goals: [[5, "H"], [20, "A"]] }), [true, true]);
  assert.deepEqual(j("goals_under15", { min: 40, goals: [[5, "H"], [20, "A"]] }), [false, true]);
  assert.deepEqual(j("both", { min: 50, goals: [[5, "H"], [48, "A"]] }), [true, true]);
  assert.deepEqual(j("first_away", {}), [null, false]);
  assert.deepEqual(j("first_away", { goals: [[9, "H"]] }), [false, true]);
  assert.deepEqual(j("h1_home", { min: 60, goals: [[9, "H"], [50, "A"], [55, "A"]] }), [true, true]);
  assert.deepEqual(j("h2_draw_away", { min: 30 }), [null, false]);                     // the second half hasn't come
  assert.deepEqual(j("h2_draw_away", { min: 60, goals: [[50, "H"]] }), [false, false]);
  assert.deepEqual(j("away_cards_over15", { min: 80, cards: [[9, "A"], [70, "A"]] }), [true, true]);
  assert.deepEqual(j("corners_home", { corners: [4, 2] }), [true, false]);
  assert.deepEqual(j("home", { name: "STATUS_POSTPONED", state: "post" }), [null, true]);
});

// the other sports: a game made by hand
const play = (sport, slug, home, away, o = {}) => game({ competitors: [["home", home], ["away", away]].map(([homeAway, x]) => ({ homeAway, team: { id: homeAway }, score: String(x.reduce((a, b) => a + b, 0)), linescores: x.map((value, i) => ({ value, winner: sport === "tennis" && (o.sets || [])[i] === homeAway })) })) },
  { sport, slug, bo: o.bo, side_h: o.turned && "NBA:away" }, { period: o.period || home.length, displayClock: o.clock || "0:00", type: { name: o.name || "STATUS_IN_PROGRESS", state: o.state || "in" } });
const g = (bet, f) => { const x = judge(bet, f); return [x.good, x.done]; };

test("big scores: green while it is heading there", () => {
  const f = play("basketball", "basketball/nba", [30, 25], [20, 25], { clock: "6:00" });                       // 55-45 after eighteen minutes
  assert.deepEqual(g("full.win.home", f), [true, false]); assert.deepEqual(g("full.spread.home.-12.5", f), [false, false]); assert.deepEqual(g("full.spread.away.12.5", f), [true, false]);
  assert.deepEqual(g("full.total.over.225.5", f), [true, false]); assert.deepEqual(g("full.total.under.225.5", f), [false, false]); assert.deepEqual(g("full.total.over.99.5", f), [true, true]);
  assert.deepEqual(g("q1.total.over.49.5", f), [true, true]); assert.deepEqual(g("q1.spread.home.-10.5", f), [false, true]); assert.equal(f.clock, "Q2");
  const t = play("basketball", "basketball/nba", [30, 25], [20, 25], { clock: "6:00", turned: true }); assert.deepEqual(g("full.win.home", t), [false, false]); assert.deepEqual(t.goals, [45, 55]);
});
test("hockey: normal time ends before overtime; tennis: sets and games", () => {
  const h = play("hockey", "hockey/nhl", [1, 1, 0, 0], [0, 1, 1, 0], { period: 4 }); assert.deepEqual(g("reg.spread.home.0.5", h), [true, true]); assert.deepEqual(g("reg.spread.home.-0.5", h), [false, true]); assert.deepEqual(g("full.win.home", h), [null, false]); assert.equal(h.clock, "OT");
  const t = play("tennis", "tennis/atp", [6, 3], [4, 1], { sets: ["home"] }); assert.deepEqual(g("sets.home.over.0.5", t), [true, true]); assert.deepEqual(g("set1.win.home", t), [true, true]); assert.deepEqual(g("games.total.over.22.5", t), [null, false]); assert.equal(t.clock, "Set 2");
  assert.deepEqual(g("full.win.home", play("hockey", "hockey/nhl", [1], [0], { name: "STATUS_POSTPONED", state: "post" })), [null, true]);
});

test("Climb: the sums", () => {
  const p = ladder({ stake: 1000, odds: 2, steps: 10 }); assert.equal(p.top, 1024000); assert.deepEqual(p.all.slice(0, 2).map((s) => [s.put, s.back]), [[1000, 2000], [2000, 4000]]); assert.equal(stepsFor(1000, 1024000, 2), 10); assert.equal(stepsFor(1000, 1024001, 2), 11); assert.equal(stepsFor(1000, 1500, 2), 1); assert.equal(stepsFor(1, 1e12, 1.3), 20);
  const s = ladder({ stake: 1000, odds: 1.5, steps: 4, safe: true }); assert.equal(s.out, 1000); assert.equal(s.all.find((x) => x.took).n, 2); assert.equal(s.top, 1000 + 1250 * 2.25); assert.equal(ladder({ stake: 1000, odds: 2, steps: 1, safe: true }).top, 2000);
  assert.ok(oneIn(1024) > 1024 && oneIn(1024) < 5000 && oneIn(2) > 2); assert.equal(words(3236), "3,200"); assert.equal(words(1), "1"); assert.equal(words(2.4e6), "2.4 million");
  for (const [t, n] of [["1000", 1000], ["1,000", 1000], ["₦2k", 2000], ["1.5m", 1.5e6], [" 50 ", 50]]) assert.equal(money(t), n); for (const t of ["", "abc", "1k2", "-5"]) assert.ok(Number.isNaN(money(t)), t);
});
test("Climb: the next step pays what is still missing, whatever the last one paid", () => {
  const how = (r) => r.legs.map((l) => ({ l, p: {}, s: { tone: l.result === "won" ? "good" : l.result === "lost" ? "bad" : l.result === "void" ? "off" : "wait", over: !!l.result } })), rung = (...x) => ({ legs: x.map(([odds, result]) => ({ odds, result })) });
  const c = { stake: 1000, odds: 2, steps: 3, rungs: [rung([1.5, "won"], [1.5, "won"])] }; let w = where(c, how); assert.equal(w.state, "next"); assert.equal(w.have, 2250); assert.ok(Math.abs(w.have * ask(c, w) ** 2 - goal(c)) < 1e-6);
  c.rungs.push(rung([1.4, "won"], [1.5, "void"])); w = where(c, how); assert.equal(Math.round(w.have), 3150); assert.equal(w.won, 2);       // one called off: its price drops out
  c.rungs.push(rung([2, "void"])); w = where(c, how); assert.equal(w.won, 2); assert.equal(Math.round(w.have), 3150);                          // all called off: the step is taken again
  c.rungs.push(rung([3, "won"], [2, null])); assert.equal(where(c, how).state, "on"); c.rungs.at(-1).legs[1].result = "lost"; w = where(c, how); assert.equal(w.state, "fell"); assert.equal(w.total, 0);
  const s = { ...c, safe: true, rungs: [rung([2, "won"]), rung([2, "lost"])] }; w = where(s, how); assert.equal(w.out, 1000); assert.equal(w.total, 1000);
});

test("a say in how it's cut: exactly so many matches, or about these odds from each; under 1.30 only when asked", () => {
  const at = (h) => new Date(Date.UTC(2027, 0, 1, h)).toISOString(), now = Date.UTC(2027, 0, 1, 0), many = Array.from({ length: 40 }, (_, i) => ({ id: `m${i}`, sport: i % 2 ? "football" : "hockey", kickoff: at(12), claims: [1.1, 1.2, 1.3, 1.5, 1.8, 2.4].map((o, j) => ({ bet: `b${j}`, odds: o + (i % 5) / 100, weight: 40 + j * 90 + i })) })), sports = ["football", "hockey"];
  for (const l of [2, 3, 6, 10]) { const s = blend(many, sports, 10, now, { legs: l }); assert.equal(s.legs.length, l); assert.ok(l === 2 || Math.abs(s.odds / 10 - 1) < .2, `${l}: ${s.odds}`); }
  for (const e of [1.1, 1.2, 1.5]) { const s = blend(many, sports, 10, now, { each: e }); assert.ok(!s.far && Math.abs(s.odds / 10 - 1) < .15, `${e}: ${s.odds}`); for (const l of s.legs) assert.ok(Math.abs(l.c.odds / e - 1) < .06); assert.equal(new Set(s.legs.map((l) => l.m.id)).size, s.legs.length); }
  assert.ok(blend(many, sports, 10, now).legs.every((l) => l.c.odds >= 1.3)); assert.equal(blend(many.slice(0, 3), sports, 10, now, { legs: 8 }).far, true);
});

test("rugby on the phone: the clock counts up, a draw loses a win, a lead is as good as it stands", () => {
  const p = { id: "1", sport: "rugby", slug: "rugby/270557", side_h: "RU:home", kickoff: new Date().toISOString() }, at = (h, a, clock, name = "STATUS_IN_PROGRESS", state = "in") => game({ competitors: [["home", h], ["away", a]].map(([homeAway, score]) => ({ homeAway, team: { id: homeAway }, score: `${score}`, linescores: [{ displayValue: "0" }, { displayValue: `${score}` }] })), status: { type: { state, name }, period: 2, displayClock: clock } }, p);
  const f = at(17, 12, "61'"); assert.equal(f.clock, "61'"); assert.deepEqual(judge("full.spread.home.-0.5", f), { done: false, good: true }); assert.deepEqual(judge("full.spread.home.-7.5", f), { done: false, good: false }); assert.deepEqual(judge("full.spread.away.-0.5", at(20, 20, "80'", "STATUS_FULL_TIME", "post")), { done: true, good: false }); assert.deepEqual(judge("full.win.home", at(20, 20, "80'", "STATUS_FULL_TIME", "post")), { done: true, good: null }); assert.equal(at(3, 0, "40'", "STATUS_HALFTIME").clock, "HT");
});
