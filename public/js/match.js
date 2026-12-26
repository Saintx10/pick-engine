// Why a pick, and one match in full.
import { esc, time, odds, state, line, names, brief, icon } from "./ui.js";

const SITE = "https://www.sportybet.com/ng/sport/football/";
const won = (t) => t.match(/won (\d+), drew (\d+), lost (\d+)/)?.slice(1).join("-") || "";

// the brain's reasons, in as few words as they can bear. What it doesn't know how to shorten it leaves whole.
export function short(p, t) {
  t = brief(p, t); let g;
  if ((g = t.match(/^It (still )?rates (.+?) (above|below) the usual side/))) return esc(`${g[2]} ${g[3] === "above" ? (g[1] ? "better than their form" : "in good shape") : g[1] ? "worse than their form" : "struggling"}`);
  if ((g = t.match(/^How (.+?) play: they (.+)$/))) return esc(`${g[1]} ${g[2].replace(/ \([^)]*\)/g, "").split(/, | and /)[0]}`);
  if (/^It has seen many matches like this/.test(t)) return "Matches like this usually go this way";
  if (/^The bookmakers see it the same/.test(t)) return "Bookmakers agree";
  if (/^The bookmakers are less/.test(t)) return "Bookmakers doubt it";
  if ((g = t.match(/^The table: .+? are (\d+\w+) .*; .+? are (\d+\w+) /))) return `${g[1]} plays ${g[2]}`;
  if ((g = t.match(/^Rest: .+? (\d+) days ago, .+? (\d+) days ago/))) return `${g[1]} days' rest against ${g[2]}`;
  return esc(t);
}
const reasons = (p, n) => `<ul class="why">${p.why.slice(0, n).map((t) => `<li class="for"><span class="hide">For: </span>${short(p, t)}</li>`).join("")}${p.against.slice(0, 2).map((t) => `<li class="but"><span class="hide">Against: </span>${short(p, t)}</li>`).join("")}</ul>`;
const site = (p) => (state(p) === "before" && p.site_path ? `<a class="btn" href="${SITE}${esc(encodeURI(p.site_path))}" target="_blank" rel="noopener">Open SportyBet</a>` : "");

// what a line opens to
export function peek(p, bet) {
  return `${!bet || bet === p.bet ? reasons(p, 3) : ""}${p.late?.stands && state(p) === "before" ? `<p class="soft">Line-ups are out. It still stands.</p>` : ""}<p class="acts">${site(p)}<a class="btn quiet" href="#/match/${esc(p.id)}/${esc(bet || p.bet)}">The match</a></p>`;
}

export function match(p, board, bet) {
  const c = (bet && bet !== p.bet && p.claims?.find((x) => x.bet === bet)) || null, s = state({ kickoff: p.kickoff, result: c ? c.result : p.result }), b = c?.bet || p.bet;
  const [H, A] = names(p), h = p.clubs?.h, a = p.clubs?.a, out = (k) => (p.missing?.[k] || []).filter((m) => !/on the bench/.test(m.why)).slice(0, 4).map((m) => m.name.split(" ").slice(-1)[0]).join(", ");
  const place = (x) => x?.now?.match(/^\d+\w\w/)?.[0] || "", style = (x) => x?.how_they_play?.[0]?.replace(/ \([^)]*\)/, "") || "";
  const rows = [["Place", place(h), place(a)], ["Home and away", won(h?.how_they_fare?.at_home || ""), won(a?.how_they_fare?.away || "")], ["Scoring first", won(h?.how_they_fare?.after_scoring_first || ""), won(a?.how_they_fare?.after_scoring_first || "")], ["Style", style(h), style(a)], ["Manager", h?.manager, a?.manager], ["Out", out("h"), out("a")]].filter((r) => r[1] || r[2]);
  const others = (p.claims || []).filter((x) => x.bet !== b && x.odds >= 1.3).slice(0, 6), where = board.markets?.[c ? c.market[0] : p.market.id];
  return `<article class="full"><button class="round back" data-back aria-label="Back">${icon.back}</button>
    <h1 tabindex="-1">${esc(brief(p, c?.say ?? p.pick))}</h1>
    <p class="soft">${esc(H)} v ${esc(A)}<br>${esc(p.league)}, ${time(p.kickoff)}${where ? `<br>Market: ${esc(where)}` : ""}</p>
    ${p.late && !c && !p.late.stands ? `<p class="now">The line-ups changed its mind. Now ${esc(brief(p, p.late.now_says))}.</p>` : ""}
    <p class="acts">${s === "before" ? site(p) : ""}</p>
    ${c ? "" : reasons(p, 5)}
    ${rows.length ? `<table><thead><tr><th scope="col">${esc(H)}</th><td></td><th scope="col">${esc(A)}</th></tr></thead><tbody>${rows.map(([n, x, y]) => `<tr><td>${esc(x || "–")}</td><th scope="row">${n}</th><td>${esc(y || "–")}</td></tr>`).join("")}</tbody></table>` : ""}
    ${others.length ? `<h2>Also good here</h2><ul class="list">${others.map((x) => line(p, { ...x, result: x.result ?? null })).join("")}</ul>` : ""}</article>`;
}
