// One match. Solid dots speak for the pick, hollow ones against it.
import { esc, time, odds, state, pick, names, brief, icon } from "./ui.js";
import { shape, read } from "./shape.js";

const SITE = "https://www.sportybet.com/ng/sport/football/";
const form = (t) => { const g = t.match(/won (\d+), drew (\d+), lost (\d+)/); return g ? `<span class="form" role="img" aria-label="Last matches: won ${g[1]}, drew ${g[2]}, lost ${g[3]}">${"<i class='dot won'></i>".repeat(g[1])}${"<i class='dot half'></i>".repeat(g[2])}${"<i class='dot lost'></i>".repeat(g[3])}</span>` : ""; };

// the brain's reasons, in as few words as they can bear. What it doesn't know how to shorten it leaves whole.
export function short(p, t) {
  t = brief(p, t); let g;
  if ((g = t.match(/^It (still )?rates (.+?) (above|below) the usual side/))) return `${esc(g[2])} ${g[3] === "above" ? (g[1] ? "better than their form" : "strong") : g[1] ? "worse than their form" : "weak"} ${form(t)}`;
  if ((g = t.match(/^How (.+?) play: they (.+)$/))) return `${esc(g[1])} ${esc(g[2].replace(/ \([^)]*\)/g, "").split(/, | and /)[0])}`;
  if (/^It has seen many matches like this/.test(t)) return "Matches like this usually go this way";
  if (/^The bookmakers see it the same/.test(t)) return "Bookmakers agree";
  if (/^The bookmakers are less/.test(t)) return "Bookmakers doubt it";
  if ((g = t.match(/^The table: .+? are (\d+\w+) .*; .+? are (\d+\w+) /))) return `${g[1]} plays ${g[2]}`;
  if ((g = t.match(/^Rest: .+? (\d+) days ago, .+? (\d+) days ago/))) return `${g[1]} days' rest against ${g[2]}`;
  return esc(t);
}

function side(p, k, i) {
  const c = p.clubs?.[k], out = (p.missing?.[k] || []).filter((m) => !/on the bench/.test(m.why)).slice(0, 4), f = c?.how_they_fare;
  const at = f && (i ? f.away : f.at_home), place = c?.now?.match(/^\d+\w\w/)?.[0];
  return `<div><h2>${esc(names(p)[i])}</h2>${place ? `<p class="big">${place}</p>` : ""}${at ? `<p>${i ? "Away" : "Home"}<br>${esc(at.replace(/won (\d+), drew (\d+), lost (\d+)/, "$1 won, $2 drawn, $3 lost"))}</p>` : ""}
    ${c?.manager ? `<p>${esc(c.manager)}</p>` : ""}${out.length ? `<p>Out<br>${out.map((m) => esc(m.name)).join(", ")}</p>` : ""}</div>`;
}

export function match(p, board, bet) {
  const c = (bet && bet !== p.bet && p.claims?.find((x) => x.bet === bet)) || null, res = c ? c.result : p.result, s = state({ kickoff: p.kickoff, result: res }), b = c?.bet || p.bet;
  const id = c ? c.market[0] : p.market.id, where = board.markets?.[id], price = c?.odds ?? p.odds;
  const says = (x, k) => x.map((t) => `<li><i class="dot ${k}" role="img" aria-label="${k === "won" ? "For" : "Against"}"></i><span>${short(p, t)}</span></li>`).join("");
  const others = (p.claims || []).filter((x) => x.bet !== b && x.odds >= 1.3).slice(0, 6), late = p.late && !c;
  return `<button class="round shut" data-shut aria-label="Back">${icon.shut}</button>
    <div class="art ${read(b).half ? "halved" : ""}">${shape(b, s === "lost")}</div>
    <div class="tell">
    <h1 id="match-pick" tabindex="-1">${esc(brief(p, c?.say ?? p.pick))}</h1>
    <p class="fix">${names(p).map(esc).join(" v ")}</p>
    <p class="facts"><span>${p.final ? esc(p.final) : time(p.kickoff)}</span><b>${odds(price)}</b>${{ won: "<span>Landed</span>", lost: "<span>Missed</span>", void: "<span>Called off</span>", on: "<span>Playing</span>" }[s] || ""}</p>
    ${late ? (p.late.stands ? `<p class="quiet">Line-ups checked, still on</p>` : `<p class="note">Line-ups changed its mind: ${esc(brief(p, p.late.now_says))}</p>`) : ""}
    ${s === "before" && p.site_path ? `<a class="go" href="${SITE}${esc(encodeURI(p.site_path))}" target="_blank" rel="noopener">Open on SportyBet</a>${where ? `<p class="quiet">Market: ${esc(where)}</p>` : ""}` : ""}
    ${c ? "" : `<ul class="why">${says(p.why.slice(0, 5), "won")}${says(p.against.slice(0, 3), "lost")}</ul>`}
    <div class="clubs">${side(p, "h", 0)}${side(p, "a", 1)}</div>
    ${others.length ? `<h2>Also good</h2><div class="wall small">${others.map((x) => `<div>${pick(p, { ...x, result: x.result ?? null })}</div>`).join("")}</div>` : ""}</div>`;
}
