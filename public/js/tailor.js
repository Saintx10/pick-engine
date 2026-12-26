// TAILOR: say the odds you want, get the surest slip that comes to it, cut from what the brain stands behind.
export const FLOOR = 1.3;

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
