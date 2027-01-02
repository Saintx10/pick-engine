// YOUR OWN SLIP: tap a price anywhere and that pick goes on it, one from each match. Kept on this phone until it is saved, sent or cleared.
import { store, names, odds, esc, icon, crest, when, plural, brief, setOn } from "./ui.js";
import { leg } from "./names.js";
import { ticketHTML } from "./ticket.js";
export const MOST = 15;                                      // as many as a slip can hold anywhere in Nod
let S = store.get("build", []); if (!Array.isArray(S)) S = [];
const keep = () => { store.set("build", S); setOn(S.map((x) => `${x[0]}.${x[1]}`)); };
const at = (b, id) => b.picks.find((p) => p.id === id), open = (p) => p && Date.parse(p.kickoff) > Date.now() + 6e4;

// what is on it now, at the prices of now. A match that has started, or a pick that is no longer offered, has left it.
export function legs(b) { const l = S.map(([id, bet, kept]) => { const p = at(b, id), x = open(p) && (leg(p, bet) || (kept && leg(p, p.bet) && { ...leg(p, p.bet), bet, ...kept })); return x && { p, l: x }; }).filter(Boolean); if (l.length !== S.length) { S = S.filter((s) => l.some((x) => x.l.id === s[0])); keep(); } return l.sort((x, y) => x.l.kickoff.localeCompare(y.l.kickoff)); }
export const slip = (b) => { const l = legs(b); return l.length ? { day: b.day, odds: l.reduce((a, x) => a * x.l.odds, 1), legs: l.map((x) => x.l) } : null; };
// puts a pick on, takes it off, or swaps it for the other one from the same match. Says what is worth saying.
export function tap(b, id, bet) {
  const p = at(b, id), was = S.find((x) => x[0] === id); if (!open(p) || !leg(p, bet)) return "That one has started";
  if (was?.[1] === bet) { S = S.filter((x) => x !== was); keep(); return ""; }
  if (!was && S.length >= MOST) return `${MOST} is the most a slip can hold`;
  const side = /^([xpb]\d+|s)$/.test(bet) && leg(p, bet); S = [...S.filter((x) => x !== was), side ? [id, bet, { say: side.say, odds: side.odds }] : [id, bet]]; keep();      // one of the other markets isn't on the card itself, so its words come along
  return was ? "Swapped. One pick from each match." : "";
}
export const off = (id) => { S = S.filter((x) => x[0] !== id); keep(); }, clear = () => { S = []; keep(); };
export const barHTML = (b) => { const s = slip(b); return s ? `<span>${plural(s.legs.length, "pick")} on your slip</span><b>${odds(s.odds)}</b>${icon.next}` : ""; };
export function sheetHTML(b) {
  const s = slip(b), shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`; if (!s) return `${shut}<h1>Your slip is empty</h1><p class="quiet">Tap a price on Today or under Matches to put that pick here.</p>`;
  return `${shut}<h1>Your slip</h1><p class="big">${odds(s.odds)}</p><ul class="panel mine">${legs(b).map(({ p, l }) => `<li><span class="what"><b>${esc(l.say)}</b><small>${crest(p, "h")}${esc(names(p)[0])} v ${crest(p, "a")}${esc(names(p)[1])}, ${when(p)}</small></span><span class="price">${odds(l.odds)}</span><button class="round" data-do="mine-off" data-id="${esc(l.id)}" aria-label="Take off ${esc(brief(p, l.say))}">${icon.shut}</button></li>`).join("")}</ul>
    <div class="acts three"><button class="btn" data-do="mine-save">Save</button><button class="btn quiet" data-do="send" data-mine="1">${icon.send}Send</button><button class="btn quiet" data-do="share" data-mine="1">${icon.share}Share</button></div>${ticketHTML(s.legs, `data-mine="1"`)}<p class="links"><button class="link" data-do="mine-clear">Clear it</button></p><p class="fine">Save it and Nod follows it for you, match by match, in History.</p>`;
}
keep();
