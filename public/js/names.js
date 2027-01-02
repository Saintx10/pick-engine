// The names people use: "Man City", not "Manchester City FC". The betting site writes them that way in its addresses. Used by the app and the server alike.
const trim = (n) => n.replace(/\b(AFC|FC|CF|SC|MFC)\b/g, "").replace(/\s+/g, " ").trim();
export function names(p) {
  if (p.short_h) return [p.short_h, p.short_a];
  const s = p.site_path?.split("/").at(-2)?.split("_vs_").map((x) => trim(x.replace(/_/g, " ")));
  return s?.length === 2 && s[0] && s[1] ? s : [trim(p.home), trim(p.away)];
}
export const brief = (p, text) => { const [h, a] = names(p); return text.replaceAll(p.home, h).replaceAll(p.away, a); };
// An answer to one of the site's own questions, said so that it stands on its own: which part of the match, and what is being counted, are always in it.
// "1st Half - Handicap" and "Derby County (+0.5)" is "Derby County (+0.5) in the first half": without that, a draw at the end looks like a pick that landed
const PART = { half: "half", quarter: "quarter", period: "period", set: "set" }, NTH = { 1: "first", 2: "second", 3: "third", 4: "fourth" }, UNIT = { football: "goals", hockey: "goals", basketball: "points", gridiron: "points", rugby: "points", tennis: "games" };
export function told(n, say, sport) {
  let w = "", r = n.replace(/^(\d)(?:st|nd|rd|th) (half|quarter|period|set)\b(?! score|\/)\s*-?\s*/i, (_, k, p) => { w = ` in the ${NTH[k]} ${PART[p.toLowerCase()]}`; return ""; }).replace(/,? normal time$/i, () => { w ||= " in normal time"; return ""; }).replace(/^\((.*)\)$/, "$1").trim(); const t = r.toLowerCase();
  if (/^handicap$/.test(t) && / \([+-]?0(\.0)?\)$/.test(say)) return `${say.replace(/ \([^)]*\)$/, "")} to win${w}, draw no bet`;
  const pair = /^(?:(.+) )?odd\/even$/i.exec(r); if (pair && /^(odd|even)$/i.test(say)) return `An ${say.toLowerCase()} number of ${UNIT[sport] || "goals"}${pair[1] ? ` for ${pair[1]}` : ""}${w}`;
  if (/^(game |set )?handicap( x:y)?$/.test(t)) return `${say}${t.startsWith("set") ? " in sets" : ""}${w}`;
  if (/^(result|winner)$/.test(t)) return /^draw$/i.test(say) ? `Draw${w}` : `${say} to win${w}`; if (/^draw no bet$/.test(t)) return `${say} to win${w}, draw no bet`; if (/^double chance$/.test(t)) return `${say}${w}`;
  // a total: of whom, of what
  if (/^(over|under) [\d.]+$/i.test(say)) {
    const [, whom = "", what] = /^()(corners|bookings) - total$/i.exec(r) || /^(?:(.+) )?(shots on target|shots|fouls) total$/i.exec(r) || /^(?:(.+?) )?total(?: (corners|bookings|games|goals|points))?$/i.exec(r) || [, null];
    if (whom != null) return `${whom ? `${whom} ${say.toLowerCase()}` : say} ${(what || UNIT[sport] || "goals").toLowerCase()}${w}`;
  }
  return `${r[0]?.toUpperCase() || ""}${r.slice(1)}: ${say}${w}`;
}
// one line of a slip, as it is kept
// `more`: what Nod says beside its pick (every other market, the players, the exact score), under short names: x3, p1, s
const beside = (p, bet, more) => { const m = more || p.more, [, k, i] = /^([xpb])(\d+)$/.exec(bet) || []; if (bet === "s") return m?.s && { bet, say: `${p.sport === "tennis" ? "Sets" : "Score"} ${m.s.key ? m.s.key[2].replace(":", "-") : p.score}${m.score?.ot ? " in normal time" : ""}`, odds: m.s.odds, result: m.s.r }; const q = k && (k === "b" ? m?.b || p.boom : m?.[k === "x" ? "m" : "p"])?.[+i]; return q && { bet, say: k === "p" ? q.say : told(q.n, q.say, p.sport), odds: q.odds, result: q.r }; };
export const offer = (p, bet) => p.claims?.find((x) => x.bet === bet) || (/^([xpb]\d+|s)$/.test(bet) ? beside(p, bet) : null);
export function leg(p, bet, more) {
  const c = p.claims?.find((x) => x.bet === bet) || (p.bet === bet ? { bet, say: p.pick, odds: p.odds } : beside(p, bet, more)), [home, away] = names(p);
  return c && { id: p.id, bet, say: brief(p, c.say), odds: c.odds, home, away, kickoff: p.kickoff, sport: p.sport, logo_h: p.logo_h, logo_a: p.logo_a };
}
