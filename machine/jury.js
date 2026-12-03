// The Jury (R6): how the Machine decides. Written in JavaScript.
//
// Inspired by 12 Angry Men. No models and no percentages. Every possible call on a
// match is put to seven jurors. Each has a different mentality and looks at a
// different kind of evidence, so they don't just repeat each other:
//
//   The Accountant   trusts the record at this ground: home club's last 6 at home, away club's last 6 away
//   The Form Reader  only the latest matters: each club's last 3 games, anywhere
//   The Skeptic      hunts for the one bad sign in the last 6 that could sink the call
//   The Historian    Juror 8: the last two times these clubs met (within three years)
//   The Traveller    legs: has the side we're backing had three days' rest?
//   The Doctor       the treatment room: is the side we're backing missing players?
//   The Crowd        the bookmakers' money: do they lean the same way?
//
// A juror with nothing to go on stays silent (abstains). A call is made only when
// nobody says no and at least three jurors spoke. One "no" hangs the jury: the
// call can be shown as a lean, never counted. Among the verdicts on a match, the
// Machine takes the shortest price that is still at least the floor (1.30).
//
// Input on stdin (JSON): {home, away, games: {hh, aa, ha, at}, meetings, quotes, rest,
//   out, floor, prices}. Games are [scored, conceded], oldest first, from the club's
//   own side. Meetings are [home club goals, away club goals, date], newest last.
// Output on stdout (JSON): {verdicts: [...], hung: {...} | null}

"use strict";

const LAST = 6;
const count = (g, f) => g.filter(([s, c]) => f(s, c)).length;
const last3 = g => g.slice(-3);
const won = (s, c) => s > c, lost = (s, c) => s < c, scored = s => s > 0, conceded = (s, c) => c > 0;
const goals = (min, max) => (s, c) => (min == null || s + c >= min) && (max == null || s + c <= max);
const both = (s, c) => s > 0 && c > 0;
const streak = (g, f) => { let best = 0, run = 0; for (const x of g) { run = f(...x) ? run + 1 : 0; best = Math.max(best, run); } return best; };

const SETTLE = {
  "double-chance-home-or-draw": (h, a) => h >= a,
  "double-chance-draw-or-away": (h, a) => a >= h,
  "1x2-home": (h, a) => h > a,
  "1x2-away": (h, a) => a > h,
  "over-under-over-1-5": (h, a) => h + a >= 2,
  "over-under-over-2-5": (h, a) => h + a >= 3,
  "over-under-under-2-5": (h, a) => h + a <= 2,
  "over-under-under-3-5": (h, a) => h + a <= 3,
  "gg-ng-yes": (h, a) => h > 0 && a > 0,
  "gg-ng-no": (h, a) => !(h > 0 && a > 0),
};

// who the call backs (for the Traveller and the Doctor); goals calls back nobody
const BACKS = {"double-chance-home-or-draw": "home", "1x2-home": "home",
               "double-chance-draw-or-away": "away", "1x2-away": "away"};

function jurors(m, cid) {
  const {home: H, away: A} = m, {hh, aa, ha, at} = m.games;
  const q = k => (m.quotes[k] || {}).median;
  const v = (juror, said, yes) => ({juror, said, yes});
  const J = {
    "double-chance-home-or-draw": () => [
      v("The Accountant", `${H} lost ${count(hh, lost)} of their last 6 at home; ${A} won ${count(aa, won)} of their last 6 away`,
        count(hh, lost) <= 1 && count(aa, won) <= 1),
      v("The Form Reader", `Last 3: ${H} lost ${count(last3(ha), lost)}, ${A} won ${count(last3(at), won)}`,
        count(last3(ha), lost) === 0 && count(last3(at), won) <= 1),
      v("The Skeptic", `${H} lost by 2+ at home ${count(hh, (s, c) => c - s >= 2)} times in their last 6`,
        count(hh, (s, c) => c - s >= 2) === 0),
    ],
    "double-chance-draw-or-away": () => [
      v("The Accountant", `${A} lost ${count(aa, lost)} of their last 6 away; ${H} won ${count(hh, won)} of their last 6 at home`,
        count(aa, lost) <= 1 && count(hh, won) <= 2),
      v("The Form Reader", `Last 3: ${A} lost ${count(last3(at), lost)}, ${H} won ${count(last3(ha), won)}`,
        count(last3(at), lost) === 0 && count(last3(ha), won) <= 1),
      v("The Skeptic", `${A} lost by 2+ away ${count(aa, (s, c) => c - s >= 2)} times in their last 6`,
        count(aa, (s, c) => c - s >= 2) === 0),
    ],
    "1x2-home": () => [
      v("The Accountant", `${H} won ${count(hh, won)} of their last 6 at home; ${A} lost ${count(aa, lost)} of their last 6 away`,
        count(hh, won) >= 4 && count(aa, lost) >= 3),
      v("The Form Reader", `Last 3: ${H} won ${count(last3(ha), won)}, ${A} won ${count(last3(at), won)}`,
        count(last3(ha), won) >= 2 && count(last3(at), won) === 0),
      v("The Skeptic", `${H}'s longest run without a home win in their last 6: ${streak(hh, (s, c) => s <= c)}`,
        streak(hh, (s, c) => s <= c) <= 1),
    ],
    "1x2-away": () => [
      v("The Accountant", `${A} won ${count(aa, won)} of their last 6 away; ${H} lost ${count(hh, lost)} of their last 6 at home`,
        count(aa, won) >= 4 && count(hh, lost) >= 3),
      v("The Form Reader", `Last 3: ${A} won ${count(last3(at), won)}, ${H} won ${count(last3(ha), won)}`,
        count(last3(at), won) >= 2 && count(last3(ha), won) === 0),
      v("The Skeptic", `${A}'s longest run without an away win in their last 6: ${streak(aa, (s, c) => s <= c)}`,
        streak(aa, (s, c) => s <= c) <= 1),
    ],
    "over-under-over-1-5": () => [
      v("The Accountant", `2+ goals in ${count(hh, goals(2))} of ${H}'s last 6 at home and ${count(aa, goals(2))} of ${A}'s last 6 away`,
        count(hh, goals(2)) >= 5 && count(aa, goals(2)) >= 5),
      v("The Form Reader", `2+ goals in ${count(last3(ha), goals(2)) + count(last3(at), goals(2))} of the two clubs' last 3 games each`,
        count(last3(ha), goals(2)) + count(last3(at), goals(2)) >= 5),
      v("The Skeptic", `0-0s in ${H}'s last 6 at home and ${A}'s last 6 away: ${count(hh, goals(null, 0)) + count(aa, goals(null, 0))}`,
        count(hh, goals(null, 0)) + count(aa, goals(null, 0)) === 0),
    ],
    "over-under-over-2-5": () => [
      v("The Accountant", `3+ goals in ${count(hh, goals(3))} of ${H}'s last 6 at home and ${count(aa, goals(3))} of ${A}'s last 6 away`,
        count(hh, goals(3)) >= 4 && count(aa, goals(3)) >= 4),
      v("The Form Reader", `3+ goals in ${count(last3(ha), goals(3))} of ${H}'s last 3 and ${count(last3(at), goals(3))} of ${A}'s last 3`,
        count(last3(ha), goals(3)) >= 2 && count(last3(at), goals(3)) >= 2),
      v("The Skeptic", `${H} failed to score at home ${count(hh, s => s === 0)} times, ${A} away ${count(aa, s => s === 0)} times, in their last 6`,
        count(hh, s => s === 0) <= 1 && count(aa, s => s === 0) <= 1),
    ],
    "over-under-under-2-5": () => [
      v("The Accountant", `2 goals or fewer in ${count(hh, goals(null, 2))} of ${H}'s last 6 at home and ${count(aa, goals(null, 2))} of ${A}'s last 6 away`,
        count(hh, goals(null, 2)) >= 4 && count(aa, goals(null, 2)) >= 4),
      v("The Form Reader", `2 goals or fewer in ${count(last3(ha), goals(null, 2))} of ${H}'s last 3 and ${count(last3(at), goals(null, 2))} of ${A}'s last 3`,
        count(last3(ha), goals(null, 2)) >= 2 && count(last3(at), goals(null, 2)) >= 2),
      v("The Skeptic", `Games with 4+ goals in ${H}'s last 6 at home and ${A}'s last 6 away: ${count(hh, goals(4)) + count(aa, goals(4))}`,
        count(hh, goals(4)) + count(aa, goals(4)) === 0),
    ],
    "over-under-under-3-5": () => [
      v("The Accountant", `3 goals or fewer in ${count(hh, goals(null, 3))} of ${H}'s last 6 at home and ${count(aa, goals(null, 3))} of ${A}'s last 6 away`,
        count(hh, goals(null, 3)) >= 5 && count(aa, goals(null, 3)) >= 5),
      v("The Form Reader", `4+ goals in ${count(last3(ha), goals(4)) + count(last3(at), goals(4))} of the two clubs' last 3 games each`,
        count(last3(ha), goals(4)) + count(last3(at), goals(4)) === 0),
      v("The Skeptic", `${H} scored 3+ at home ${count(hh, s => s >= 3)} times, ${A} away ${count(aa, s => s >= 3)} times, in their last 6`,
        count(hh, s => s >= 3) <= 1 && count(aa, s => s >= 3) <= 1),
    ],
    "gg-ng-yes": () => [
      v("The Accountant", `${H} scored in ${count(hh, scored)} of their last 6 at home; ${A} scored in ${count(aa, scored)} of their last 6 away`,
        count(hh, scored) >= 5 && count(aa, scored) >= 4),
      v("The Form Reader", `Both teams scored in ${count(last3(ha), both)} of ${H}'s last 3 and ${count(last3(at), both)} of ${A}'s last 3`,
        count(last3(ha), both) >= 2 && count(last3(at), both) >= 2),
      v("The Skeptic", `${H} conceded at home in ${count(hh, conceded)} of 6; ${A} conceded away in ${count(aa, conceded)} of 6`,
        count(hh, conceded) >= 4 && count(aa, conceded) >= 5),
    ],
    "gg-ng-no": () => [
      v("The Accountant", `${H} kept ${count(hh, (s, c) => c === 0)} clean sheets in their last 6 at home; ${A} failed to score in ${count(aa, s => s === 0)} of their last 6 away`,
        count(hh, (s, c) => c === 0) >= 3 && count(aa, s => s === 0) >= 3),
      v("The Form Reader", `Both teams scored in ${count(last3(ha), both)} of ${H}'s last 3 and ${count(last3(at), both)} of ${A}'s last 3`,
        count(last3(ha), both) <= 1 && count(last3(at), both) <= 1),
      v("The Skeptic", `${H}'s and ${A}'s longest runs of both teams scoring in their last 6: ${streak(hh, both)} and ${streak(aa, both)}`,
        streak(hh, both) <= 1 && streak(aa, both) <= 1),
    ],
  }[cid]();

  // The Historian (Juror 8): the last two meetings
  if (m.meetings.length) {
    const lostThen = m.meetings.filter(([h, a]) => !SETTLE[cid](h, a));
    J.push(v("The Historian", `Last ${m.meetings.length === 1 ? "meeting" : "two meetings"}: ` +
      m.meetings.map(([h, a, d]) => `${H} ${h}-${a} ${A} (${d})`).join(", "), lostThen.length === 0));
  } else J.push(v("The Historian", "These clubs haven't met in three years", null));

  const side = BACKS[cid], S = side === "home" ? H : A;
  // The Traveller: three days' rest for the side we're backing
  const rest = side ? (m.rest || {})[side] : null;
  J.push(v("The Traveller", side == null ? "Not a question of legs" : rest == null ? `No record of ${S}'s last game`
    : `${S} last played ${rest} days ago`, side == null || rest == null ? null : rest >= 3));
  // The Doctor: the side we're backing isn't missing more than two players, or more than the other side
  const out = m.out || {}, other = side === "home" ? "away" : "away" === side ? "home" : null;
  const news = side != null && out.home != null && out.away != null;   // only when someone reported team news
  J.push(v("The Doctor", !news ? (side == null ? "Not a question of who's missing" : "No team news yet")
    : `${S} missing ${out[side] || 0}, the other side ${out[other] || 0}`,
    !news ? null : (out[side] || 0) <= 2 || (out[side] || 0) <= (out[other] || 0)));
  // The Crowd: the bookmakers' 1X2 prices lean the same way
  const [qh, qa] = [q("1x2-home"), q("1x2-away")];
  const crowd = {"double-chance-home-or-draw": qh && qa ? [qh <= qa, `Bookmakers: ${H} ${qh}, ${A} ${qa}`] : null,
                 "1x2-home": qh && qa ? [qh < qa && qh < 2.0, `Bookmakers: ${H} ${qh}, ${A} ${qa}`] : null,
                 "double-chance-draw-or-away": qh && qa ? [qa <= qh, `Bookmakers: ${A} ${qa}, ${H} ${qh}`] : null,
                 "1x2-away": qh && qa ? [qa < qh && qa < 2.0, `Bookmakers: ${A} ${qa}, ${H} ${qh}`] : null}[cid];
  J.push(v("The Crowd", crowd ? crowd[1] : side == null ? "The bookmakers don't price this here" : "No bookmaker prices yet",
    crowd ? crowd[0] : null));
  return J;
}

function price(cid, m) {
  const med = k => (m.quotes[k] || {}).median;
  if (med(cid)) return [med(cid), true];
  const pair = {"double-chance-home-or-draw": ["1x2-home", "1x2-draw"], "double-chance-draw-or-away": ["1x2-draw", "1x2-away"]}[cid];
  if (pair && med(pair[0]) && med(pair[1])) return [Math.round(100 / (1 / med(pair[0]) + 1 / med(pair[1]))) / 100, true];
  return [m.prices[cid] || null, false];   // not quoted: the Machine's fair price, only to check the floor
}

function hear(m) {
  const {hh, aa, ha, at} = m.games;
  if (Math.min(hh.length, aa.length, ha.length, at.length) < LAST) return {verdicts: [], hung: null};
  const verdicts = [], hung = [];
  for (const cid of Object.keys(SETTLE)) {
    if (!(cid in m.prices)) continue;                  // a call the Machine can't grade
    const [p, booked] = price(cid, m);
    if (!p || p < m.floor) continue;
    const js = jurors(m, cid), no = js.filter(j => j.yes === false).length, spoke = js.filter(j => j.yes !== null).length;
    if (spoke < 3) continue;
    const call = {id: cid, price: p, booked, jury: js, verdict: no === 0 ? "unanimous" : `hung: ${no} against`};
    if (no === 0) verdicts.push(call); else if (no === 1) hung.push(call);
  }
  verdicts.sort((a, b) => a.price - b.price);
  hung.sort((a, b) => a.price - b.price);
  return {verdicts, hung: hung[0] || null};
}

if (require.main === module) {
  let s = "";
  process.stdin.on("data", d => s += d).on("end", () => {
    const input = JSON.parse(s);
    const out = Array.isArray(input) ? input.map(hear) : hear(input);
    process.stdout.write(JSON.stringify(out));
  });
}
module.exports = {hear, SETTLE};
