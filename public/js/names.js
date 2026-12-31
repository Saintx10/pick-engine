// The names people use: "Man City", not "Manchester City FC". The betting site writes them that way in its addresses. Used by the app and the server alike.
const trim = (n) => n.replace(/\b(AFC|FC|CF|SC|MFC)\b/g, "").replace(/\s+/g, " ").trim();
export function names(p) {
  if (p.short_h) return [p.short_h, p.short_a];
  const s = p.site_path?.split("/").at(-2)?.split("_vs_").map((x) => trim(x.replace(/_/g, " ")));
  return s?.length === 2 && s[0] && s[1] ? s : [trim(p.home), trim(p.away)];
}
export const brief = (p, text) => { const [h, a] = names(p); return text.replaceAll(p.home, h).replaceAll(p.away, a); };
// one line of a slip, as it is kept
// `more`: what Nod says beside its pick (every other market, the players, the exact score), under short names: x3, p1, s
const beside = (p, bet, more) => { const m = more || p.more, [, k, i] = /^([xp])(\d+)$/.exec(bet) || []; if (bet === "s") return m?.s && { bet, say: `${p.sport === "tennis" ? "Sets" : "Score"} ${m.s.key ? m.s.key[2].replace(":", "-") : p.score}${m.score?.ot ? " in normal time" : ""}`, odds: m.s.odds, result: m.s.r }; const q = k && m?.[k === "x" ? "m" : "p"]?.[+i]; return q && { bet, say: k === "p" ? q.say : /^(yes|no|odd|even|draw|other|none|\d|over|under)/i.test(q.say) || q.say.length < 12 ? `${q.n}: ${q.say}` : q.say, odds: q.odds, result: q.r }; };
export const offer = (p, bet) => p.claims?.find((x) => x.bet === bet) || (/^([xp]\d+|s)$/.test(bet) ? beside(p, bet) : null);
export function leg(p, bet, more) {
  const c = p.claims?.find((x) => x.bet === bet) || (p.bet === bet ? { bet, say: p.pick, odds: p.odds } : beside(p, bet, more)), [home, away] = names(p);
  return c && { id: p.id, bet, say: brief(p, c.say), odds: c.odds, home, away, kickoff: p.kickoff, sport: p.sport, logo_h: p.logo_h, logo_a: p.logo_a };
}
