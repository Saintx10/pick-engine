// One match: the score, the pick, why, the two sides, what else is good in it.
import { esc, time, odds, stand, still, names, brief, icon, live, crest, when, canAdd, tapped } from "./ui.js";

const SITE = "https://www.sportybet.com/ng/sport/", WAY = { football: "football", basketball: "basketball", hockey: "iceHockey", gridiron: "americanFootball", tennis: "tennis", rugby: "rugby" }, won = (t) => t?.match(/won (\d+), drew (\d+), lost (\d+)/)?.slice(1).join("-") || "";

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

// the market's name on the site, with the teams put in: "Competitor1 total" says nothing to anyone
const shelf = (n, two) => (n && two ? n.replace(/competitor ?1|\bHome\b/i, two[0]).replace(/competitor ?2|\bAway\b/i, two[1]).replace(/\bxth\b/i, "1st").replace("Current Set Winner", "1st set - winner") : n);

export function match(p, bet, board) {
  const c = (bet && bet !== p.bet && p.claims?.find((x) => x.bet === bet)) || null, b = c?.bet || p.bet, s = stand(p, b, c ? c.result : p.result), f = live[p.id], [H, A] = names(p), h = p.clubs?.h, a = p.clubs?.a;
  const out = (k) => (p.missing?.[k] || []).filter((m) => !/on the bench/.test(m.why)).slice(0, 4).map((m) => m.name.split(" ").at(-1)).join(", "), place = (x) => x?.now?.match(/^\d+\w\w/)?.[0] || "";
  const now = f && f.state !== "pre" && f.cards ? [["Corners", f.corners], ["Bookings", f.cards], ["On target", f.sot]].filter((r) => r[1]).map(([n, x]) => [n, x[0], x[1]]) : [];
  const other = p.sport && p.sport !== "football", [x, y] = p.sides || [], five = (z) => (z?.last?.length ? { html: `<span class="five" role="img" aria-label="${z.last.map((w) => (w === "W" ? "won" : "lost")).join(", ")}">${z.last.map((w) => `<i${w === "W" ? "" : ' class="lost"'}></i>`).join("")}</span>` } : "");
  if (other && p.sport !== "rugby" && f && f.state !== "pre") f.per[0].forEach((v, i) => now.push([p.sport === "tennis" ? `Set ${i + 1}` : i >= (p.sport === "hockey" ? 3 : 4) ? "Overtime" : `${p.sport === "hockey" ? "Period" : "Quarter"} ${i + 1}`, v, f.per[1][i]]));
  const about = other ? [["This season", x?.won, y?.won], ...(p.sport === "tennis" ? [] : [["Home and away", x?.home, y?.away]]), ["Last five", five(x), five(y)], ["Out", out("h"), out("a")]].filter((r) => r[1] || r[2]) : [["Place", place(h), place(a)], ["Home and away", won(h?.how_they_fare?.at_home), won(a?.how_they_fare?.away)], ["Manager", h?.manager, a?.manager], ["Out", out("h"), out("a")]].filter((r) => r[1] || r[2]);
  const cell = (v) => (v?.html ? v.html : esc(v === "" || v == null ? "–" : v));
  const table = (rows) => `<dl class="sides">${rows.map(([n, x, y]) => `<div><dd>${cell(x)}</dd><dt>${n}</dt><dd>${cell(y)}</dd></div>`).join("")}</dl>`;
  const id = c ? c.market[0] : p.market?.id, where = shelf(board.markets?.[other ? `${p.sport}:${id}` : id], other && [H, A]), others = (p.claims || []).filter((x) => x.bet !== b && x.odds >= 1.3).slice(0, 6), why = c ? "" : `${p.why.slice(0, 4).map((t) => `<li>${short(p, t)}</li>`).join("")}${p.against.slice(0, 2).map((t) => `<li class="but">${short(p, t)}</li>`).join("")}`;
  return `<div class="page match"><div class="col"><p class="quiet where">${icon[p.sport || "football"]}${esc(p.league)}, ${when(p)}</p>
      <div class="score"><h2>${crest(p, "h", "large")}${esc(H)}</h2><b>${s.score ? esc(s.score) : "v"}</b><h2>${crest(p, "a", "large")}${esc(A)}</h2></div>
      <section class="panel pickbox ${s.tone}"><p class="state ${s.tone}${s.on && !s.over ? " on" : ""}">${esc(s.word === time(p.kickoff) ? "Not started" : s.word)}</p><h1 tabindex="-1">${esc(brief(p, c?.say ?? p.pick))}</h1><p class="big">${odds(c?.odds ?? p.odds)}</p></section>
      ${canAdd(p, s) ? `<button class="btn" data-do="add" data-id="${esc(p.id)}" data-bet="${esc(b)}" data-v="${esc(`${p.id}.${b}`)}" aria-pressed="${tapped(p, b)}">${tapped(p, b) ? "On your slip" : "Add to my slip"}</button>` : ""}
      ${!s.over && !s.on && p.site_path ? `<a class="btn quiet" href="${SITE}${WAY[p.sport || "football"]}/${esc(encodeURI(p.site_path))}" target="_blank" rel="noopener">Open on SportyBet</a>${where ? `<p class="quiet where">Market: ${esc(where)}</p>` : ""}` : ""}
      ${now.length ? `<h3>${f.state === "in" ? "Now" : "The match"}</h3>${table(now)}` : ""}</div>
    <div class="col">${why ? `<h3>Why</h3><ul class="why">${why}</ul>` : ""}${about.length ? `<h3>The sides</h3>${table(about)}` : ""}
      ${others.length ? `<h3>Also good here</h3><ul class="panel list">${others.map((x) => still(p, x)).join("")}</ul>` : ""}</div></div>`;
}
