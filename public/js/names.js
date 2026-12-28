// The names people use: "Man City", not "Manchester City FC". The betting site writes them that way in its addresses. Used by the app and the server alike.
const trim = (n) => n.replace(/\b(AFC|FC|CF|SC|MFC)\b/g, "").replace(/\s+/g, " ").trim();
export function names(p) {
  if (p.short_h) return [p.short_h, p.short_a];
  const s = p.site_path?.split("/").at(-2)?.split("_vs_").map((x) => trim(x.replace(/_/g, " ")));
  return s?.length === 2 && s[0] && s[1] ? s : [trim(p.home), trim(p.away)];
}
export const brief = (p, text) => { const [h, a] = names(p); return text.replaceAll(p.home, h).replaceAll(p.away, a); };
// one line of a slip, as it is kept
export function leg(p, bet) {
  const c = p.claims?.find((x) => x.bet === bet) || (p.bet === bet ? { bet, say: p.pick, odds: p.odds } : null), [home, away] = names(p);
  return c && { id: p.id, bet, say: brief(p, c.say), odds: c.odds, home, away, kickoff: p.kickoff, sport: p.sport, logo_h: p.logo_h, logo_a: p.logo_a };
}
