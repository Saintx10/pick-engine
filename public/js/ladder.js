// The arithmetic of a climb, used by the app and the server alike.
export const naira_ = (n) => `₦${Math.round(n).toLocaleString("en-NG")}`;
// every step of a plan. `safe`: the first time it can, it hands your own stake back and climbs on with the winnings.
export function ladder({ stake, odds, steps, safe }) {
  let have = stake, out = 0; const all = [];
  for (let n = 1; n <= steps; n++) { const put = have, back = put * odds; have = back; let took = 0; if (safe && !out && n < steps && have >= 2 * stake - .5) { took = out = stake; have -= stake; } all.push({ n, put, back, took }); }
  return { all, top: have + out, out };
}
export const goal = (c) => ladder(c).top;
export const verdict = (legs) => { const r = legs.map((l) => l.result); return r.includes("lost") ? "lost" : r.some((x) => !x) ? "open" : r.includes("won") ? "won" : "void"; };
// how far it is, from results alone. next: a slip is to be chosen. on: one is playing.
export function far(c) { const v = c.rungs.map((r) => verdict(r.legs)), won = v.filter((x) => x === "won").length; return { won, state: v.includes("lost") ? "fell" : won >= c.steps ? "top" : v.at(-1) === "open" ? "on" : "next" }; }
// a climb that missed (or was dropped before anything landed) leaves by itself a day after it ended. One that got somewhere stays until it is deleted
export function faded(c, t = Date.now()) {
  const f = far(c), fell = f.state === "fell"; if (!fell && !(c.end === "stopped" && !f.won)) return false; const last = c.rungs.at(-1), lost = (last?.legs || []).filter((l) => l.result === "lost").map((l) => Date.parse(l.kickoff)).filter(Boolean);
  return t - (fell && lost.length ? Math.max(...lost) + 108e5 : last?.made || c.made) > 864e5;
}
