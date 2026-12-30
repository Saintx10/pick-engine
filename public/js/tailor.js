// TAILOR: say the odds you want, get the surest slip that comes to it, cut from what the brain stands behind.
import { store, icon, SPORTS } from "./ui.js";
export const FLOOR = 1.3;

// WHICH SPORTS a slip is made of: any of them, one or several together. Asked the first time, kept on this phone, changed any time.
const ALL = Object.keys(SPORTS), was = store.get("kind", "");
let picked = store.get("kinds", was === "mix" ? ALL : [was]).filter((k) => ALL.includes(k));
export const sorts = { get: () => picked, any: () => !!picked.length, has: (k) => picked.includes(k), flip(k) { if (!ALL.includes(k)) return; picked = ALL.filter((x) => (x === k ? !picked.includes(k) : picked.includes(x))); store.set("kinds", picked); } };
export const only = (matches, kinds) => matches.filter((m) => kinds.includes(m.sport));
const SHORT = { ...SPORTS, gridiron: "NFL" };
export const kindHTML = () => `<div class="kinds" role="group" aria-label="Which sports, one or more">${ALL.map((k) => `<button data-do="kind" data-v="${k}" aria-pressed="${sorts.has(k)}">${icon[k]}<span>${SHORT[k]}</span></button>`).join("")}</div>`;
// nothing left of those sports today: what to say, and what to try
const SAY = { football: "football", basketball: "basketball", hockey: "hockey", gridiron: "NFL or college games", tennis: "tennis" };
export const none = () => (picked.length < ALL.length ? [`No ${picked.map((k) => SAY[k]).join(", ").replace(/, ([^,]*)$/, " or $1")} left today`, "Tap another sport to add it"] : ["All played", "New matches at midnight"]);

// every claim still open to play, one match at a time: at most one from each may be used
export const cloth = (matches, now) => matches.filter((m) => Date.parse(m.kickoff) > now + 5 * 60e3).map((m) => ({ m, fit: (m.claims || []).filter((c) => c.odds >= FLOOR && !c.result) })).filter((u) => u.fit.length);

const STEP = 0.005;

// The surest slip that comes to the odds asked for. Every way of combining the matches is weighed, not just a few.
export function cut(matches, odds, now = Date.now()) {
  let use = cloth(matches, now);
  if (!use.length) return { legs: [], odds: 0, far: false };
  const lo = 1, hi = Math.min(use.length, 15), target = Math.log(Math.max(odds, FLOOR)), top = target + Math.log(1.25);
  if (use.length > 60) use = use.sort((a, b) => Math.min(...a.fit.map((c) => c.weight)) - Math.min(...b.fit.map((c) => c.weight))).slice(0, 60);
  const bins = Math.ceil(top / STEP) + 1, wide = bins, cost = new Float64Array((hi + 1) * wide).fill(Infinity), back = use.map(() => null);
  cost[0] = 0;
  use.forEach((u, i) => {
    const from = new Int16Array((hi + 1) * wide).fill(-1), old = cost.slice();
    u.fit.forEach((c, j) => {
      const s = Math.round(Math.log(c.odds) / STEP);
      for (let k = hi - 1; k >= 0; k--) for (let b = 0; b + s < bins; b++) {
        const v = old[k * wide + b] + c.weight + 1;
        if (v < cost[(k + 1) * wide + b + s]) { cost[(k + 1) * wide + b + s] = v; from[(k + 1) * wide + b + s] = j; }
      }
    });
    back[i] = from;
  });
  let best = null;
  const at = Math.round(target / STEP);
  for (const [a, z] of [[0, 16], [-8, 28], [-24, 44]]) {      // as close as it can: first just above what was asked, then a little wider
    for (let k = lo; k <= hi; k++) for (let b = Math.max(0, at + a); b <= Math.min(bins - 1, at + z); b++) {
      const v = cost[k * wide + b]; if (v < Infinity && (!best || v < best.v)) best = { v, k, b };
    }
    if (best) break;
  }
  if (!best) {                                               // it can't be reached: the nearest it can
    for (let k = lo; k <= hi; k++) for (let b = 0; b < bins; b++) if (cost[k * wide + b] < Infinity) {
      const d = Math.abs(b - at); if (!best || d < best.d || (d === best.d && cost[k * wide + b] < best.v)) best = { d, v: cost[k * wide + b], k, b };
    }
    if (!best) return { legs: [], odds: 0, far: false };
    best.far = true;
  }
  const legs = [];
  let { k, b } = best;
  for (let i = use.length - 1; i >= 0; i--) {
    const j = back[i][k * wide + b];
    if (j >= 0) { const c = use[i].fit[j]; legs.push({ m: use[i].m, c }); k--; b -= Math.round(Math.log(c.odds) / STEP); }
  }
  legs.sort((a, b) => Date.parse(a.m.kickoff) - Date.parse(b.m.kickoff));
  return { legs, odds: total(legs), far: !!best.far };
}

export const total = (legs) => legs.reduce((a, l) => a * l.c.odds, 1);

// Several sports chosen: something from each of them, wherever the odds leave room for it. One: simply the surest slip.
export function blend(matches, kinds, odds, now = Date.now()) {
  const mine = only(matches, kinds), whole = cut(mine, odds, now), left_ = (k) => cloth(only(matches, [k]), now), here = kinds.filter((k) => left_(k).length);
  if (whole.far || here.length < 2 || here.every((k) => whole.legs.some((l) => l.m.sport === k))) return whole;
  const order = [...here].sort((a, b) => left_(a).length - left_(b).length), last = order.pop(), legs = []; let left = odds;      // the sport with the most to choose from fills what is left
  order.forEach((k, i) => {
    const most = left / FLOOR ** (order.length - i), best = left_(k).flatMap(({ m, fit }) => fit.filter((c) => c.odds <= most).map((c) => ({ m, c }))).sort((a, b) => a.c.weight - b.c.weight)[0];
    if (best) { legs.push(best); left /= best.c.odds; }
  });
  if (!legs.length || left < FLOOR) return whole;
  const used = new Set(legs.map((l) => l.m.id)); let rest = cut(only(matches, [last]), left, now); if (rest.far) rest = cut(mine.filter((m) => !used.has(m.id)), left, now); if (rest.far || !rest.legs.length) return whole;
  const all = [...legs, ...rest.legs].sort((a, b) => Date.parse(a.m.kickoff) - Date.parse(b.m.kickoff)); return all.length > 15 ? whole : { legs: all, odds: total(all), far: false };
}
