// A bet said on its own always says which part of the match it is about, and what is counted. node --test tests/told.test.mjs
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import { told } from "../public/js/names.js";
test("the ones that were misread", () => {
  for (const [n, say, sport, want] of [["1st Half - Handicap", "Derby County (+0.5)", "football", "Derby County (+0.5) in the first half"], ["Handicap", "Derby County (+0.5)", "football", "Derby County (+0.5)"], ["2nd half - Result", "Hawks", "basketball", "Hawks to win in the second half"], ["1st Half - Total", "Under 1.5", "football", "Under 1.5 goals in the first half"], ["1st Half - Everton Total Corners", "Under 2.5", "football", "Everton under 2.5 corners in the first half"], ["Corners - Total", "Over 9.5", "football", "Over 9.5 corners"], ["Winner", "Gorgodze", "tennis", "Gorgodze to win"], ["Total, normal time", "Over 5.5", "hockey", "Over 5.5 goals in normal time"], ["Both teams to score", "No", "football", "Both teams to score: No"]]) assert.equal(told(n, say, sport), want);
});
test("every market of today: nothing about a part of the match is left out", () => {
  const sport = new Map(JSON.parse(fs.readFileSync("public/board.json")).picks.map((p) => [p.id, p.sport])); let n = 0;
  for (const f of fs.readdirSync("public/more")) for (const [i, x] of Object.entries(JSON.parse(fs.readFileSync(`public/more/${f}`)))) for (const q of x.m) { const t = told(q.n, q.say, sport.get(i) || "football"); n++; const part = /(half|quarter|period|corner|booking|shot|foul)/i.exec(q.n)?.[1]; assert.ok(t && !/undefined|null/.test(t), q.n); if (part) assert.match(t, new RegExp(part, "i"), `${q.n} | ${q.say} -> ${t}`); }
  assert.ok(n > 100);
});
