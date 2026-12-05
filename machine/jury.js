// The Jury (R7): how the Machine decides. JavaScript. No models, no percentages.
//
// Twelve jurors, as in 12 Angry Men. Each asks the same question, "would this call
// have won?", of a different slice of the past, the way Finch's Machine watches
// behaviour: what a club does in situations like this one.
//
//   1  The Routine        the record at this ground: home club's last 6 at home, away club's last 6 away
//   2  The Form Reader    only the latest: each club's last 3 games
//   3  The Mood           what each club did in the game right after a result like its last one
//   4  The Witness        each club against opponents from the same half of the table as today's
//   5  The Skeptic        the one bad sign: a collapse, a 0-0, a goal-fest, in the last 6
//   6  The Second Half    does the call survive the second half? (from half-time scores)
//   7  The Traveller      rest: three days since the last game for the side we're backing
//   8  Juror 8            the holdout: this fixture at this ground, the last three times (five years)
//   9  The Doctor         team news: is the side we're backing missing players?
//   10 The Crowd          which way the bookmakers lean
//   11 The Doubter        do the bookmakers disagree with each other? Someone may know something
//   12 The Foreman        doesn't judge the football: refuses a verdict if too few jurors could see the case
//
// A juror with nothing to go on stays silent. The verdict, as in a court that takes
// majority verdicts: at least 7 Yes and at most 1 No, with the Foreman's Yes. Short of
// that but with at least 6 Yes and at most 2 No, the jury is hung: shown as a lean,
// never counted. Among the verdicts on a match, the shortest price that is still at
// least the floor (1.30).
//
// Input (stdin, JSON): {home, away, fd: {home, away}, clubs: {home: [game], away: [game]},
//   half: {club: "top"|"bottom" of its own league table this season}, echo: [[home goals, away goals, date]], quotes,
//   rest, out, floor, prices}. A game is {d, v: "h"|"a", s, c, s1, c1, o}: date, venue,
//   scored, conceded, the same at half time (or null), opponent. Oldest first.

"use strict";

// would the call have won, from a club's own side (s scored, c conceded)
const CALLS = {
  "double-chance-home-or-draw": {need: 5, home: (s, c) => s >= c, away: (s, c) => s <= c, backs: "home"},
  "double-chance-draw-or-away": {need: 5, home: (s, c) => s <= c, away: (s, c) => s >= c, backs: "away"},
  "1x2-home": {need: 4, home: (s, c) => s > c, away: (s, c) => s < c, backs: "home"},
  "1x2-away": {need: 4, home: (s, c) => s < c, away: (s, c) => s > c, backs: "away"},
  "over-under-over-1-5": {need: 5, both: (s, c) => s + c >= 2},
  "over-under-over-2-5": {need: 4, both: (s, c) => s + c >= 3},
  "over-under-under-2-5": {need: 4, both: (s, c) => s + c <= 2},
  "over-under-under-3-5": {need: 5, both: (s, c) => s + c <= 3},
  "gg-ng-yes": {need: 4, both: (s, c) => s > 0 && c > 0},
  "gg-ng-no": {need: 4, both: (s, c) => !(s > 0 && c > 0)},
};
const test = (k, side) => CALLS[k].both || CALLS[k][side];
const settle = (k, h, a) => test(k, "home")(h, a);           // the match itself, home side's view
const NAMES = ["The Routine", "The Form Reader", "The Mood", "The Witness", "The Skeptic", "The Second Half",
               "The Traveller", "Juror 8", "The Doctor", "The Crowd", "The Doubter", "The Foreman"];
const res = g => g.s > g.c ? "W" : g.s < g.c ? "L" : "D";
const WORD = {W: "a win", D: "a draw", L: "a defeat"};

// a slice of a club's past passes if at least need-of-6 (scaled to its size) went the call's way
function slice(games, f, need, size) {
  const g = games.slice(-size);
  const hits = g.filter(x => f(x.s, x.c)).length;
  return {n: g.length, hits, ok: hits >= Math.ceil(need * g.length / 6)};
}

function jurors(m, k) {
  const {home: H, away: A} = m, C = CALLS[k], club = m.clubs, name = {home: H, away: A};
  const out = [];
  const say = (i, said, yes) => out.push({juror: NAMES[i], said, yes});
  const line = r => r.map(x => `${name[x.s]} ${x.hits} of ${x.n}`).join(", ");
  const pair = (i, pick, size, describe) => {
    const r = ["home", "away"].map(s => ({s, ...slice(pick(s), test(k, s), C.need, size)}));
    if (r.some(x => x.n < Math.min(size, 3))) return say(i, describe(null), null);
    say(i, describe(r), r.every(x => x.ok));
  };

  // 1 The Routine
  pair(0, s => club[s].filter(g => g.v === (s === "home" ? "h" : "a")), 6,
    r => r ? `Last 6 at this kind of ground that went the call's way: ${line(r)}` : "Not enough games at home and away");
  // 2 The Form Reader
  pair(1, s => club[s], 3, r => r ? `Last 3 games that went the call's way: ${line(r)}` : "Not enough recent games");
  // 3 The Mood: the game right after a result like the last one
  const after = s => {
    const g = club[s], o = [];
    if (g.length < 2) return o;
    const last = res(g[g.length - 1]);
    for (let i = 1; i < g.length; i++) if (res(g[i - 1]) === last) o.push(g[i]);
    return o;
  };
  pair(2, after, 6, r => r ? `Coming off ${WORD[res(club.home[club.home.length - 1])]} (${H}) and ${WORD[res(club.away[club.away.length - 1])]} (${A}), the next game went the call's way: ${line(r)}`
                         : "Not enough games after a result like their last");
  // 4 The Witness: against sides from the same half of the table as today's opponent
  const half = t => m.half[t] || null;
  const like = s => {
    const h = half(s === "home" ? m.fd.away : m.fd.home);
    return h == null ? [] : club[s].filter(g => half(g.o) === h);
  };
  pair(3, like, 6, r => r ? `Against sides from the same half of the table as today's opponent: ${line(r)}` : "No table to compare against");
  // 5 The Skeptic: the worst thing in the last 6 at this kind of ground
  const hh = club.home.filter(g => g.v === "h").slice(-6), aa = club.away.filter(g => g.v === "a").slice(-6), all = [...hh, ...aa];
  const bad = {
    "double-chance-home-or-draw": [hh.filter(g => g.c - g.s >= 2).length, `${H} losing at home by 2+`],
    "double-chance-draw-or-away": [aa.filter(g => g.c - g.s >= 2).length, `${A} losing away by 2+`],
    "1x2-home": [hh.filter(g => g.s === 0).length > 1 ? 1 : 0, `${H} failing to score at home more than once`],
    "1x2-away": [aa.filter(g => g.s === 0).length > 1 ? 1 : 0, `${A} failing to score away more than once`],
    "over-under-over-1-5": [all.filter(g => g.s + g.c === 0).length, "a 0-0"],
    "over-under-over-2-5": [all.filter(g => g.s + g.c <= 1).length > 2 ? 1 : 0, "more than two games with one goal or none"],
    "over-under-under-2-5": [all.filter(g => g.s + g.c >= 5).length, "a game with 5+ goals"],
    "over-under-under-3-5": [all.filter(g => g.s + g.c >= 5).length, "a game with 5+ goals"],
    "gg-ng-yes": [[hh, aa].some(g => g.slice(-3).filter(x => x.s === 0).length >= 2) ? 1 : 0, "a side failing to score twice in its last 3"],
    "gg-ng-no": [[hh, aa].some(g => g.slice(-3).every(x => x.s > 0 && x.c > 0)) ? 1 : 0, "both teams scoring three games running"],
  }[k];
  const blind = hh.length < 6 || aa.length < 6;
  say(4, blind ? "Not enough games to look for trouble" : `Looked for ${bad[1]}: ${bad[0] ? "found it" : "none"}`, blind ? null : bad[0] === 0);
  // 6 The Second Half: from where games stood at half time, did the call hold to the end?
  const ht = [...hh.filter(g => g.s1 != null).map(g => ["home", g]), ...aa.filter(g => g.s1 != null).map(g => ["away", g])];
  if (ht.length < 6) say(5, "No half-time scores to read", null);
  else {
    const slipped = ht.filter(([s, g]) => test(k, s)(g.s1, g.c1) && !test(k, s)(g.s, g.c)).length;
    say(5, `Games where the call stood at half time and was lost after it: ${slipped} of ${ht.length}`, slipped <= 1);
  }
  // 7 The Traveller
  const side = C.backs, rest = side ? (m.rest || {})[side] : null;
  say(6, !side ? "Not a question of legs" : rest == null ? `No record of ${name[side]}'s last game` : `${name[side]} last played ${rest} days ago`,
    !side || rest == null ? null : rest >= 3);
  // 8 Juror 8: this fixture at this ground
  if (!m.echo.length) say(7, "These clubs haven't met at this ground in five years", null);
  else say(7, `At this ground: ${m.echo.map(([h, a, d]) => `${h}-${a} (${d.slice(0, 4)})`).join(", ")}`,
    m.echo.every(([h, a]) => settle(k, h, a)));
  // 9 The Doctor
  const o = m.out || {}, other = side === "home" ? "away" : "home", news = side && o.home != null && o.away != null;
  say(8, !side ? "Not a question of who's missing" : !news ? "No team news yet" : `${name[side]} missing ${o[side]}, the other side ${o[other]}`,
    !news ? null : o[side] <= 2 || o[side] <= o[other]);
  // 10 The Crowd
  const q = m.quotes, qh = (q["1x2-home"] || {}).median, qa = (q["1x2-away"] || {}).median;
  if (!side || !(qh && qa)) say(9, side ? "No bookmaker prices yet" : "The bookmakers don't price this here", null);
  else {
    const fav = side === "home" ? qh : qa, dog = side === "home" ? qa : qh;
    say(9, `Bookmakers: ${H} ${qh}, ${A} ${qa}`, k.startsWith("1x2") ? fav < dog && fav < 2.0 : fav <= dog);
  }
  // 11 The Doubter
  const parts = {"double-chance-home-or-draw": ["1x2-home", "1x2-draw"], "double-chance-draw-or-away": ["1x2-draw", "1x2-away"],
                 "1x2-home": ["1x2-home"], "1x2-away": ["1x2-away"]}[k];
  const seen = (parts || []).map(p => q[p]).filter(x => x && x.best && x.median);
  if (!parts || seen.length !== parts.length) say(10, "No spread of bookmakers to compare", null);
  else {
    const odd = seen.some(x => x.best >= x.median * 1.12);
    say(10, odd ? "One bookmaker is well out of line with the rest" : "The bookmakers agree with each other", !odd);
  }
  // 12 The Foreman
  const spoke = out.filter(j => j.yes !== null).length;
  const core = ["The Routine", "The Form Reader", "The Skeptic"].every(n => out.find(j => j.juror === n).yes !== null);
  say(11, `${spoke} of 11 jurors could see the case${core ? "" : "; the Routine, the Form Reader or the Skeptic couldn't"}`, spoke >= 6 && core);
  return out;
}

function price(k, m) {
  const med = p => (m.quotes[p] || {}).median;
  if (med(k)) return [med(k), true];
  const pair = {"double-chance-home-or-draw": ["1x2-home", "1x2-draw"], "double-chance-draw-or-away": ["1x2-draw", "1x2-away"]}[k];
  if (pair && med(pair[0]) && med(pair[1])) return [Math.round(100 / (1 / med(pair[0]) + 1 / med(pair[1]))) / 100, true];
  return [m.prices[k] || null, false];        // not quoted: the Machine's fair price, only to check the floor
}

function hear(m) {
  const verdicts = [], hung = [];
  if (!m.clubs.home.length || !m.clubs.away.length) return {verdicts, hung: null};
  for (const k of Object.keys(CALLS)) {
    if (!(k in m.prices)) continue;
    const [p, booked] = price(k, m);
    if (!p || p < m.floor) continue;
    const js = jurors(m, k), no = js.filter(j => j.yes === false).length, yes = js.filter(j => j.yes === true).length;
    const foreman = js[js.length - 1].yes === true;
    const call = {id: k, price: p, booked, jury: js, verdict: `${yes}-${no}`};
    if (foreman && yes >= 7 && no <= 1) verdicts.push(call);
    else if (foreman && yes >= 6 && no <= 2) hung.push(call);
  }
  verdicts.sort((a, b) => a.price - b.price);
  hung.sort((a, b) => a.price - b.price);
  return {verdicts, hung: hung[0] || null};
}

if (require.main === module) {
  let s = "";
  process.stdin.on("data", d => s += d).on("end", () => {
    const m = JSON.parse(s);
    // notes: every call's votes as a second opinion (R8); otherwise a verdict
    if (m.notes) {
      const out = {};
      if (m.clubs.home.length && m.clubs.away.length)
        for (const k of Object.keys(CALLS)) if (k in m.prices) out[k] = jurors(m, k);
      process.stdout.write(JSON.stringify(out));
    } else process.stdout.write(JSON.stringify(hear(m)));
  });
}
module.exports = {hear, CALLS, jurors};
