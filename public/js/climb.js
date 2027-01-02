// CLIMB: stake, win, stake it all again, step by step to a goal. It makes the plan, cuts each step's slip from Nod's own card, and follows it.
import { esc, icon, line, mixed, names, brief, crest, when, SPORTS, naira, nairaHTML, money, odds, plural, store, stand, slipStand, toast, day } from "./ui.js";
import { tailor, dial, turn, cloth, only, total, FLOOR, sorts, kindHTML, none } from "./tailor.js";
import * as Mine from "./build.js";
import { ticketHTML } from "./ticket.js";
import { leg } from "./names.js";
import { faded, goal, ladder } from "./ladder.js"; export { goal, ladder };
import { legsOf } from "./screens.js";

/* ---------- the arithmetic ---------- */
export const MOST = 20;
export const stepsFor = (stake, goal, odds) => Math.min(MOST, Math.max(1, Math.ceil(Math.log(goal / stake) / Math.log(odds) - 1e-9)));
// About one climb in how many gets there. A price of 2.00 is not one in two: every match on a slip leaves the bookmaker his share
// (about 6 kobo in the naira), and a price is usually made of matches at about 1.45.
export const oneIn = (times) => times * .94 ** -Math.max(1, Math.log(times) / Math.log(1.45));
export function words(n) { const p = 10 ** Math.max(0, Math.floor(Math.log10(n)) - 1), r = Math.round(n / p) * p; return r >= 1e9 ? `${+(r / 1e9).toFixed(1)} billion` : r >= 1e6 ? `${+(r / 1e6).toFixed(1)} million` : r.toLocaleString("en-NG"); }

/* ---------- climbs kept on this phone (and with the profile, if there is one) ---------- */
export const book = { get: () => store.get("climbs", { at: 0, list: [] }), set(list) { const b = { at: Date.now(), list: list.slice(0, 30) }; store.set("climbs", b); book.changed?.(b); }, change(id, f) { const l = book.get().list, c = l.find((x) => x.id === id); if (c) { f(c); book.set(l); } } };
// several can be on at once. `look`: the one on screen, or "new" while another is being planned.
export const TOGETHER = 10; let look = null;
// climbs shared with others live on the server; rope.js fills these in
export const rope = { list: () => [], strip: () => "", crew: () => "", invites: () => "", who: () => "", wait: () => "", alone: () => true, due: () => false, stake() {}, undo() {}, end() {}, gone() {} };
export const active = () => [...rope.list(), ...book.get().list].filter((c) => !c.end && !faded(c));
export const current = () => (look === "new" ? null : active().find((c) => c.id === look) || active()[0] || null);
export const show = (id) => { look = id; step.key = ""; skipped.clear(); };

// where a climb stands. Money is worked out from what really happened, never from the plan.
export function where(c, how) {
  let have = c.stake, out = 0, won = 0, state = "next";                  // next: choose a slip. on: it is playing. fell. top.
  const rungs = c.rungs.map((r) => {
    const legs = how(r), t = slipStand(legs.map((x) => x.s)), real = legs.filter((x) => !(x.s.over && x.s.tone === "off")), put = have, price = real.reduce((a, x) => a * x.l.odds, 1);
    const z = { r, legs, t, put, price, back: put * price, took: 0 };
    if (!t.over) state = "on"; else if (t.tone === "bad") { state = "fell"; have = 0; } else {                // called off: the money comes back and the step is taken again
      have = z.back; state = "next"; if (t.tone === "good") { won++; if (won >= c.steps) state = "top"; else if (c.safe && !out && have >= 2 * c.stake - .5) { z.took = out = c.stake; have -= c.stake; } } }
    return z;
  });
  if (c.end === "stopped") state = "stopped";
  return { rungs, have, out, won, state, total: have + out };
}
// what the next step has to pay so that the goal is still met on the last one
export const ask = (c, w) => Math.min(50, Math.max(FLOOR, ((goal(c) - w.out) / w.have) ** (1 / (c.steps - w.won))));

/* ---------- the staircase ---------- */
// `crew`: the faces of those who climb together stand on the step in place of the ball
export function stairs(n, at, tone = "", label = "", crew = "") {
  const W = 320, H = 132, sx = W / (n + .6), sy = (H - 26) / n, x = (i) => i * sx + 2, y = (i) => H - 4 - i * sy, road = (a, b) => { let d = `M${x(a)} ${y(a)}`; for (let i = a; i < b; i++) d += `H${x(i + 1)}V${y(i + 1)}`; return d; };
  const cx = x(at) + sx * .5, r = Math.min(9, sx * .42), cy = y(at) - r - 2;
  const svg = `<svg class="stairs ${tone}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label || `Step ${at} of ${n}`)}">${at < n ? `<path class="way" d="${road(at, n)}H${W - 1}"/>` : ""}${at > 0 ? `<path class="done" d="${road(0, at)}${at === n ? `H${W - 1}` : ""}"/>` : ""}${crew ? "" : `<circle class="halo" cx="${cx}" cy="${cy}" r="${r * 2.1}"/><circle class="ball" cx="${cx}" cy="${cy}" r="${r}"/>`}</svg>`;
  return crew ? `<div class="trail_">${svg}<span class="crew_" style="left:${(100 * cx / W).toFixed(1)}%;top:${(100 * (y(at) - 2) / H).toFixed(1)}%">${crew}</span></div>` : svg;
}

/* ---------- making a plan ---------- */
const BLANK = { stake: 0, odds: 0, steps: 0, safe: false }, F = { ...BLANK }, ODDS = [1.5, 2, 3, 5];       // nothing is chosen until you choose
export const ready = () => !!(F.stake && F.odds && F.steps);
export const planned = () => ladder(F);
export const outHTML = () => {
  if (!ready()) { const no = [["stake", "a stake"], ["odds", "the odds"], ["steps", "the steps"]].filter(([k]) => !F[k]).map((x) => x[1]); return `<section class="peak blank">${stairs(F.steps || 8, 0, "", "An empty staircase")}<h1>Plan your climb</h1><p class="quiet">${no.length === 3 ? "Tap a plan or make your own: a stake, the odds, how many steps." : `Now choose ${no.join(" and ")}.`}</p></section>`; }
  const p = ladder(F), times = F.odds ** F.steps;
  return `<section class="peak"><p class="top"><span>${plural(F.steps, "step")} at ${F.odds.toFixed(2)}</span><span>Start with ${nairaHTML(F.stake)}</span></p>${stairs(F.steps, 0, "", `A staircase of ${F.steps} steps`)}<p class="big">${nairaHTML(null)}<number-flow id="total" data-whole data-value="${Math.round(p.top)}"></number-flow></p><p class="quiet">if every step lands</p></section>`;
};
export const restHTML = () => {
  if (!ready()) return "";
  const p = ladder(F), first = p.all.find((s) => s.took);
  return `<p class="truth"><b>${F.steps === 1 ? "It" : `All ${F.steps}`} must land${F.steps === 1 ? "" : " in a row"}.</b> One miss ends the climb${first ? `. After step ${first.n} you have your ${nairaHTML(F.stake)} back, so only winnings are at risk` : ` and your ${nairaHTML(F.stake)} is gone`}. About 1 climb in ${words(oneIn(F.odds ** F.steps))} like this gets to the top.</p>
    <button class="btn" data-do="climb-start">Start climbing</button>
    <h2 class="head">The steps</h2><ol class="panel steps">${p.all.map((s) => `<li><span>Step ${s.n}</span><em>${nairaHTML(s.put)}</em><b>${nairaHTML(s.back)}</b>${s.took ? `<small>Take ${nairaHTML(s.took)} out, climb on with ${nairaHTML(s.back - s.took)}</small>` : ""}</li>`).join("")}</ol>`;
};
export const countHTML = () => `<button type="button" data-do="climb-less" aria-label="One step fewer"${F.steps <= 1 ? " disabled" : ""}>${icon.less}</button><output aria-live="polite">${F.steps || "–"}</output><button type="button" data-do="climb-more" aria-label="One more step"${F.steps >= MOST ? " disabled" : ""}>${icon.plus}</button>`;
export const oddsHTML = () => ODDS.map((n) => `<button data-do="climb-odds" data-v="${n}" aria-pressed="${F.odds === n}">${n.toFixed(2)}</button>`).join("");
const field = (id, name, note, v, sign) => `<label><span class="name_">${name}${note ? `<small>${note}</small>` : ""}</span><span class="type">${sign ? nairaHTML(null) : ""}<input id="${id}" inputmode="decimal" enterkeyhint="done" autocomplete="off" maxlength="16" placeholder="${id === "c-odds" ? "0.00" : "0"}" value="${v}"></span></label>`;
const n0 = (n) => Math.round(n).toLocaleString("en-NG");
const shown = (id) => (id === "c-stake" ? F.stake && n0(F.stake) : id === "c-odds" ? F.odds && F.odds.toFixed(2) : ready() && n0(planned().top)) || "";
// plans to start from: tap one, then change what you like
const PLANS = [["Warm up", 1.5, 3], ["Steady", 1.5, 5], ["Steep", 2, 5], ["Long haul", 1.5, 10], ["Everest", 2, 10]], tiny = (n) => { const w = 60 / n, h = 26 / n; let d = "M1 29"; for (let i = 0; i < n; i++) d += `h${w.toFixed(2)}v-${h.toFixed(2)}`; return `<svg viewBox="0 0 62 32" aria-hidden="true"><path d="${d}"/></svg>`; };
const times = (x) => (x >= 100 ? Math.round(x).toLocaleString("en-NG") : +x.toFixed(1));
export const plansHTML = () => PLANS.map(([n, o, s]) => `<button data-do="climb-plan" data-v="${o}x${s}" aria-pressed="${F.odds === o && F.steps === s}">${tiny(s)}<b>${n}</b><small>${s} steps at ${o.toFixed(2)}</small><small>Pays ${times(o ** s)} times</small></button>`).join("");
const make = () => `<div class="page duo-col"><div class="col stick" id="climb-out">${outHTML()}</div><div class="col"><div class="plans" id="c-plans" role="group" aria-label="Ready-made plans">${plansHTML()}</div><div class="panel set">
    ${field("c-stake", "Stake", "", shown("c-stake"), true)}
    ${field("c-odds", "Odds each step", "", shown("c-odds"))}
    <div class="quick" id="c-quick" role="group" aria-label="Odds each step">${oddsHTML()}</div>
    <div><span class="name_">Steps</span><span class="count" id="c-steps">${countHTML()}</span></div>
    ${field("c-goal", "Goal", "Sets the steps", shown("c-goal"), true)}
    <label><span class="name_">Take my stake out early<small>Then climb on with the winnings only</small></span><input class="switch" type="checkbox" role="switch" id="c-safe"${F.safe ? " checked" : ""}></label></div>
    <div id="climb-rest">${restHTML()}</div>${before()}<p class="law">18+. Only stake what you can lose.</p></div></div>`;
export const climbDoes = {
  // the boxes: what was typed becomes the plan, as far as it makes sense. Says what is wrong with it, if anything.
  type(id, v) {
    const x = money(v);
    if (id === "c-stake") { if (!(x >= 10 && x <= 1e8)) return "Between ₦10 and ₦100,000,000"; F.stake = Math.round(x); }
    else if (id === "c-odds") { if (!(x >= FLOOR && x <= 50)) return "Between 1.30 and 50"; F.odds = Math.round(x * 100) / 100; }
    else if (id === "c-goal") { if (!F.stake || !F.odds) return `Choose ${!F.stake && !F.odds ? "a stake and the odds" : F.stake ? "the odds" : "a stake"} first`; if (!(x > F.stake)) return "The goal has to be more than the stake"; const s = stepsFor(F.stake, x, F.odds); F.steps = s; if (planned().top < x - 1) { if (F.safe && s < MOST) { F.steps = s + 1; return ""; } return `${MOST} steps at ${F.odds.toFixed(2)} don't reach that. Try bigger odds.`; } }
    return "";
  },
  steps: () => F.steps, each: () => F.odds, plan(v) { const [o, s] = v.split("x").map(Number); F.odds = o; F.steps = s; }, odds(n) { F.odds = n; }, step(d) { F.steps = Math.min(MOST, Math.max(1, F.steps + d)); }, safe(on) { F.safe = on; },
  shown,
  start() { if (!ready()) return; const id = Date.now().toString(36); book.set([{ id, ...F, made: Date.now(), rungs: [] }, ...book.get().list]); show(id); Object.assign(F, BLANK); skipped.clear(); },
  another(b) { const s = step.slip; s?.legs.forEach((l) => skipped.add(l.m.id)); hand.back(); if (!tailor(b.picks.filter((p) => !skipped.has(p.id)), sorts.get(), step.want || 2, Date.now(), shape(hand.get())).legs.length) { skipped.clear(); toast("That was the last one. Back to the first."); } },
  stake(b) { const c = current(), s = step.slip; if (!c || !s?.legs.length) return; if (s.legs.some((l) => Date.parse(l.m.kickoff) <= Date.now())) { step.key = ""; toast("One of those has started. Look again."); return; } if (c.shared) { skipped.clear(); step.key = ""; return rope.stake(c, s.legs.map((l) => [l.m.id, l.c.bet])); } book.change(c.id, (x) => { x.rungs.push({ day: b.day, made: Date.now(), legs: s.legs.map(whole) }); }); skipped.clear(); step.key = ""; toast("Good luck"); climbDoes.staked?.(current().rungs.at(-1), c.id); },
  undo() { const c = current(); if (c?.shared) return rope.undo(c); if (c) book.change(c.id, (x) => { x.rungs.pop(); }); },
  stop() { const c = current(); if (c?.shared) { show(null); return rope.end(c); } if (c) { book.change(c.id, (x) => { x.end = "stopped"; }); show(null); } },
  close(b) { const c = current(); if (c?.shared) { show(null); return rope.end(c); } if (c) { const w = where(c, how(b)); book.change(c.id, (x) => { x.end = w.state === "top" ? "top" : w.state === "fell" ? "fell" : "stopped"; }); show(null); } },
  now(b) { const c = current(); if (!c) return null; const w = where(c, how(b)); if (w.state === "on") return climbDoes.slip(); const s = step.slip; return s?.legs.length ? { day: b.day, odds: s.odds, legs: s.legs.map(whole) } : null; },
  // gone for good. Said so, with a way back for a moment
  gone(id, draw) {
    const l = book.get().list, i = l.findIndex((x) => x.id === id), c = l[i]; if (!c) { const s = rope.list().find((x) => x.id === id); if (!s) return; show(null); return rope.gone(s); }
    book.set(l.filter((x) => x.id !== id)); show(null); draw(); toast("Deleted", ["Undo", () => { const k = book.get().list; if (!k.some((x) => x.id === id)) { k.splice(Math.min(i, k.length), 0, c); book.set(k); } draw(); }]);
  },
  slip: () => { const c = current(), r = c?.rungs.at(-1); return r && { day: r.day, legs: r.legs, odds: r.legs.reduce((a, l) => a * l.odds, 1) }; },
};

/* ---------- on the way ---------- */
const how = (b) => (r) => legsOf(b, r), skipped = new Set(), step = { key: "", slip: null, want: 0 }, whole = (l) => { const x = leg(l.m, l.c.bet) || { ...leg(l.m, l.m.bet), bet: l.c.bet }; return { ...x, say: l.c.say && /^([xp]\d+|s)$/.test(l.c.bet) ? l.c.say : x.say, odds: l.c.odds }; };

/* ---------- a step the way you want it ---------- */
// legs, each, odds: 0 is "Nod decides". mine: the matches you put on yourself (or the slip you took a code for), which stay until you change them. Kept on this phone, for this step
const LEGS = 15, MINS = [1.1, 1.3, 1.5, 2], NONE = { legs: 0, each: 0, odds: 0, mine: null, own: false, min: 1.5 }, soon = (m) => Date.parse(m.kickoff) > Date.now() + 5 * 60e3, shape = (h) => ({ ...(h.legs ? { legs: h.legs } : {}), ...(h.each ? { each: h.each } : {}) });
let shown_ = 5; const write = (x) => { const c = current(); if (c) store.set("hand", { ...hand.get(), ...x, id: c.id, n: c.rungs.length }); step.key = ""; };
const surest = (m, min, max = 1e9) => (m.claims || []).filter((c) => !c.result && c.odds >= min && c.odds <= max).sort((a, b) => a.weight - b.weight);
export const hand = {
  get() { const c = current(), h = { ...NONE, ...store.get("hand", NONE) }; return !c || h.id !== c.id ? { ...NONE } : h.n !== c.rungs.length ? { ...h, odds: h.legs && h.each ? h.odds : 0, mine: null, own: false } : h; },
  // what is on the slip now becomes yours to change
  hold(b, own = false) { const h = hand.get(); if (!h.mine) write({ mine: (step.slip?.legs || []).map((l) => [l.m.id, l.c.bet, { say: l.c.say, odds: l.c.odds }]), own }); else if (own && !h.own) write({ own }); },
  back() { write({ mine: null, own: false }); }, loose() { if (hand.get().mine && !hand.get().own) hand.back(); }, min(v) { write({ min: v }); shown_ = 5; }, more() { shown_ += 10; },
  turn(b, k, d) {
    const h = { ...hand.get(), mine: null, own: false }; skipped.clear();
    if (k !== "odds") turn(h, k, d, LEGS, step.slip?.legs.length || 1); else { const o = h.odds || step.want || 2, by = o + d * .01 < 2 ? .05 : o + d * .01 < 5 ? .1 : .5; h.odds = d ? Math.min(50, Math.max(FLOOR, Math.round((o + d * by) * 100) / 100)) : 0; if (h.legs && h.each) h.legs = 0; }
    if (k !== "odds" && !(h.legs && h.each) && !d) h.odds = 0; write(h);
  },
  off(b, id) { hand.hold(b, true); write({ mine: hand.get().mine.filter((x) => x[0] !== id) }); },
  add(b, id, bet) { const c = b.picks.find((p) => p.id === id)?.claims?.find((x) => x.bet === bet); if (!c) return "That one has started"; hand.hold(b, true); const l = hand.get().mine.filter((x) => x[0] !== id); if (l.length >= LEGS) return `${LEGS} is the most a step can hold`; write({ mine: [...l, [id, bet, { say: c.say, odds: c.odds }]] }); return ""; },
  // the match stays, the pick on it changes: the next one Nod stands behind, round and round
  swap(b, id) { hand.hold(b, true); const l = hand.get().mine, x = l.find((z) => z[0] === id), all = surest(b.picks.find((p) => p.id === id) || {}, 1.1); if (!x || all.length < 2) return false; const c = all[(all.findIndex((z) => z.bet === x[1]) + 1) % all.length]; write({ mine: l.map((z) => (z === x ? [id, c.bet, { say: c.say, odds: c.odds }] : z)) }); return true; },
  take(b) { const s = Mine.slip(b); if (s) write({ mine: s.legs.slice(0, LEGS).map((l) => [l.id, l.bet, { say: l.say, odds: l.odds }]), own: true }); },
};
function next(b, want) {
  const h = hand.get(); step.want = want;
  if (h.mine) { const l = h.mine.map(([id, bet, kept]) => { const m = b.picks.find((p) => p.id === id); return m && soon(m) && { m, c: m.claims?.find((c) => c.bet === bet) || { bet, ...kept } }; }).filter(Boolean).sort((x, y) => x.m.kickoff.localeCompare(y.m.kickoff)); return step.slip = { legs: l, odds: total(l), far: false, left: h.mine.length - l.length }; }
  // a match another climb is riding on is left out, if there is enough without it: one miss shouldn't end them all
  const odds_ = h.odds || want, id = current()?.id, riding = new Set(active().filter((c) => c.id !== id).flatMap((c) => (c.rungs.at(-1)?.legs || []).filter((l) => !l.result).map((l) => l.id))), open = b.picks.filter((p) => !skipped.has(p.id)), key = `${sorts.get()}${b.day}${b.priced}${odds_.toFixed(3)}${h.legs}${h.each}${[...skipped]}${[...riding]}`, sew = (l) => tailor(l, sorts.get(), odds_, Date.now(), shape(h));
  if (step.key !== key || step.slip?.legs.some((l) => Date.parse(l.m.kickoff) <= Date.now())) { step.key = key; const apart = sew(open.filter((p) => !riding.has(p.id))); step.slip = riding.size && (apart.far || !apart.legs.length) ? sew(open) : apart; }
  return step.slip;
}
const who = (m, many) => `<small>${many ? `<span class="sort_" role="img" aria-label="${SPORTS[m.sport]}">${icon[m.sport]}</span>` : ""}${crest(m, "h")}${esc(names(m)[0])} v ${crest(m, "a")}${esc(names(m)[1])}, ${when(m)}</small>`;
// the step's slip: each pick can be swapped for another of the same match, or taken off
const slipRows = (s) => { const many = mixed(s.legs.map((l) => l.m)); return `<ul class="panel mine step_">${s.legs.map(({ m, c }) => `<li><a class="what" href="#/match/${esc(m.id)}/${esc(c.bet)}"><b>${esc(brief(m, c.say))}</b>${who(m, many)}</a><button class="price swap_" data-do="step-swap" data-id="${esc(m.id)}" aria-label="${odds(c.odds)}. Another pick from this match">${odds(c.odds)}${icon.swap}</button><button class="round" data-do="step-off" data-id="${esc(m.id)}" aria-label="Take off ${esc(brief(m, c.say))}">${icon.shut}</button></li>`).join("")}</ul>`; };
const dials = (h, want, n) => `<section class="panel shape_ three_" aria-label="This step's slip">${dial("step-legs", "Matches", h.legs || "", "Any", h.legs > 0 || n > 1, h.legs < LEGS)}${dial("step-each", "Each one pays", h.each ? h.each.toFixed(2) : "", "Any", h.each > 0, h.each < 5)}${dial("step-odds", "This step pays", h.odds ? h.odds.toFixed(2) : "", want.toFixed(2), (h.odds || want) > FLOOR, (h.odds || want) < 50).replace("<small>Nod chooses</small>", "<small>As planned</small>").replace("Let Nod choose", "As planned")}</section>`;
// every other match still to start, to pick from: the surest thing Nod has to say about each that pays at least this much
function shelf(b, s, h) {
  const on = new Set(s.legs.map((l) => l.m.id)), l = only(b.picks, sorts.get()).filter((m) => soon(m) && !on.has(m.id)).map((m) => ({ m, c: surest(m, h.min, h.min * 1.6)[0] || surest(m, h.min)[0] })).filter((x) => x.c).sort((x, y) => x.c.weight - y.c.weight), many = mixed(l.map((x) => x.m)), built = Mine.slip(b);
  return `<h2 class="head">Pick more yourself</h2>${built ? `<button class="panel tip take_" data-do="step-mine">${icon.slips}<p><b>Use the slip I built</b><small>${plural(built.legs.length, "match", "matches")} at ${odds(built.odds)}</small></p>${icon.next}</button>` : ""}<div class="quick small mins_" role="group" aria-label="Paying at least">${MINS.map((n) => `<button data-do="step-min" data-v="${n}" aria-pressed="${h.min === n}">${n.toFixed(2)}+</button>`).join("")}</div>
    ${l.length ? `<ul class="panel mine more_">${l.slice(0, shown_).map(({ m, c }) => `<li><a class="what" href="#/match/${esc(m.id)}/${esc(c.bet)}"><b>${esc(brief(m, c.say))}</b>${who(m, many)}</a><button class="price pick_" data-do="step-add" data-id="${esc(m.id)}" data-bet="${esc(c.bet)}" aria-label="Add ${esc(brief(m, c.say))}, ${odds(c.odds)}">${icon.plus}${odds(c.odds)}</button></li>`).join("")}</ul>${l.length > shown_ ? `<button class="btn quiet" data-do="step-more" style="margin-top:.5rem">Show more</button>` : ""}` : `<p class="quiet note">Nothing else pays ${h.min.toFixed(2)} or more right now. Try a lower number, or add a sport.</p>`}`;
}
// how it sits with the plan, when it is well off it
const off_ = (s, want) => (s.odds < want * .93 ? `Your plan counts on about ${want.toFixed(2)} here. With less, the steps after it ask for more.` : s.odds > want * 1.15 ? `More than the ${want.toFixed(2)} in your plan, so it lands less often.` : "");
const steps = (c, w) => { const p = []; let have = w.have; const left = c.steps - w.won, each = w.state === "next" || w.state === "on" ? ask(c, w.state === "on" ? { ...w, have: w.rungs.at(-1).put } : w) : 0;
  let n = 0; for (const z of w.rungs) { const off = z.t.over && z.t.tone === "off"; if (!off) n++; p.push(`<li class="${z.t.over ? z.t.tone : "at"}"><span>Step ${off ? n + 1 : n}${c.shared && z.r.by ? `<small class="by__">${esc(z.r.by)}</small>` : ""}</span><em>${nairaHTML(z.put)}</em><b>${z.t.over ? (z.t.tone === "bad" ? "Missed" : off ? "Void" : nairaHTML(z.back)) : nairaHTML(z.back)}</b>${z.took ? `<small>${nairaHTML(z.took)} taken out</small>` : ""}</li>`); }
  if (w.state === "next" || w.state === "on") { have = w.state === "on" ? w.rungs.at(-1).back : w.have; let out = w.out; for (let i = n + 1; i <= c.steps; i++) { const back = have * each; p.push(`<li${i === n + 1 && w.state === "next" ? ' class="at"' : ""}><span>Step ${i}</span><em>${nairaHTML(have)}</em><em>${nairaHTML(back)}</em></li>`); have = back; if (c.safe && !out && i < c.steps && have >= 2 * c.stake - .5) { out = c.stake; have -= out; } } }
  return `<h2 class="head">The steps<span class="quiet">${left && w.state !== "fell" ? `${left} to go` : ""}</span></h2><ol class="panel steps">${p.join("")}</ol>`; };
function climbing(b, c) {
  const w = where(c, how(b)), last = w.rungs.at(-1), tone = w.state === "fell" ? "bad" : w.state === "top" ? "good" : w.state === "on" ? last.t.tone : w.won ? "good" : "wait", top = goal(c);
  const name = { next: `Step ${w.won + 1} of ${c.steps}`, on: `Step ${w.won + 1} of ${c.steps}`, fell: "The climb is over", top: "You made it to the top" }[w.state];
  const peak = `<section class="peak ${tone}"><p class="top"><span>${name}</span><span>Goal ${nairaHTML(top)}</span></p>${stairs(c.steps, w.won, w.state === "fell" ? "bad" : w.state === "top" ? "good" : "", `${w.won} of ${c.steps} steps climbed`, c.shared ? rope.crew(c) : "")}<p class="big">${w.state === "fell" ? nairaHTML(w.out) : nairaHTML(w.state === "on" ? last.put : w.state === "top" ? w.total : w.have)}</p>
    <p class="quiet">${w.state === "on" ? `riding, to come back as ${nairaHTML(last.back)}` : w.state === "next" ? `to stake now${w.out ? `. ${nairaHTML(w.out)} already back with you` : ""}` : w.state === "top" ? `from ${nairaHTML(c.stake)}` : w.out ? "back with you, as planned" : `Your ${nairaHTML(c.stake)} is gone`}</p></section>`;
  const mine = !c.shared || c.own, all_ = c.shared && !rope.alone(c), quit = `<button class="btn quiet" data-do="climb-ask-leave">Leave the climb</button>`; let now = "";
  if (w.state === "next" && !mine) now = `${rope.wait(c, w.won + 1)}<div class="acts" style="grid-template-columns:1fr">${quit}</div>`;
  else if (w.state === "next") {
    const want = ask(c, w), h = hand.get(), s = sorts.any() || h.mine ? next(b, want) : { legs: [], odds: 0 }, back = w.have * s.odds, left = b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3), [big, small] = none();
    const leave = w.won ? `<button class="btn quiet" data-do="climb-stop">Stop with ${nairaHTML(w.total)}</button>` : `<button class="btn quiet" data-do="climb-end">Drop this plan</button>`, live = sorts.any() && left;
    now = kindHTML() + (live ? dials(h, want, s.legs.length) : "") + (s.legs.length ? `<h2 class="head">${h.own ? "Your own slip" : s.far ? "The closest it gets today" : `Step ${w.won + 1}'s slip`}<b>${odds(s.odds)}</b></h2>${s.left ? `<p class="quiet note">${s.left === 1 ? "One of them has" : `${s.left} of them have`} started and left the slip.</p>` : ""}${slipRows(s)}
        <p class="truth">${nairaHTML(w.have)} on this comes back as <b>${nairaHTML(back)}</b>. ${off_(s, want)}</p>${all_ ? `<button class="btn" data-do="climb-stake">This is our step</button><p class="quiet note" style="margin:.75rem .25rem 0">Everybody on the climb sees it, and you all see who has played it.</p>` : `${ticketHTML(s.legs.map((l) => l.m), `data-climb="1"`, "")}<button class="btn quiet" data-do="climb-stake" style="margin-top:.5rem">I've staked it</button>`}<div class="acts"><button class="btn quiet" data-do="${h.own ? "step-nod" : "climb-another"}">${h.own ? "Nod's slip again" : "Another slip"}</button>${leave}</div>`
      : `<p class="truth">${h.mine && left ? "Your slip is empty. Add matches below, or let Nod make one." : !sorts.any() ? "Which sport? Tap one or more, and Nod makes this step's slip." : left && sorts.get().length < 5 ? `${big}. ${small}, or wait for midnight.` : `No matches left to stake on today. New ones come at midnight, and your ${nairaHTML(w.have)} waits.`}</p><div class="acts"${h.mine && left ? "" : ` style="grid-template-columns:1fr"`}>${h.mine && left ? `<button class="btn quiet" data-do="step-nod">Nod's slip again</button>` : ""}${leave}</div>`) + (live ? shelf(b, s, h) : "");
  } else if (w.state === "on") now = `<h2 class="head">${all_ ? `Step ${w.won + 1}, picked by ${last.r.by === rope.me?.() ? "you" : esc(last.r.by)}` : "Playing now"}<b>${odds(last.price)}</b></h2><ul class="panel list">${last.legs.map(({ p, l, r }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: r }, mixed(last.legs.map((x) => x.p)))).join("")}</ul>${ticketHTML(last.legs.map(({ p, s: z }) => (z.on || z.over ? { kickoff: 0 } : p)), `data-climb="1"`)}${all_ ? rope.who(c) : ""}<div class="acts"><button class="btn quiet" data-do="climb-share">${icon.share}Share</button>${c.shared && !c.own && last.r.by !== rope.me?.() ? quit : `<button class="btn quiet" data-do="climb-undo"${last.legs.some((x) => x.s.on || x.s.over) ? " disabled" : ""}>${all_ ? "Change the step" : "I didn't stake it"}</button>`}</div>`;
  else now = w.state === "top" ? `<div class="acts" style="grid-template-columns:1fr"><button class="btn" data-do="climb-close">Finish</button></div>` : `<div class="acts"><button class="btn" data-do="climb-close">Start again</button><button class="btn quiet" data-do="climb-gone" data-v="${esc(c.id)}">${icon.bin}Delete it</button></div><p class="quiet note">Leave it, and it goes by itself a day after it ended.</p>`;
  return `<div class="page duo-col"><div class="col stick">${peak}${/fell|top/.test(w.state) && !c.shared ? "" : rope.strip(c)}</div><div class="col">${now}${steps(c, w)}${before()}<p class="law">18+. Only stake what you can lose.</p></div></div>`;
}
const before = () => { const old = [...rope.list(), ...book.get().list].filter((c) => c.end && !faded(c)).sort((x, y) => y.made - x.made); return old.length ? `<h2 class="head">Earlier climbs</h2><ul class="panel rows">${old.slice(0, 10).map((c) => { const w = where(c, (r) => r.legs.map((l) => ({ l, s: l.result === "won" ? { tone: "good", over: true } : l.result === "lost" ? { tone: "bad", over: true } : { tone: "off", over: true } }))); return `<li><div class="row"><span class="grow"><b>${nairaHTML(c.stake)}, ${plural(c.steps, "step")} at ${c.odds.toFixed(2)}</b><small>${c.shared && c.people.length > 1 ? `With ${c.people.map((p) => p.name).filter((n) => n !== rope.me?.()).map(esc).join(", ")}. ` : ""}${new Date(c.made).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}, ${c.end === "fell" ? `fell at step ${w.won + 1}` : c.end === "top" ? "reached the top" : `stopped after ${plural(w.won, "step")}`}</small></span><span class="price ${c.end === "fell" ? "bad" : w.won ? "good" : "off"}">${nairaHTML(c.end === "fell" ? w.out : w.total)}</span><button class="round" data-do="climb-gone" data-v="${esc(c.id)}" aria-label="Delete this climb">${icon.bin}</button></div></li>`; }).join("")}</ul>` : ""; };
// every climb you are on, side by side, and room for another
const row = (b) => { const all = active(), now = current(); return all.length ? `<div class="climbs" role="group" aria-label="Your climbs">${all.map((c) => { const w = where(c, how(b)), t = w.state === "fell" ? "bad" : w.state === "top" ? "good" : w.state === "on" ? w.rungs.at(-1).t.tone : ""; return `<button data-do="climb-show" data-v="${esc(c.id)}" aria-pressed="${now?.id === c.id}"><b>${nairaHTML(c.stake)}${c.shared && c.people.length > 1 ? icon.people : ""}</b><small${/good|bad/.test(t) ? ` class="${t}"` : ""}>${{ fell: "It's over", top: "At the top", on: `Step ${w.won + 1} of ${c.steps}, ${w.rungs.at(-1)?.legs.some((x) => x.s.on || x.s.over) ? "playing" : rope.due(c) ? "play it" : "staked"}`, next: `Step ${w.won + 1} of ${c.steps}` }[w.state]}</small></button>`; }).join("")}${all.length < TOGETHER ? `<button class="new_" data-do="climb-show" data-v="new" aria-pressed="${!now}">${icon.plus}<b>New climb</b></button>` : ""}</div>` : ""; };
// for Today: the climbs you are on, small
export const riding = (b) => active().map((c) => { const w = where(c, how(b)), l = w.rungs.at(-1), tone = w.state === "fell" ? "bad" : w.state === "top" ? "good" : w.state === "on" ? l.t.tone : ""; return `<a class="${tone}" href="#/climb/${esc(c.id)}">${stairs(Math.min(c.steps, 12), Math.min(12, w.won), tone, "Your climb", c.shared ? rope.crew(c) : "")}<b>${nairaHTML(w.state === "on" ? l.back : w.state === "fell" ? w.out : w.total)}</b><small>${{ next: c.shared && !c.own ? `${esc(c.lead)} picks step ${w.won + 1}` : w.won ? `Step ${w.won + 1} is ready` : "Start climbing", on: `Step ${w.won + 1} of ${c.steps}, ${l?.legs.some((x) => x.s.on && !x.s.over) ? "playing" : rope.due(c) ? "play it" : "waiting"}`, fell: "The climb is over", top: "You made it" }[w.state]}</small></a>`; });
export function climb(b) { const c = current(); return (rope.invites() ? `<div class="page asks_">${rope.invites()}</div>` : "") + row(b) + (c ? climbing(b, c) : make()); }
