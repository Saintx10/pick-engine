// The app's slip builder (app/lib.js slipFor, readAsk), checked offline: node slips.mjs <lib.js>
import fs from "fs";
globalThis.window = {}; Object.defineProperty(globalThis, "navigator", {value: {}, configurable: true}); globalThis.document = {querySelector() {}, querySelectorAll() { return []; }, addEventListener() {}};
globalThis.fetch = async () => ({ok: false});
globalThis.localStorage = {getItem() { return null; }, setItem() {}};
const src = fs.readFileSync(process.argv[2], "utf8") + "\n;globalThis.API = {slipFor, readAsk};";
(0, eval)(src);
const {slipFor, readAsk} = globalThis.API;
const ko = new Date(Date.now() + 3 * 3600e3).toISOString();
const ladder = i => [1.32, 1.45, 1.7, 2.0, 2.6, 3.4, 5.0].map((o, j) => ({id: `m${j}`, odds: o, book: "SportyBet", p: 0.93 / o - 0.01 * (i % 3)}));
const picks = Array.from({length: 12}, (_, i) => ({fixture_id: 401000 + i, id: "main", odds: 1.5 + i / 10, book: "SportyBet", p: 0.6, home: "H" + i, away: "A" + i, kickoff: ko, more: ladder(i)}));
const out = {};
for (const [k, t, n] of [["ten", 100, 10], ["three", 10, 3], ["five_low", 1.5, 5], ["any", 5, 0], ["too_many", 10, 13], ["too_big", 1e6, 0]]) {
  const r = slipFor(t, picks, Date.now(), n), o = r.options[0];
  out[k] = {say: r.say, legs: o ? o.legs.length : 0, tot: o ? +o.tot.toFixed(2) : null, matches: o ? new Set(o.legs.map(x => x.leg.fixture_id)).size : 0};
}
out.asks = ["10 fixtures, 100 odds", "3 games 10 odds", "5 fixtures 1.50 odds", "odds of 20", "7"].map(readAsk);
console.log(JSON.stringify(out));
