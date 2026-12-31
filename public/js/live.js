// LIVE: how each pick stands while its match is being played. The phone reads the score straight from ESPN's free pages, only for
// matches that are on, only while someone is looking. The brain's own marking has the last word once a match is over.

const FROM = "https://site.api.espn.com/apis/site/v2/sports/", road = (p) => (p.sport === "football" ? `soccer/${p.slug}` : p.slug);
const STAT = { wonCorners: "corners", totalShots: "shots", shotsOnTarget: "sot", foulsCommitted: "fouls" };
const pair = () => [0, 0];

// one match on ESPN's page -> the facts a bet can be judged by. Everything is [home, away].
export function facts(e) {
  const c = e.competitions[0], s = e.status, side = {}, f = { state: s.type.state, clock: s.type.name === "STATUS_HALFTIME" ? "HT" : s.type.state === "in" ? s.displayClock.replace(/\+.*/, "+").replace(/'\+$/, "+").replace(/'$/, "") + "'" : "", off: /POSTPONED|CANCELED|ABANDONED|FORFEIT/.test(s.type.name), half: s.type.name === "STATUS_HALFTIME" || s.period > 1 ? 2 : 1, minute: Math.min(90, (s.clock || 0) / 60), goals: pair(), h1: pair(), cards: pair(), cards1: pair(), first: 0 };
  for (const t of c.competitors) { const i = t.homeAway === "home" ? 0 : 1; side[t.team.id] = i; f.goals[i] = +t.score || 0; for (const x of t.statistics || []) if (STAT[x.name]) (f[STAT[x.name]] ||= pair())[i] = +x.displayValue || 0; }
  let seen = 0;
  for (const d of c.details || []) {
    const i = side[d.team?.id], early = parseInt(d.clock?.displayValue) <= 45; if (i == null || d.shootout) continue;
    if (d.scoringPlay) { seen++; if (!f.first) f.first = i + 1; if (early) f.h1[i]++; }
    if (d.yellowCard || d.redCard) { const n = d.redCard ? 2 : 1; f.cards[i] += n; if (early) f.cards1[i] += n; }
  }
  if (seen !== f.goals[0] + f.goals[1]) { f.first = null; if (f.half === 1) f.h1 = [...f.goals]; else f.h1 = null; }      // the page doesn't say when they came
  if (f.half === 1) f.corners1 = f.corners;
  return f;
}

// a bet -> { done, good }. done: nothing can change it any more. good: true, false, or null when it can't be said.
export function judge(bet, f) {
  if (!f || f.off) return { done: !!f, good: null };
  if (/^([xp]\d+|s)$/.test(bet)) return { done: f.state === "post", good: null };                  // one of the other markets: the robot marks it
  if (f.sport) return judgeGame(bet, f);
  const over = f.state === "post", half = /^h1_/.test(bet) ? 1 : /^h2_/.test(bet) ? 2 : 0, b = bet.replace(/^h[12]_/, ""), later = half === 2 && f.half === 1;
  const h2 = f.h1 && [f.goals[0] - f.h1[0], f.goals[1] - f.h1[1]], G = half === 1 ? f.h1 : half === 2 ? h2 : f.goals, ended = over || (half === 1 && f.half === 2);
  const as = (good, sure = false) => ({ done: !!(ended || sure), good: good == null ? null : !!good });
  if (later && !over) return { done: false, good: null };

  const n = b.match(/^(?:(home|away)_)?(goals|corners|cards|shots|sot|fouls)?_?(over|under)(\d+)$/);
  if (n) {
    const kind = n[2] || "goals", x = kind === "goals" ? G : half === 1 ? f[kind + "1"] : f[kind], line = +(n[4].slice(0, -1) + "." + n[4].slice(-1)); if (!x) return { done: false, good: null };
    const have = n[1] === "home" ? x[0] : n[1] === "away" ? x[1] : x[0] + x[1], need = Math.ceil(line), gone = half ? (half === 1 ? f.minute / 45 : (f.minute - 45) / 45) : f.minute / 90;
    if (n[3] === "under") return as(have < line, have > line);
    return have > line ? as(true, true) : as(!ended && have >= Math.floor(need * Math.min(1, Math.max(0, gone))));       // short of it, but on pace, is still good
  }
  if (b === "corners_home" || b === "corners_away") { const x = f.corners; return x ? as(b === "corners_home" ? x[0] > x[1] : x[1] > x[0]) : as(null); }
  if (b === "first_home" || b === "first_away") return f.first == null ? as(null) : f.first ? as(f.first === (b === "first_home" ? 1 : 2), true) : over ? as(false) : { done: false, good: null };
  if (!G) return as(null);
  const [h, a] = G, win = { home: h > a, away: a > h, draw: h === a, home_draw: h >= a, draw_away: a >= h, home_away: h !== a };
  if (b in win) return as(win[b]);
  if (b === "both") return as(h && a, h && a); if (b === "not_both") return as(!(h && a), h && a);
  if (!f.h1 || !h2) return as(null);
  const T = (x) => x[0] + x[1], i = /away/.test(b) ? 1 : 0, w = (x) => x[i] > x[1 - i], second = f.half === 2;
  if (b === "more_h1") return as(T(f.h1) > T(h2), second && T(h2) >= T(f.h1)); if (b === "more_h2") return as(T(h2) > T(f.h1));
  if (b === "goal_each_half") return as(T(f.h1) && (T(h2) || !second), second && (T(h2) > 0 || !T(f.h1)));
  if (/_either$/.test(b)) return as(w(f.h1) || w(h2), second && w(f.h1)); if (/_both_halves$/.test(b)) return as(f.h1[i] && (h2[i] || !second), second && (h2[i] > 0 || !f.h1[i]));
  return as(null);
}

/* ---------- the other sports ---------- */
// one game on ESPN's page -> the score of each part, how much of it has gone, and what the clock says. [home, away] as our pick names them.
const LONG = { "basketball/nba": 12, "basketball/wnba": 10, "football/nfl": 15, "football/college-football": 15, "hockey/nhl": 20 }, PARTS = { basketball: 4, gridiron: 4, hockey: 3, tennis: 5 };
export function game(c, p, status) {
  const s = c.status || status, two = [...c.competitors].sort((a) => (a.homeAway === "home" ? -1 : 1)), id = (x) => String(x.team?.id || x.id); if (p.side_h && !p.side_h.endsWith(`:${id(two[0])}`)) two.reverse();
  const n = PARTS[p.sport], per = two.map((x) => (x.linescores || []).map((l) => +(l.value ?? l.displayValue) || 0)), sum = (x, k) => x.slice(0, k).reduce((a, b) => a + b, 0), at = s.period || 1, half = s.type.name === "STATUS_HALFTIME";
  const f = { sport: p.sport, state: s.type.state, off: /POSTPONED|CANCEL|ABANDON|FORFEIT|WALKOVER|RETIRED|SUSPEND/.test(s.type.name), at, per, bo: p.bo || 3, half };
  if (p.sport === "tennis") {
    const sets = two.map((x) => (x.linescores || []).filter((l) => l.winner).length), games = per.map((x) => sum(x, 5));
    return { ...f, goals: sets, parts: { sets, games, set1: per.map((x) => x[0] || 0) }, ends: { sets: false, games: false, set1: Math.max(...per.map((x) => x.length)) > 1 }, gone: null, clock: f.state === "in" ? `Set ${Math.max(1, ...per.map((x) => x.length))}` : "" };
  }
  if (p.sport === "rugby") {                                               // the clock counts up to 80; the page's half-time scores can't be trusted, so they aren't used
    const min = half ? 40 : parseInt(s.displayClock) || (at > 1 ? 40 : 0); return { ...f, goals: two.map((x) => +x.score || 0), parts: { full: two.map((x) => +x.score || 0) }, ends: { full: false }, gone: Math.min(1, min / 80), clock: f.state !== "in" ? "" : half ? "HT" : `${min}'` };
  }
  const [m, q] = String(s.displayClock || "0:00").split(":"), left = q === undefined ? +m / 60 : +m + +q / 60, gone = half ? .5 : Math.min(1, Math.max(0, (at - left / LONG[p.slug]) / n)), full = two.map((x) => +x.score || 0), k = p.sport === "hockey" ? "P" : "Q";
  return { ...f, goals: full, parts: { full, reg: per.map((x) => sum(x, 3)), h1: per.map((x) => sum(x, 2)), h2: per.map((x) => sum(x, 4) - sum(x, 2)), q1: per.map((x) => x[0] || 0), p1: per.map((x) => x[0] || 0) }, ends: { full: false, reg: at > 3, h1: half || at > 2, h2: at > 4, q1: at > 1, p1: at > 1 },
    gone, clock: f.state !== "in" ? "" : half ? "Half" : at > n ? "OT" : `${k}${at}` };
}

const SHARE = { full: 1, reg: 1, h1: .5, h2: .5, q1: .25, p1: 1 / 3 };
function judgeGame(bet, f) {
  const [, part, what, side, num] = bet.match(/^(\w+)\.(win|spread|total|home|away)\.(home|away|over|under)(?:\.(-?[\d.]+))?$/) || [], s = f.parts[part], over = f.state === "post"; if (!s) return { done: over, good: null };
  const ended = over || f.ends[part], as = (good, sure = false) => ({ done: !!(ended || sure), good: good == null ? null : !!good }), best = Math.ceil(f.bo / 2);
  if (part === "h2" && !over && f.at < 3) return { done: false, good: null };
  if (what === "win" || what === "spread") { const d = (side === "home" ? 1 : -1) * (s[0] - s[1]) + (what === "spread" ? +num : 0); if (part === "sets" && what === "win" && !d && !over) { const g = f.parts.games, e = (side === "home" ? 1 : -1) * (g[0] - g[1]); return as(e ? e > 0 : null); } return d ? as(d > 0) : { done: ended, good: null }; }
  const line = +num, have = what === "total" ? s[0] + s[1] : what === "home" ? s[0] : s[1], up = side === "over";
  if (have > line) return as(up, true); if (ended) return as(!up);
  if (part === "sets" && what === "total") { const can = Math.max(...s) >= best; return can ? as(!up, true) : { done: false, good: null }; }
  if (f.gone == null) return { done: false, good: null };
  const g = part === "h2" ? Math.max(0, f.gone * 2 - 1) : Math.min(1, f.gone / SHARE[part]); if (f.sport === "hockey") return as(up ? have >= Math.floor(Math.ceil(line) * g) : true);
  if (g < .08) return { done: false, good: null }; const pace = have / g; return as(up ? pace > line : pace < line);      // big scores: where it is heading
}

const day = (iso) => { const p = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(iso)); return p.replace(/-/g, ""); };
export const playing = (p, now = Date.now()) => { const t = now - Date.parse(p.kickoff); return !p.final && p.result !== "void" && t > -60e3 && t < (p.sport === "football" ? 4 : 6) * 3600e3; };

// corners by half are only told in the running commentary: read once, after the break, and only when a pick needs it
const told = new Map();
async function firstHalf(p, f) {
  if (!told.has(p.id)) try {
    const r = await fetch(`${FROM}${road(p)}/summary?event=${p.id}`), all = ((await r.json()).commentary || []).filter((x) => /^Corner,/.test(x.text || ""));
    if (all.length === f.corners[0] + f.corners[1]) told.set(p.id, [all.filter((x) => (x.play?.period?.number || (parseInt(x.time?.displayValue) <= 45 ? 1 : 2)) === 1).length, 0]);
  } catch { /* next time */ }
  f.corners1 = told.get(p.id);
}

// the facts of every match that is on now, by id. `need` says whether a pick somewhere is about first-half corners.
// A tennis page holds the whole tournament, so it is read less often: phones pay for data.
let courts = {}, courtsAt = 0;
export async function pull(picks, need = () => false) {
  const on = picks.filter((p) => p.slug && playing(p)), out = {}, slow = Date.now() - courtsAt > 150e3, by = new Map(on.map((p) => [p.id, p]));
  const ask = [...new Set(on.filter((p) => p.sport !== "tennis" || slow).map((p) => `${road(p)}/scoreboard?dates=${day(p.kickoff)}${p.slug.includes("college") ? "&groups=80" : ""}`))];
  await Promise.all(ask.map(async (u) => { try { const r = await fetch(FROM + u); if (r.ok) for (const e of (await r.json()).events || []) {
    if (e.groupings) { courtsAt = Date.now(); for (const g of e.groupings) for (const c of g.competitions) if (by.has(String(c.id))) courts[c.id] = game(c, by.get(String(c.id))); }
    else if (by.has(e.id)) { const p = by.get(e.id); out[e.id] = p.sport === "football" ? facts(e) : game(e.competitions[0], p, e.status); }
  } } catch { /* next time */ } }));
  await Promise.all(on.map((p) => { const f = out[p.id]; return f && p.sport === "football" && f.half === 2 && f.corners && need(p) ? firstHalf(p, f) : null; }));
  return { ...courts, ...out };
}
