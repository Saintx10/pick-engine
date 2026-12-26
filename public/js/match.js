// One match: the pick, why, what speaks against it, both clubs, and what else the brain stands behind.
import { esc, time, odds, state, score } from "./ui.js";

const SITE = "https://www.sportybet.com/ng/sport/football/";
const lines = (x) => `<ul class="say">${x.map((t) => `<li>${esc(t.replace(/^It /, "Nod "))}.</li>`).join("")}</ul>`;
const nice = (d) => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });

function club(name, c, missing, watch) {
  if (!c && !missing?.length) return "";
  const t = [];
  if (c?.now) t.push(c.now + ".");
  if (c?.manager) t.push(`Managed by ${c.manager}${c.in_charge_since ? ` since ${nice(c.in_charge_since)}` : ""}.`);
  if (c?.how_they_play?.length) t.push(`They ${c.how_they_play.slice(0, 3).map((s) => s.replace(/ \((\w+) in the league for it\)/, (_, n) => (n === "1st" ? " more than anyone in the league" : ""))).join(", ").replace(/, ([^,]*)$/, " and $1")}.`);
  const f = c?.how_they_fare;
  if (f) t.push(`At home: ${f.at_home}. Away: ${f.away}.`);
  if (watch) t.push(`Watch ${watch}.`);
  if (missing?.length) t.push(`Missing: ${missing.slice(0, 6).map((m) => `${m.name} (${m.why.replace(/ - .*/, "").toLowerCase()})`).join(", ")}.`);
  return `<div class="club"><h3>${esc(name)}</h3>${t.map((x) => `<p>${esc(x)}</p>`).join("")}</div>`;
}

export function match(p, board, bet) {
  const c = (bet && p.claims?.find((x) => x.bet === bet)) || null, mine = !c || c.bet === p.bet, s = state(c && !mine ? { kickoff: p.kickoff, result: c.result } : p);
  const say = c?.say ?? p.pick, price = c?.odds ?? p.odds, id = c ? c.market[0] : p.market.id, line = (c ? c.market[1] : p.market.line || "").replace(/^\w+=/, "").replace("goalnr", "");
  const status = { before: `Kicks off at ${time(p.kickoff)}.`, on: "Being played now.", wait: "Played. Waiting for the numbers to mark it.", won: "Landed.", lost: "Missed.", void: "Called off." }[s];
  const others = (p.claims || []).filter((x) => x.bet !== (c?.bet ?? p.bet) && x.odds >= 1.3).slice(0, 8), where = board.markets?.[id];
  const late = p.late && (p.late.stands ? `<p class="quiet">Checked again at ${time(p.late.at)} with the real line-ups. It still stands.</p>` : `<p class="note">The line-ups came out and changed its mind. It now says ${esc(p.late.now_says)}.</p>`);
  return `<button class="shut" data-shut>Back</button>
    <h1 id="match-pick">${esc(say)}</h1>
    <p class="fix"><b>${esc(p.home)} v ${esc(p.away)}</b><br>${esc(p.league)}. ${status}${p.final ? ` It finished ${score(p.final)}.` : ""}</p>
    ${price ? `<p>${s === "before" ? "On sale at" : "It was on sale at"} <b>${odds(price)}</b>.</p>` : ""}
    ${late || ""}
    ${mine ? `${p.why.length ? `<h2>Why</h2>${lines(p.why)}` : ""}${p.against.length ? `<h2>What speaks against it</h2>${lines(p.against)}` : ""}
      ${p.changes_if.length ? `<h2>What would change its mind</h2>${lines(p.changes_if.map((x) => `If ${x}`))}` : ""}`
      : `<p class="quiet" style="margin-top:1rem">Nod's first choice in this match is ${esc(p.pick)}. It stands behind this one too.</p>`}
    ${s === "before" && p.site_path ? `<a class="go" href="${SITE}${esc(encodeURI(p.site_path))}" target="_blank" rel="noopener">Open this match on SportyBet</a>${where ? `<p class="quiet" style="margin-top:.625rem">Look for “${esc(where)}”${/^[\d.]+$/.test(line) ? `, line ${esc(line)}` : ""}. Prices move, so check it before you play.</p>` : ""}` : ""}
    <h2>The clubs</h2>${club(p.home, p.clubs?.h, p.missing?.h, p.watch?.h)}${club(p.away, p.clubs?.a, p.missing?.a, p.watch?.a)}
    ${others.length ? `<h2>${s === "before" ? "Nod also stands behind" : "Nod also stood behind"}</h2><ul class="also">${others.map((x) => `<li><span>${esc(x.say)}</span><b>${odds(x.odds)}</b></li>`).join("")}</ul>` : ""}`;
}
