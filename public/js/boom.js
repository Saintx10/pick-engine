// BOOM: any odds, from the prices that are closest to fair. The brain reads every question of every match and keeps the best paid answers (brain/boom.py, boom.json);
// here they are put together: of all the ways to come to the odds asked for, the one that gives the least away, which is also the likeliest one to land.
import { esc, line, odds, plural, stand, store, icon, mixed, toast } from "./ui.js";
import { cut, sorts, kindHTML, none, about, dial, turn, only } from "./tailor.js";
import { leg, offer } from "./names.js";
import { ticketHTML } from "./ticket.js";
import { keepSlip, nothing, slipKey } from "./screens.js";

const B = { odds: 0, legs: 0, each: 0, slip: null }, QUICK = [2, 3, 5, 10, 20, 50, 100, 500]; let X = null;      // nothing is chosen until you choose
// boom.json beside the matches it is about, so a pick of Boom's is known wherever a pick is shown
export function lay(board, x) { X = x?.day === board.day ? x : null; for (const p of board.picks) p.boom = X?.m[p.id]; }
const claims = (p) => p.boom.map((q, i) => ({ ...offer(p, `b${i}`), fair: q.fair, weight: Math.round(-1000 * Math.log(q.odds / q.fair)), result: q.r || (q.gone ? "gone" : null) }));
const stall = (b) => only(b.picks, sorts.get()).filter((p) => p.boom).map((p) => ({ ...p, claims: claims(p) }));
const how = () => ({ ...(B.legs ? { legs: B.legs } : {}), ...(B.each ? { each: B.each } : {}) });
function made(b) {
  if (!B.odds || !sorts.any()) return null; const l = stall(b); let best = null;
  for (const loose of B.each ? [0, 1, 2] : [0]) { const s = cut(l, B.odds, Date.now(), { ...how(), loose }); if (!best || (best.far && (!s.far || s.legs.length > best.legs.length))) best = s; if (!best.far) break; }
  return best;
}
// one in how many slips like this lands, if the prices are right about the matches. Counted, never promised
const often = (s) => { const n = s.legs.reduce((a, { c }) => a * c.fair, 1); return n < 3.3 ? `about ${Math.min(9, Math.round(10 / n))} times in 10` : `about 1 time in ${Math.round(n).toLocaleString("en-NG")}`; };
const asSlip = (b) => ({ day: b.day, odds: B.slip.odds, legs: B.slip.legs.map(({ m, c }) => leg(m, c.bet)) });
const live = (b) => b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3);

function five(b) {
  const l = (X?.five || []).map((z) => { const p = b.picks.find((y) => y.id === z.id), c = p?.boom && offer(p, z.bet); return c && { p, c: { ...c, odds: z.odds, fair: p.boom[+z.bet.slice(1)].fair, result: c.result ?? null } }; }).filter(Boolean); if (!l.length) return "";
  const done = X.done.filter((x) => x.result !== "void"), won = done.filter((x) => x.result === "won").length;
  return `<h2 class="head">Best paid today<span class="quiet">${done.length ? `${won} landed, ${done.length - won} missed` : ""}</span></h2><ul class="panel list">${l.map(({ p, c }) => line(p, c, mixed(l.map((x) => x.p)), true)).join("")}</ul><p class="quiet note">Fair is what it should pay. The closer the price, the less the bookie keeps.</p>`;
}
export function html(b) {
  const s = B.slip, rest = `<div class="paid_">${five(b)}</div>`;
  if (!live(b)) return nothing("All played", "New matches at midnight") + rest; if (!b.picks.some((p) => p.boom)) return nothing("Reading the prices", "Back in a few minutes");
  if (!s) return (B.odds ? nothing("Which sport?", "Tap one or more, and Boom finds it.") : nothing("Any odds you like", "Boom looks through every price on every match for the ones the bookie keeps least of.")) + rest;
  if (!s.legs.length) return nothing(...none()) + rest;
  const kept = store.get("slips", []).some((x) => slipKey(x) === slipKey(asSlip(b))), short = B.legs && s.legs.length < B.legs;
  return `<h2 class="head boom_">${s.far ? "The closest it gets" : plural(s.legs.length, "match", "matches")}<b><number-flow id="total" data-value="${s.odds}"></number-flow></b></h2><p class="quiet note">${short ? `Only ${plural(s.legs.length, "match", "matches")} left for that. ` : ""}A slip like this lands ${often(s)}.</p>
    <ul class="panel list">${s.legs.map(({ m, c }) => line(m, c, mixed(s.legs.map((l) => l.m)))).join("")}</ul>
    <div class="acts three"><button class="btn" data-keep${kept ? " disabled" : ""}>${kept ? "Saved" : "Save"}</button><button class="btn quiet" data-do="send">${icon.send}Send</button><button class="btn quiet" data-do="share">${icon.share}Share</button></div>${ticketHTML(asSlip(b).legs, "")}${rest}`;
}
const say = () => { const e = B.each.toFixed(2), n = plural(B.legs, "match", "matches"); return B.legs && B.each ? `${n}, each ${e} or a little more.` : B.legs ? `${B.legs === 1 ? "One match, at the odds you typed" : n}.` : B.each ? (B.odds ? `About ${plural(about(B.odds, B.each), "match", "matches")}, each ${e} or a little more.` : `Each ${e} or a little more. Now your odds.`) : "Leave these and Boom chooses. Want one match only? Set it to 1."; };
export const fineHTML = () => `${dial("fine-legs", "Matches", B.legs || "", "Any", B.legs > 0, B.legs < 15)}${dial("fine-each", "Each one pays", B.each ? B.each.toFixed(2) : "", "Any", B.each > 0, B.each < 5)}<p>${say()}</p>`;
export function boom(b) {
  if (!B.slip) B.slip = made(b);
  return `<div class="page duo-col"><div class="col stick"><div class="ask"><canvas data-orb="wait" aria-hidden="true"></canvas><i class="bang_${B.odds ? " on" : ""}"></i><label><span class="hide">The odds you want</span><input id="odds" inputmode="decimal" enterkeyhint="done" autocomplete="off" maxlength="7" placeholder="7.5" value="${B.odds || ""}"><span class="pen_">${icon.pen}Type any odds</span></label></div>
    <div class="quick" role="group" aria-label="Quick odds">${QUICK.map((n) => `<button data-odds="${n}" aria-pressed="${B.odds === n}">${n}</button>`).join("")}</div>${kindHTML()}<section class="panel shape_" id="fine" aria-label="How many matches, and what each one pays">${fineHTML()}</section></div><div class="col" id="cut" aria-live="polite">${html(b)}</div></div>`;
}
export const boomDoes = {
  html, fineHTML, value: () => B.odds, has: () => !!B.slip?.legs.length, slip: asSlip, fresh() { B.slip = null; },
  odds(b, v) { const n = typeof v === "number" ? v : parseFloat(String(v).replace(/,/g, ".").replace(/[^\d.]/g, "")); if (!(n >= 1.3)) return false; B.odds = Math.min(n, 1e5); if (B.legs && B.each) B.legs = 0; B.slip = made(b); return true; },
  fine(b, k, d) { turn(B, k, d, 15, 0); B.slip = B.odds ? made(b) : null; }, kind(b, k) { sorts.flip(k); B.slip = made(b); }, keep: (b) => keepSlip(asSlip(b)),
};
