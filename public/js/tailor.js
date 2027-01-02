// TAILOR: say the odds you want, get the surest slip that comes to it, cut from what the brain stands behind.
import { store, icon, SPORTS } from "./ui.js";
export const FLOOR = 1.3;

// WHICH SPORTS a slip is made of: any of them, one or several together. Asked the first time, kept on this phone, changed any time.
const ALL = Object.keys(SPORTS), was = store.get("kind", "");
let picked = store.get("kinds", was === "mix" ? ALL : [was]).filter((k) => ALL.includes(k));
export const sorts = { get: () => picked, any: () => !!picked.length, has: (k) => picked.includes(k), all: () => picked.length === ALL.length, flip(k) { if (k === "mix") { picked = picked.length === ALL.length ? [] : [...ALL]; store.set("kinds", picked); return; } if (!ALL.includes(k)) return; picked = ALL.filter((x) => (x === k ? !picked.includes(k) : picked.includes(x))); store.set("kinds", picked); } };
export const only = (matches, kinds) => matches.filter((m) => kinds.includes(m.sport));
const SHORT = { ...SPORTS, gridiron: "NFL" };
export const kindHTML = () => `<div class="kinds" role="group" aria-label="Which sports, one or more"><button class="mix_" data-do="kind" data-v="mix" aria-pressed="${sorts.all()}">${icon.all}<span>Mix</span></button>${ALL.map((k) => `<button data-do="kind" data-v="${k}" aria-pressed="${sorts.has(k)}">${icon[k]}<span>${SHORT[k]}</span></button>`).join("")}</div>`;
// nothing left of those sports today: what to say, and what to try
const SAY = { football: "football", basketball: "basketball", hockey: "hockey", gridiron: "NFL or college games", tennis: "tennis", rugby: "rugby" };
export const none = () => (picked.length < ALL.length ? [`No ${picked.map((k) => SAY[k]).join(", ").replace(/, ([^,]*)$/, " or $1")} left today`, "Tap another sport to add it"] : ["All played", "New matches at midnight"]);

// HOW IT IS CUT, if you want a say in it: exactly so many matches (legs), about these odds from each match (each), or both. Left alone, Nod decides.
// "Each at 1.30" means 1.30 or a little more, never a lot more; only if there aren't enough such matches does it look a little wider (loose).
// Only when you ask for it may a match pay less than 1.30.
const range = ({ legs, each, loose = 0 } = {}, odds = 0) => (each ? [Math.max(1.05, each * (.985 - .025 * loose)), each * (1.1 + .09 * loose)] : [legs ? Math.min(FLOOR, Math.max(1.05, odds ** (1 / legs) * .9)) : FLOOR, 1e9]);
export const MOST = 40, about = (odds, each) => Math.max(1, Math.round(Math.log(odds) / Math.log(each)));
// every claim still open to play, one match at a time: at most one from each may be used
export const cloth = (matches, now, how, odds) => matches.filter((m) => Date.parse(m.kickoff) > now + 5 * 60e3).map((m) => ({ m, fit: (m.claims || []).filter((c) => c.odds >= range(how, odds)[0] && c.odds <= range(how, odds)[1] && !c.result) })).filter((u) => u.fit.length);

// the dials that say so, and what a turn of one does. Both set: the odds follow from them. 0 hands one back to Nod
export const dial = (act, name, v, none, less, more) => `<div class="dial_${v ? " on" : ""}"><span>${name}</span><div><button data-do="${act}" data-v="-1" aria-label="Less"${less ? "" : " disabled"}>${icon.less}</button><output>${v || none}</output><button data-do="${act}" data-v="1" aria-label="More"${more ? "" : " disabled"}>${icon.plus}</button></div>${v ? `<button class="any_" data-do="${act}" data-v="0">Let Nod choose</button>` : `<small>Nod chooses</small>`}</div>`;
export function turn(T, k, d, top = 30, from = d > 0 ? 2 : 1) {
  if (k === "legs") T.legs = d ? Math.min(top, Math.max(0, (T.legs || from) + d)) : 0; else T.each = d ? (T.each ? Math.round((T.each + d * (T.each + d * .01 > 2 ? .1 : .05)) * 100) / 100 : 1.3) : 0;
  if (T.each && (T.each < 1.1 || T.each > 5)) T.each = T.each > 5 ? 5 : 0; if (T.legs && T.each) T.odds = Math.round(T.each ** T.legs * 100) / 100;
}

// The surest slip that comes to the odds asked for. Every way of combining the matches is weighed, not just a few.
export function cut(matches, odds, now = Date.now(), how = {}) {
  let use = cloth(matches, now, how, odds);
  if (!use.length) return { legs: [], odds: 0, far: false };
  const many = how.legs || (how.each ? MOST : 15), hi = Math.min(use.length, many), lo = how.legs ? hi : 1, STEP = hi > 15 ? .0025 : .005, wider = .005 / STEP, target = Math.log(Math.max(odds, FLOOR)), top = target + Math.log(1.25);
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
    for (let k = lo; k <= hi; k++) for (let b = Math.max(0, at + a * wider); b <= Math.min(bins - 1, at + z * wider); b++) {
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
  return { legs, odds: total(legs), far: !!best.far || (!!how.legs && hi < how.legs) };
}

export const total = (legs) => legs.reduce((a, l) => a * l.c.odds, 1);

// the odds of each match are the wish that is kept longest: first exactly as asked, then a little wider, and only then with fewer matches
export function tailor(matches, kinds, odds, now = Date.now(), how = {}) {
  let best = null; for (const loose of how.each ? [0, 1, 2] : [0]) { const s = blend(matches, kinds, odds, now, { ...how, loose }); if (!best || (best.far && (!s.far || s.legs.length > best.legs.length))) best = s; if (!best.far) break; }
  return best;
}

// Several sports chosen: something from each of them, wherever the odds leave room for it. One: simply the surest slip.
export function blend(matches, kinds, odds, now = Date.now(), how = {}) {
  const mine = only(matches, kinds), whole = cut(mine, odds, now, how), left_ = (k) => cloth(only(matches, [k]), now, how, odds), least = range(how, odds)[0], here = kinds.filter((k) => left_(k).length);
  if (whole.far || here.length < 2 || (how.legs && how.legs < here.length) || here.every((k) => whole.legs.some((l) => l.m.sport === k))) return whole;
  const order = [...here].sort((a, b) => left_(a).length - left_(b).length), last = order.pop(), legs = []; let left = odds;      // the sport with the most to choose from fills what is left
  order.forEach((k, i) => {
    const most = left / least ** (order.length - i), best = left_(k).flatMap(({ m, fit }) => fit.filter((c) => c.odds <= most).map((c) => ({ m, c }))).sort((a, b) => a.c.weight - b.c.weight)[0];
    if (best) { legs.push(best); left /= best.c.odds; }
  });
  if (!legs.length || left < least) return whole; const more = { ...how, ...(how.legs ? { legs: how.legs - legs.length } : {}) };
  const used = new Set(legs.map((l) => l.m.id)); let rest = cut(only(matches, [last]), left, now, more); if (rest.far) rest = cut(mine.filter((m) => !used.has(m.id)), left, now, more); if (rest.far || !rest.legs.length) return whole;
  const all = [...legs, ...rest.legs].sort((a, b) => Date.parse(a.m.kickoff) - Date.parse(b.m.kickoff)); return all.length > (how.legs || (how.each ? MOST : 15)) ? whole : { legs: all, odds: total(all), far: false };
}
