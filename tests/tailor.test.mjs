import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { understand, repeat, cut, cloth, swap, total } from "../public/js/tailor.js";

const board = JSON.parse(readFileSync(new URL("./board.sample.json", import.meta.url)));
const M = board.picks, now = Date.parse("2026-12-26T14:45+01:00"), u = (t) => understand(t, M);

test("odds, matches and money", () => {
  assert.equal(u("10 odds").total, 10); assert.equal(u("give me 5x").total, 5); assert.equal(u("odds of 3.5").total, 3.5); assert.equal(u("2k odds").total, 2000);
  assert.deepEqual(u("5 games").count, [5, 5]); assert.equal(u("5 games").total, null); assert.deepEqual(u("three matches, 8 odds").count, [3, 3]);
  assert.deepEqual(u("a double").count, [2, 2]); assert.deepEqual(u("4 to 6 games").count, [4, 6]); assert.equal(u("double chance only").count, null);
  assert.equal(u("turn 500 into 10k").total, 20); assert.equal(u("make ₦1,000 become ₦50,000").total, 50); assert.equal(u("5 to 7 odds").total.toFixed(1), "5.9");
  assert.equal(u("hello").total, 5); assert.equal(u("something safe").total, 2);
});
test("what kind of bets", () => {
  assert.deepEqual(u("10 odds, no corners or cards").not, ["corners", "cards"]); assert.deepEqual(u("only wins").only, ["wins"]);
  assert.deepEqual(u("5 odds only goals but no corners").only, ["goals"]); assert.deepEqual(u("5 odds only goals but no corners").not, ["corners"]);
  assert.deepEqual(u("over 2.5 goals").only, ["overs"]); assert.deepEqual(u("btts 3 odds").only, ["both"]); assert.deepEqual(u("double chance").only, ["chance"]);
  assert.equal(u("10 odds each at least 1.5").each, 1.5); assert.equal(u("4 games above 1.6 each").each, 1.6);
});
test("where, who and when", () => {
  assert.deepEqual(u("5 odds premier league").leagues, ["Premier League"]); assert.deepEqual(u("england only").leagues, ["Premier League", "Championship"]);
  assert.deepEqual(u("6 odds no championship").notLeagues, ["Championship"]); assert.deepEqual(u("scottish premiership").leagues, ["Scottish Premiership"]);
  assert.deepEqual(u("5 odds with Rangers").teams, ["Rangers"]); assert.deepEqual(u("5 odds without Liverpool").notTeams, ["Liverpool"]); assert.deepEqual(u("no man city").notTeams, ["Manchester City"]); assert.deepEqual(u("qpr and spurs").teams.sort(), ["Queens Park Rangers", "Tottenham Hotspur"]);
  assert.equal(u("tonight 5 odds").from, 18); assert.equal(u("games after 8pm").from, 20); assert.equal(u("before 17:30").until, 17.5); assert.equal(u("games after 8").from, 20);
});
test("says what it did not catch", () => { assert.deepEqual(u("5 odds with penguins").missed, ["penguins"]); assert.deepEqual(u("abeg give me sure 5 odds for tonight").missed, []); });
test("says back what it understood", () => assert.equal(repeat(u("4 games 10 odds no corners tonight")), "4 matches, about 10 odds in all, no corners, from 18:00"));

test("a slip fits what was asked", () => {
  for (const [t, n, lo, hi] of [["2 odds", null, 1.96, 2.2], ["5 odds", null, 4.9, 5.5], ["10 odds 4 matches", 4, 9.8, 10.9], ["20 odds", null, 19.6, 21.8], ["100 odds", null, 98, 110], ["3 matches", 3, 2.1, 9]]) {
    const s = cut(M, u(t), now); assert.equal(s.why, "fits", t); if (n) assert.equal(s.legs.length, n);
    assert.ok(s.odds >= lo && s.odds <= hi, `${t}: ${s.odds} from ${s.legs.length}`); assert.equal(new Set(s.legs.map((l) => l.m.id)).size, s.legs.length);
    assert.ok(s.legs.every((l) => l.c.odds >= 1.3 && Date.parse(l.m.kickoff) > now)); assert.ok(Math.abs(total(s.legs) - s.odds) < 1e-9);
  }
});
test("what is not wanted stays off, what is wanted is on", () => {
  const s = cut(M, u("8 odds no corners or cards, only premier league"), now);
  assert.ok(s.legs.length && s.legs.every((l) => l.m.league === "Premier League" && !/corner|card/.test(l.c.bet)));
  assert.ok(cut(M, u("6 odds with Rangers and Celtic"), now).legs.filter((l) => /Rangers|Celtic/.test(l.m.home + l.m.away)).length === 2);
  assert.ok(cut(M, u("5 odds tonight"), now).legs.every((l) => +l.m.kickoff.slice(11, 13) >= 18));
  assert.ok(cut(M, u("5 odds at least 1.6 each"), now).legs.every((l) => l.c.odds >= 1.6));
});
test("says so when it can't", () => {
  assert.equal(cut(M, u("5 odds la liga"), now).why, "none"); assert.equal(cut(M, u("5 odds"), Date.parse("2026-12-27T00:00+01:00")).why, "none");
  assert.equal(cut(M, u("10 matches tonight"), now).why, "few"); assert.equal(cut(M, u("5000 odds 2 matches"), now).why, "far");
});
test("it finds the surest slip, not just any", () => {
  const w = u("3 odds 2 matches"), s = cut(M, w, now), c = cloth(M, w, now); let best = Infinity;
  c.forEach((a, i) => c.slice(i + 1).forEach((b) => a.fit.forEach((x) => b.fit.forEach((y) => { const o = x.odds * y.odds; if (o >= 3 && o <= 3.2) best = Math.min(best, x.weight + y.weight); }))));
  assert.ok(s.legs.reduce((a, l) => a + l.c.weight, 0) <= best + 1e-9);
});
test("swapping gives something else of about the same size", () => {
  const w = u("5 odds"), s = cut(M, w, now), was = s.legs[0], n = swap(M, w, s.legs, 0, new Set([was.m.id + was.c.bet]), now);
  assert.ok(n && (n.m.id !== was.m.id || n.c.bet !== was.c.bet) && Math.abs(Math.log(n.c.odds / was.c.odds)) < 0.15);
});
