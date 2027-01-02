// A BOOKING CODE: the whole slip on SportyBet in one tap. Nod asks for it (people/codes.js); placing it, or not, is up to you, over there.
import { esc, icon, odds, plural } from "./ui.js";
const held = new Map(), open = (l) => Date.parse(l.kickoff) > Date.now() + 9e4;          // codes already asked for, while the app is open
export const sold = (legs) => (legs || []).some(open);
export const ticketHTML = (legs, data, more = "quiet") => (sold(legs) ? `<button class="btn code_ ${more}" data-do="ticket" ${data}>${icon.slips}Get the SportyBet code</button>` : "");
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`;
export async function ticket(s, sheet) {
  const legs = s.legs.map((l) => [l.id, l.bet]), key = legs.map((x) => x.join(".")).sort().join(), was = held.get(key), fresh = was && Date.now() - was.at < 9e5;
  if (!fresh) sheet(`${shut}<h1>Your SportyBet code</h1><div class="bone" style="height:7rem;margin:1rem 0"></div><p class="quiet" role="status">Asking SportyBet...</p>`, "ticket_");
  let x = fresh && was; if (!x) try { const r = await fetch("/api/ticket", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ legs }) }), j = await r.json(); x = r.ok ? j : { wrong: j.error }; } catch { x = { wrong: "You're offline. Try again when you're back." }; }
  if (x.code && !fresh) held.set(key, { ...x, at: Date.now() }); const e = document.querySelector("#sheet"); if (!fresh && !e?.classList.contains("ticket_")) return;      // closed in the meantime
  sheet(x.wrong ? `${shut}<h1>No code yet</h1><p class="quiet">${esc(x.wrong)}</p><button class="btn" data-do="shut">OK</button>`
    : `${shut}<h1>Your SportyBet code</h1><p class="ticket__"><b>${esc(x.code)}</b><span>${plural(x.n, "match", "matches")}${x.gone ? "" : ` at about ${odds(s.odds)}`}</span></p>${x.gone ? `<p class="truth">${plural(x.gone, "match", "matches")} left out: started, or not sold on SportyBet.</p>` : ""}<a class="btn" href="${esc(x.url)}" target="_blank" rel="noopener">Open it on SportyBet</a><button class="btn quiet" data-do="copy" data-v="${esc(x.code)}" style="margin-top:.5rem">${icon.copy}Copy the code</button><p class="fine">Prices move, so look it over before you place it. 18+. Only stake what you can lose.</p>`, "ticket_");
}
