// TAILOR: read what someone asks for in their own words, then cut a slip to fit from what the brain stands behind.
// Nothing here talks to a server or guesses: what it understood is said back, and what it didn't is said too.

const NUMBERS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20 };
const FOLDS = { single: 1, double: 2, treble: 3, triple: 3 };
export const FLOOR = 1.3;

// what people call things -> what a claim is about
const KINDS = [
  { id: "wins", say: "teams to win", re: /\b(straight wins?|wins?|winners?|to win|1x2|home wins?|away wins?)\b/, is: (c) => ["home", "away"].includes(c.bet) },
  { id: "chance", say: "double chance", re: /\b(double chance|or draw|dc)\b/, is: (c) => ["home_draw", "draw_away", "home_away"].includes(c.bet) },
  { id: "both", say: "both teams to score", re: /\b(both teams?( to)? score|btts|gg)\b/, is: (c) => c.bet === "both" },
  { id: "overs", say: "over goals", re: /\bovers?( \d\.5)?( goals?)?\b(?! \d| corners?| cards?| bookings?| shots?| fouls?)/, is: (c) => c.about === "goals" && /over/.test(c.bet) },
  { id: "unders", say: "under goals", re: /\bunders?( \d\.5)?( goals?)?\b(?! \d| corners?| cards?| bookings?| shots?| fouls?)/, is: (c) => c.about === "goals" && /under/.test(c.bet) },
  { id: "goals", say: "goals", re: /\bgoals?\b/, is: (c) => c.about === "goals" },
  { id: "corners", say: "corners", re: /\bcorners?\b/, is: (c) => /corner/.test(c.bet) },
  { id: "cards", say: "bookings", re: /\b(cards?|bookings?|yellow( cards?)?)\b/, is: (c) => /card/.test(c.bet) },
  { id: "shots", say: "shots", re: /\bshots?( on target)?\b/, is: (c) => /^(shots|sot)/.test(c.bet) },
  { id: "fouls", say: "fouls", re: /\bfouls?\b/, is: (c) => /^fouls/.test(c.bet) },
  { id: "halves", say: "half-time bets", re: /\b(half[- ]?time|first half|second half|1st half|2nd half|halves|ht)\b/, is: (c) => /^h[12]_|half|halves|either/.test(c.bet) },
];

// the five things a claim can be about, for the switches on the screen
export const about = (c) => (/corner/.test(c.bet) ? "corners" : /card/.test(c.bet) ? "cards" : /^(shots|sot|fouls)/.test(c.bet) ? "shots" : /goal|over|under|both|first_/.test(c.bet) ? "goals" : "result");

const LEAGUES = {
  "Premier League": ["premier league", "epl", "premiership", "prem"], "La Liga": ["la liga", "laliga", "spain", "spanish"], "Serie A": ["serie a", "italy", "italian"],
  Bundesliga: ["bundesliga", "germany", "german"], "Ligue 1": ["ligue 1", "ligue one", "france", "french"], Eredivisie: ["eredivisie", "holland", "netherlands", "dutch"],
  "Primeira Liga": ["primeira liga", "portugal", "portuguese"], Championship: ["championship", "efl"], "Belgian Pro League": ["belgian pro league", "belgium", "belgian"],
  "Super Lig": ["super lig", "turkey", "turkish"], "Scottish Premiership": ["scottish premiership", "scotland", "scottish", "spfl"], MLS: ["mls", "usa", "america"],
  "Liga Profesional Argentina": ["argentina", "argentine"], Brasileirao: ["brasileirao", "brazil", "brazilian"], "Liga MX": ["liga mx", "mexico", "mexican"],
  "Champions League": ["champions league", "ucl"], "Europa League": ["europa league", "europa", "uel"], "Conference League": ["conference league", "uecl"],
};
const COUNTRY = { england: ["Premier League", "Championship"], english: ["Premier League", "Championship"] };

const SMALL = new Set(("a an the i me my we us you want wants need give gimme get please pls abeg make build cut create do slip ticket bet bets game games odd odds with of in on at to for from and or some around about like total "
  + "today today's just only all any no not without avoid except exclude skip each per is are that this it be can could would should so than more less least above below over under up down between into become by before after "
  + "tonight evening afternoon morning now later pm am o'clock oclock leagues league teams team match matches pick picks selections selection legs leg fold folds good nice sure safe safest banker bankers risky bold big small high low "
  + "let let's lets have has include including there them out one plus use win winning money stake naira cash very really too also but bro sir oga boss sharp accumulator acca combo parlay minimum maximum min max something").split(" "));

const plain = (t) => t.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[’`]/g, "'");
const NICK = { "man city": "manchester city", "man united": "manchester united", "man utd": "manchester united", "man u": "manchester united", spurs: "tottenham hotspur", wolves: "wolverhampton wanderers", barca: "barcelona", psg: "paris saint germain",
  qpr: "queens park rangers", "west brom": "west bromwich albion", inter: "internazionale", juve: "juventus", atletico: "atletico madrid", forest: "nottingham forest", villa: "aston villa", palace: "crystal palace", gunners: "arsenal", blues: "chelsea" };
const COMMON = new Set("city united town county real club sporting athletic atletico rovers wanderers albion saint royal union park queens west north south east forest villa palace hotspur rangers".split(" "));

// every way someone may write a team that plays today -> the team. Whole names first, so "Rangers" is Rangers and not Queens Park Rangers.
function teamNames(matches) {
  const all = matches.flatMap((m) => [m.home, m.away]).map((n) => [plain(n).replace(/[^a-z0-9]+/g, " ").trim(), n]), out = new Map(all);
  for (const [k, v] of Object.entries(NICK)) { const hit = all.find(([f]) => f === v || f.startsWith(v)); if (hit && !out.has(k)) out.set(k, hit[1]); }
  const seen = {};
  for (const [f, n] of all) for (const w of new Set(f.split(" "))) if (w.length > 3 && !COMMON.has(w)) (seen[w] ||= []).push(n);
  for (const [w, n] of Object.entries(seen)) if (n.length === 1 && !out.has(w)) out.set(w, n[0]);
  return [...out].sort((a, b) => b[0].length - a[0].length);
}

const amount = (n, k) => parseFloat(n.replace(/,/g, "")) * (k === "k" ? 1e3 : k === "m" ? 1e6 : 1);
const clock = (h, m, ap) => { h = +h; if (ap === "pm" && h < 12) h += 12; if (ap === "am" && h === 12) h = 0; if (!ap && h < 11) h += 12; return h + (m ? +m / 60 : 0); };

export function understand(text, matches = []) {
  let t = " " + plain(text).replace(/(\d),(?=\d{3}\b)/g, "$1").replace(/₦|\bngn\b|\bnaira\b/g, " ").replace(/\bn(?=\d)/g, " ").replace(/\s+/g, " ") + " ";
  const want = { total: null, count: null, each: null, only: [], not: [], leagues: [], notLeagues: [], teams: [], notTeams: [], from: null, until: null, bold: false, safe: false, missed: [] };
  const take = (re, fn) => { t = t.replace(re, (...m) => (fn(...m) === false ? m[0] : " ~ ")); };
  for (const [w, n] of Object.entries(NUMBERS)) t = t.replace(new RegExp(`\\b${w}\\b(?=[ -]*(games?|matches|match|teams?|legs?|picks?|selections?|events?|folds?|odds?))`, "g"), n);

  // money first: "turn 500 into 10k" asks for odds of 20
  take(/\b(\d+(?:\.\d+)?)\s*(k|m)?\s*(?:to|into|become|becomes|=|->)\s*(\d+(?:\.\d+)?)\s*(k|m)?\b(?!\s*(?:games?|matches|match|teams?|legs?|picks?|odds?|folds?|pm|am))/, (_, a, ka, b, kb) => {
    const r = amount(b, kb) / amount(a, ka); if (!(r > 1.2 && r <= 1e5)) return false; want.total = Math.round(r * 100) / 100; want.stake = amount(a, ka);
  });
  take(/\b(?:at least|above|over|minimum|min|not (?:less|lower) than)\s*(?:of\s*)?(\d\.\d+)\s*(?:odds?\s*)?(?:each|per (?:game|match|pick|leg|team)|on each)\b/, (_, n) => { want.each = +n; });
  take(/\beach\s*(?:one|game|match|pick|leg|team)?\s*(?:at least|above|over|min(?:imum)?|from)\s*(\d\.\d+)\b/, (_, n) => { want.each = +n; });
  take(/\b(\d+(?:\.\d+)?)\s*(?:to|-)\s*(\d+(?:\.\d+)?)\s*odds?\b/, (_, a, b) => { want.total = Math.sqrt(a * b); });
  take(/\b(\d+)\s*(?:to|-)\s*(\d+)\s*(?:games?|matches|teams?|legs?|picks?|selections?|events?)\b/, (_, a, b) => { want.count = [+a, +b]; });
  take(/\b(\d+)[ -]*(?:games?|matches|match|teams?|legs?|picks?|selections?|events?|folds?)\b/, (_, n) => { if (+n < 1) return false; want.count = [+n, +n]; });
  take(/\b(single|double|treble|triple)\b(?! chance)/, (_, w) => { if (want.count) return false; want.count = [FOLDS[w], FOLDS[w]]; });
  take(/\b(\d+(?:\.\d+)?)\s*(k)?\s*(?:total\s*)?(?:odds?\b|x\b|times\b)/, (_, n, k) => { if (amount(n, k) < 1.01) return false; want.total = amount(n, k); });
  take(/\b(?:total\s*)?odds?\s*(?:of|around|about|near|=|to)?\s*(\d+(?:\.\d+)?)\b/, (_, n) => { if (want.total || +n < 1.01) return false; want.total = +n; });

  // when
  const at = "(\\d{1,2})(?:[:.](\\d{2}))?\\s*(am|pm)?";
  take(new RegExp(`\\b(?:after|from|starting(?: from)?)\\s*${at}\\b`), (_, h, m, ap) => { if (+h > 23) return false; want.from = clock(h, m, ap); });
  take(new RegExp(`\\b(?:before|until|till|by)\\s*${at}\\b`), (_, h, m, ap) => { if (+h > 23) return false; want.until = clock(h, m, ap); });
  take(/\btonight\b/, () => { want.from ??= 18; });
  take(/\b(?:this )?evening\b/, () => { want.from ??= 17; });
  take(/\b(?:this )?afternoon\b/, () => { want.from ??= 12; want.until ??= 18; });
  take(/\b(?:this )?morning\b/, () => { want.until ??= 12; });
  if (/\b(safe|safest|banker|bankers|sure|surest)\b/.test(t)) want.safe = true;
  if (/\b(risky|bold|crazy|big odds|high odds)\b/.test(t)) want.bold = true;

  // what kind, which leagues, which teams: and whether they are wanted or not. "no" reaches to the end of its phrase.
  const here = new Set(matches.map((m) => m.league)), names_ = teamNames(matches);
  for (const phrase of t.split(/[,;~]|\.(?!\d)| but | plus | with only /)) {
    const stop = phrase.search(/\b(no|not|without|avoid|except|exclude|excluding|skip|minus|don'?t)\b/);
    for (const [part, bad] of stop < 0 ? [[phrase, false]] : [[phrase.slice(0, stop), false], [phrase.slice(stop), true]]) {
      let p = " " + part + " ";
      const eat = (re) => { if (!re.test(p)) return false; p = p.replace(re, " "); return true; };
      const add_ = (name) => { const to = bad ? want.notTeams : want.teams; if (!to.includes(name)) to.push(name); };
      for (const [nick, name] of names_) if (eat(new RegExp(`\\b${nick}\\b`))) add_(name);
      const add = (l) => { const to = bad ? want.notLeagues : want.leagues; if (!to.includes(l)) to.push(l); };
      const names = Object.entries(LEAGUES).flatMap(([l, a]) => a.map((n) => [n, l])).sort((a, b) => b[0].length - a[0].length);
      for (const [n, l] of names) if (eat(new RegExp(`\\b${n}\\b`))) add(l);
      for (const [n, ls] of Object.entries(COUNTRY)) if (eat(new RegExp(`\\b${n}\\b`))) ls.forEach(add);
      for (const l of here) if (!LEAGUES[l] && eat(new RegExp(`\\b${plain(l).replace(/[^a-z0-9 ]/g, ".?")}\\b`))) add(l);
      for (const k of KINDS) if (eat(k.re)) (bad ? want.not : want.only).push(k.id);
      for (const w of p.split(/[^a-z0-9'.]+/)) if (w && !SMALL.has(w) && !/^[\d.']+$/.test(w)) want.missed.push(w);
    }
  }
  if (want.only.includes("overs") || want.only.includes("unders")) want.only = want.only.filter((k) => k !== "goals");
  if (want.total == null && !want.count) want.total = want.safe ? 2 : want.bold ? 20 : 5;
  return want;
}

const hour = (h) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
const list = (x, and = "and") => (x.length < 2 ? x.join("") : x.slice(0, -1).join(", ") + ` ${and} ` + x.at(-1));
const kind = (id) => KINDS.find((k) => k.id === id).say;

// what it understood, said back in one line
export function repeat(w) {
  const s = [];
  if (w.count) s.push(w.count[0] === w.count[1] ? `${w.count[0]} ${w.count[0] === 1 ? "match" : "matches"}` : `${w.count[0]} to ${w.count[1]} matches`);
  if (w.total) s.push(`about ${+w.total.toFixed(2)} odds in all`);
  if (w.each) s.push(`each at ${w.each} or more`);
  if (w.leagues.length) s.push(`only ${list(w.leagues)}`);
  if (w.notLeagues.length) s.push(`no ${list(w.notLeagues, "or")}`);
  if (w.teams.length) s.push(`with ${list(w.teams)}`);
  if (w.notTeams.length) s.push(`without ${list(w.notTeams, "or")}`);
  if (w.only.length) s.push(`only ${list(w.only.map(kind))}`);
  if (w.not.length) s.push(`no ${list(w.not.map(kind), "or")}`);
  if (w.from != null) s.push(`from ${hour(w.from)}`);
  if (w.until != null) s.push(`before ${hour(w.until)}`);
  return s.join(", ");
}

const lagosHour = (iso) => { const [h, m] = iso.slice(11, 16).split(":"); return +h + m / 60; };

// every claim that fits what was asked: at most one from each match may be used
export function cloth(matches, w, now) {
  const floor = Math.max(FLOOR, w.each || 0), out = [];
  for (const m of matches) {
    if (Date.parse(m.kickoff) <= now + 5 * 60e3) continue;
    if (w.leagues.length && !w.leagues.includes(m.league)) continue;
    if (w.notLeagues.includes(m.league)) continue;
    if ([m.home, m.away].some((n) => w.notTeams.includes(n))) continue;
    const h = lagosHour(m.kickoff);
    if ((w.from != null && h < w.from) || (w.until != null && h >= w.until)) continue;
    const fit = (m.claims || []).filter((c) => c.odds >= floor && !c.result && (!w.only.length || w.only.some((k) => KINDS.find((x) => x.id === k).is(c))) && !w.not.some((k) => KINDS.find((x) => x.id === k).is(c)));
    if (fit.length) out.push({ m, fit, must: [m.home, m.away].some((n) => w.teams.includes(n)) });
  }
  return out;
}

const STEP = 0.005;

// The surest slip that comes to the odds asked for. Every way of combining the matches is weighed, not just a few.
export function cut(matches, w, now = Date.now()) {
  let use = cloth(matches, w, now);
  if (!use.length) return { legs: [], why: "none" };
  const must = use.filter((u) => u.must), most = Math.min(20, use.length);
  let [lo, hi] = w.count || [1, Math.min(most, 15)];
  lo = Math.max(lo, must.length); hi = Math.max(hi, must.length);
  if (lo > use.length) { lo = hi = use.length; }
  hi = Math.min(hi, most);
  const target = w.total ? Math.log(w.total) : null, top = target ? target + Math.log(1.25) : Infinity;
  if (!target) {                                             // only a number of matches was asked for: the surest claims there are
    const best = use.map((u) => ({ u, c: u.fit.reduce((a, b) => (b.weight < a.weight ? b : a)) })).sort((a, b) => b.u.must - a.u.must || a.c.weight - b.c.weight).slice(0, hi);
    return finish(best.map(({ u, c }) => ({ m: u.m, c })), w, use.length);
  }
  if (use.length > 60) use = [...must, ...use.filter((u) => !u.must).sort((a, b) => Math.min(...a.fit.map((c) => c.weight)) - Math.min(...b.fit.map((c) => c.weight))).slice(0, 60)];
  use.sort((a, b) => b.must - a.must);
  const bins = Math.ceil(top / STEP) + 1, wide = bins, cost = new Float64Array((hi + 1) * wide).fill(Infinity), back = use.map(() => null);
  cost[0] = 0;
  use.forEach((u, i) => {
    const from = new Int16Array((hi + 1) * wide).fill(-1), old = cost.slice();
    if (u.must) cost.fill(Infinity);
    u.fit.forEach((c, j) => {
      const s = Math.round(Math.log(c.odds) / STEP);
      for (let k = hi - 1; k >= 0; k--) for (let b = 0; b + s < bins; b++) {
        const v = old[k * wide + b] + c.weight + 1;
        if (v < cost[(k + 1) * wide + b + s]) { cost[(k + 1) * wide + b + s] = v; from[(k + 1) * wide + b + s] = j; }
      }
    });
    back[i] = from;
  });
  let best = null;
  const at = Math.round(target / STEP);
  for (const [a, z] of [[0, 16], [-8, 28], [-24, 44]]) {      // as close as it can: first just above what was asked, then a little wider
    for (let k = lo; k <= hi; k++) for (let b = Math.max(0, at + a); b <= Math.min(bins - 1, at + z); b++) {
      const v = cost[k * wide + b]; if (v < Infinity && (!best || v < best.v)) best = { v, k, b };
    }
    if (best) break;
  }
  if (!best) {                                               // it can't be reached: the nearest it can
    for (let k = lo; k <= hi; k++) for (let b = 0; b < bins; b++) if (cost[k * wide + b] < Infinity) {
      const d = Math.abs(b - at); if (!best || d < best.d || (d === best.d && cost[k * wide + b] < best.v)) best = { d, v: cost[k * wide + b], k, b };
    }
    if (!best) return { legs: [], why: "none" };
    best.far = true;
  }
  const legs = [];
  let { k, b } = best;
  for (let i = use.length - 1; i >= 0; i--) {
    const j = back[i][k * wide + b];
    if (j >= 0) { const c = use[i].fit[j]; legs.push({ m: use[i].m, c }); k--; b -= Math.round(Math.log(c.odds) / STEP); }
  }
  return finish(legs, w, use.length, best.far);
}

function finish(legs, w, had, far) {
  legs.sort((a, b) => Date.parse(a.m.kickoff) - Date.parse(b.m.kickoff));
  const odds = total(legs), short = w.count && legs.length < w.count[0];
  return { legs, odds, why: short ? "few" : far ? "far" : "fits", had };
}

export const total = (legs) => legs.reduce((a, l) => a * l.c.odds, 1);

// another claim in place of one leg: the surest of similar odds, from a match not on the slip or the same match
export function swap(matches, w, legs, i, tried, now = Date.now()) {
  const on = new Set(legs.filter((_, j) => j !== i).map((l) => l.m.id)), was = legs[i].c.odds;
  const all = cloth(matches, w, now).filter((u) => !on.has(u.m.id)).flatMap((u) => u.fit.map((c) => ({ m: u.m, c }))).filter((l) => !tried.has(l.m.id + l.c.bet));
  const near = all.filter((l) => Math.abs(Math.log(l.c.odds / was)) < 0.14);
  return (near.length ? near : all).sort((a, b) => a.c.weight - b.c.weight || Math.abs(a.c.odds - was) - Math.abs(b.c.odds - was))[0] || null;
}
