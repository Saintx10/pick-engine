// The worker's second live source (LiveScore) and the live reading, checked offline: node worker_live.mjs <index.js> <tmp.mjs>
import fs from "fs";
let src = fs.readFileSync(process.argv[2], "utf8")
  .replace(/^import .*$/mg, "").replace(/export default \{[\s\S]*$/, "");
src = `const LEAGUES = ${fs.readFileSync(new URL("../worker/leagues.json", import.meta.url), "utf8")};\n` + src;
const fake = {
  "d/date/soccer/20261221/0": { Stages: [{ Events: [{ Eid: "9", T1: [{ Nm: "Brighton" }], T2: [{ Nm: "Ipswich Town" }], Eps: "67'" }] }] },
  "d/scoreboard/soccer/9": { Eps: "45+2'", "Incs-s": { "1": [{ Min: "36", Nm: "1", IT: "36", Pn: "D. Gómez", Sc: [1, 0] }, { Min: "40", Nm: "2", IT: "43", Pn: "X" }],
                                                  "2": [{ Min: "59", Sc: [1, 1], Incs: [{ Min: "59", Nm: "2", IT: "36", Pn: "Y" }, { IT: "63", Nm: "2" }] }, { Min: "70", Nm: "1", IT: "45" }] } },
  "d/statistics/soccer/9": { Stat: [{ Tnb: "1", Cos: "6", Fls: "9", Ths: "12", Shon: "5", Ofs: "1", Pss: "55" }, { Tnb: "2", Cos: "2", Fls: "11", Ths: "7", Shon: "2", Ofs: "3", Pss: "45" }] } };
src += `\nexport { liveScore, readAt };`;
src = src.replace("async function cachedFetch(url, ttl, ctx, as = \"json\") {", "async function cachedFetch(url, ttl, ctx, as = \"json\") { const k = url.replace(LS, 'd'); if (globalThis.FAKE[k]) return globalThis.FAKE[k];");
globalThis.FAKE = fake;
fs.writeFileSync(process.argv[3], src);
const W = await import("file://" + process.argv[3]);
const out = await W.liveScore([{ event: "401", home: "Brighton & Hove Albion", away: "Ipswich", kickoff: "2026-12-21T15:00:00Z" }], null);
const e = out["401"];
console.log(JSON.stringify({ state: e.state, detail: e.detail, score: e.score, goals: e.goals, cards: e.cards, hc: e.F.hc, ts: e.F.ts, hr: e.F.hr, hg1: e.F.hg1 }));
const p = { home: "B", away: "I", lam: [1.6, 1.0], prof: [[.15,.15,.15,.18,.18,.19],[.15,.15,.15,.18,.18,.25]], lead: [.92,.92], trail: [1.2, 1.1] };
const r = W.readAt(p, e, 67, { hs: 12, as_: 7, hst: 5, ast: 2 }, null);
console.log(JSON.stringify({ live: r.score, options: r.options.length }));
