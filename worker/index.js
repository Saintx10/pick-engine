// Blackbox (Cloudflare Worker): serves the app and its endpoints.
//   /api/tickets    the day's board and tickets, each leg settled live
//   /api/live       the state of the board's matches while they are played (ESPN)
//   /api/headlines  raw headlines about a club, for the night run's team-news reading (needs AGENT_KEY when set)
//   /api/e          anonymous usage events (ops.js)
//   /api/admin/*    the admin console's API, behind an admin session (ops.js)
//   /api/word       the football dictionary (lexicon.js); ASK now answers on the phone, from THE MEMORY
// Hourly and nightly alarms dispatch the Machine's runs on GitHub Actions; the agents' hourly duties run here.
import * as OPS from "./ops.js";
import * as MIND from "./mind.js";
import ADMIN_HTML from "./admin.html";

// ------------------------------------------------------------------ helpers
// The worker's own version, raised with every change to it, and the app's (app/sw.js). /api/version shows both,
// so a deploy can be checked on the live site without the Cloudflare dashboard.
const BUILD = "2026-12-21.3", APP_CACHE = "blackbox-v51";

async function cachedFetch(url, ttl, ctx, as = "json") {
  const key = new Request("https://vigil-cache.internal/" + encodeURIComponent(url));
  const cache = typeof caches !== "undefined" ? caches.default : null;
  if (cache) {
    const hit = await cache.match(key);
    if (hit) return as === "json" ? hit.json() : hit.text();
  }
  const r = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0 (Vigil app)", "Accept-Language": "en" }, redirect: "follow" });
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  const body = await r.text();
  if (cache) {
    const res = new Response(body, { headers: { "Cache-Control": `public, max-age=${ttl}` } });
    const put = cache.put(key, res);
    if (ctx?.waitUntil) ctx.waitUntil(put); else await put;
  }
  return as === "json" ? JSON.parse(body) : body;
}

const decode = s => (s || "").replace(/<!\[CDATA\[|\]\]>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n)).trim();
const respond = (data, maxAge = 60) => OPS.harden(new Response(JSON.stringify(data), {
  headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": maxAge ? `public, max-age=${maxAge}` : "no-store" } }));
// what a user may see of a failure: never the inside of it
const oops = () => respond({ error: "not available right now" }, 0);

function parseRSS(xml) {
  const items = [];
  for (const m of xml.matchAll(/<item>([\s\S]*?)<\/item>/g)) {
    const it = m[1];
    const get = tag => decode((it.match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`)) || [])[1]);
    let title = get("title");
    const source = get("source") || get("News:Source");
    if (source && title.endsWith(" - " + source)) title = title.slice(0, -(source.length + 3));
    const attr = re => (it.match(re) || [])[1];
    let image = get("News:Image") || attr(/<media:content[^>]*url="([^"]+)"/) || attr(/<media:thumbnail[^>]*url="([^"]+)"/) ||
      attr(/<enclosure[^>]*url="([^"]+\.(?:jpe?g|png|webp)[^"]*)"/);
    if (image) image = decode(image).replace("&pid=News", "&pid=News&w=800&h=450&c=14").replace(/\/(240|320|480)\/cpsprodpb/, "/800/cpsprodpb");
    const summary = get("description").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 240);
    items.push({ title, link: get("link"), source, date: new Date(get("pubDate")).toISOString(), image, summary });
  }
  return items;
}

// ---------------------------------------------------------------- team numbers (corners, fouls, shots, offsides)
// The names the Machine grades by (machine/grade.py). Full match only: ESPN gives no half splits.
const STATS = { wonCorners: ["hc", "ac", "tc"], foulsCommitted: ["hf", "af", "tf"], totalShots: ["hs", "as_", "ts"],
                shotsOnTarget: ["hst", "ast", "tst"], offsides: ["ho", "ao", "to"],
                // THE TIDE also reads where the ball lives and the passes that make shots (never graded)
                possessionPct: ["hp", "ap", "tp"], shotAssists: ["hk", "ak", "tk"] };
// 11 Dec 2026: some leagues are not counted by ESPN at all and show 0 for everything (Austria Lustenau v
// Hartberg read 0 corners, 0 fouls, 0 shots at half time). If a match is 20 minutes old and every number
// is still 0, the numbers are missing, not zero, and no pick is judged on them.
function teamStats(F, home, away, minute) {
  const num = (list, name) => { const s = (list || []).find(x => x.name === name); const v = s ? Number(s.displayValue) : NaN; return Number.isFinite(v) ? v : null; };
  const got = {};
  for (const [name, [h, a, t]] of Object.entries(STATS)) {
    const hv = num(home, name), av = num(away, name);
    if (hv !== null && av !== null) Object.assign(got, { [h]: hv, [a]: av, [t]: hv + av });
  }
  const counted = ["tc", "tf", "ts"].some(k => got[k] > 0) || minute < 20;
  if (counted) for (const [k, v] of Object.entries(got)) if (F[k] === undefined) F[k] = v;
  return counted && Object.keys(got).length > 0;
}

// ---------------------------------------------------------------- reading a rule
// The Machine writes each pick's rule as a small Python sum, e.g. "((hg == ag) | (hg < ag))" or "(~(tg1 == 0))".
// Cloudflare forbids turning text into code (no eval, no new Function), which left every live pick white
// until 11 Dec 2026, so the rule is read here by hand, with Python's order: comparisons, then |, then &,
// then + and -, then * / %, then ~ and minus. A name the match has no number for means "can't say yet".
function rule(expr, F) {
  const toks = String(expr).match(/\d+\.?\d*|[A-Za-z_]\w*|==|!=|<=|>=|[()<>|&~+\-*/%]/g) || [];
  if (toks.join("") !== String(expr).replace(/\s+/g, "")) throw new Error("unreadable rule");
  let i = 0;
  const peek = () => toks[i], take = t => { if (toks[i] !== t) throw new Error("expected " + t); i++; };
  const atom = () => {
    const t = toks[i++];
    if (t === "(") { const v = cmp(); take(")"); return v; }
    if (t === "~") return !atom();
    if (t === "-") return -atom();
    if (/^\d/.test(t)) return Number(t);
    if (t === "True" || t === "False") return t === "True";
    if (/^[A-Za-z_]/.test(t)) { if (F[t] === undefined || F[t] === null) throw new Error("no number for " + t); return F[t]; }
    throw new Error("unexpected " + t);
  };
  const mul = () => { let v = atom(); while (["*", "/", "%"].includes(peek())) { const o = toks[i++], r = atom(); v = o === "*" ? v * r : o === "/" ? v / r : ((v % r) + r) % r; } return v; };
  const add = () => { let v = mul(); while (["+", "-"].includes(peek())) { const o = toks[i++], r = mul(); v = o === "+" ? v + r : v - r; } return v; };
  const and = () => { let v = add(); while (peek() === "&") { i++; const r = add(); v = !!v && !!r; } return v; };
  const or = () => { let v = and(); while (peek() === "|") { i++; const r = and(); v = !!v || !!r; } return v; };
  const ops = { "==": (a, b) => a == b, "!=": (a, b) => a != b, "<": (a, b) => a < b, "<=": (a, b) => a <= b, ">": (a, b) => a > b, ">=": (a, b) => a >= b };
  function cmp() { let v = or(); while (ops[peek()]) { const o = toks[i++], r = or(); v = ops[o](v, r); } return v; }
  const v = cmp();
  if (i !== toks.length) throw new Error("left over");
  return !!v;
}

// newest first: without sortbydate Bing returns "relevant" stories from months ago
const bing = q => `https://www.bing.com/news/search?q=${encodeURIComponent(q)}&format=rss&count=30&qft=sortbydate%3d%221%22`;
const liveMinute = s => { const m = /(\d+)'(?:\+(\d+)')?/.exec(s || ""); if (!m) return [0, 0]; const b = +m[1]; return [b, b <= 45 ? 1 : 2]; };
function liveFacts(e) {
  const c = e.competitions?.[0]; if (!c) return null;
  const side = Object.fromEntries((c.competitors || []).map(x => [x.homeAway, x]));
  if (!side.home || !side.away) return null;
  const hid = side.home.team.id, goals = [], cards = [], scorers = [];
  for (const x of c.details || []) {
    const [mi, half] = liveMinute(x.clock?.displayValue), t = x.team?.id === hid ? 1 : 2;
    if (mi > 90) continue;   // extra time: markets settle on the 90 minutes
    if (x.scoringPlay && !x.shootout) { goals.push([mi, half, t]); scorers.push([mi, half, t, x.athletesInvolved?.[0]?.displayName || "", !!x.penaltyKick, !!x.ownGoal]); }
    else if (x.yellowCard || x.redCard) cards.push([mi, half, t, !!x.redCard]);
  }
  goals.sort((a, b) => a[1] - b[1] || a[0] - b[0]); cards.sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  const F = matchFacts(goals, cards, scorers);
  const st = c.status?.type || e.status?.type || {};
  teamStats(F, side.home.statistics, side.away.statistics, st.state === "post" ? 90 : liveMinute(st.shortDetail || st.detail)[0]);
  // 9 Dec 2026: ESPN calls a suspended, postponed or abandoned match "post" but not completed (Rayo v
  // Athletic showed FULL TIME 0-0 before kickoff). Such a match is "halt": no score is judged.
  const halt = st.state === "post" && st.completed === false;
  return { state: halt ? "halt" : st.state, detail: halt ? (st.description || st.detail || "Suspended") : (st.shortDetail || st.detail),
           clock: c.status?.displayClock,
           score: `${F.hg}-${F.ag}`, F, scorers: scorers.filter(s => !s[5]).map(s => [s[0], s[1], s[2], s[3]]), goals, cards };
}
// goals [minute, half, side], cards [minute, half, side, red], scorers [.., penalty]: every number a rule reads
function matchFacts(goals, cards, scorers) {
  const F = goalFacts(goals);
  const cnt = (t, red, half) => cards.filter(x => x[2] === t && x[3] === red && (!half || x[1] === half)).length;
  const hy = cnt(1, false), ay = cnt(2, false), hy1 = cnt(1, false, 1), ay1 = cnt(2, false, 1);
  const hr = Math.min(cnt(1, true), 1), ar = Math.min(cnt(2, true), 1), hr1 = Math.min(cnt(1, true, 1), 1), ar1 = Math.min(cnt(2, true, 1), 1);
  Object.assign(F, { hr, ar, hr1, ar1, rd: hr + ar, rd1: hr1 + ar1, hbk: hy + 2 * hr, abk: ay + 2 * ar,
    hbk1: hy1 + 2 * hr1, abk1: ay1 + 2 * ar1, hbp: 10 * hy + 25 * hr, abp: 10 * ay + 25 * ar,
    cd: hy + ay + hr + ar, cd1: hy1 + ay1 + hr1 + ar1, fb: cards[0]?.[2] || 0, fb1: cards.find(x => x[1] === 1)?.[2] || 0,
    pens: scorers.filter(s => s[4]).length });
  F.bk = F.hbk + F.abk; F.bk1 = F.hbk1 + F.abk1; F.bp = F.hbp + F.abp; F.bp1 = 10 * (hy1 + ay1) + 25 * (hr1 + ar1); F.cd2 = F.cd - F.cd1;
  return F;
}

// ---------------------------------------------------------------- the second live source: LiveScore (21 Dec 2026)
// When ESPN can't be read or doesn't carry a match, LiveScore's public app feed (free, no key) gives the score,
// the clock, every goal and card by minute (with the score after it), and the team numbers.
const LS = "https://prod-public-api.livescore.com/v1/api/app";
const LS_STATS = { wonCorners: "Cos", foulsCommitted: "Fls", totalShots: "Ths", shotsOnTarget: "Shon", offsides: "Ofs", possessionPct: "Pss" };
const looseName = (a, b) => { const n = x => (x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\b(fc|cf|afc|sc|ac)\b|[^a-z ]/g, "").trim();
  const x = n(a), y = n(b); return !!x && !!y && (x.includes(y) || y.includes(x) || sameName(a, b)); };
async function liveScore(miss, ctx) {
  const out = {}, evs = [];
  const days = [...new Set(miss.map(w => new Date(w.kickoff).toISOString().slice(0, 10).replace(/-/g, "")))];
  for (const d of days.slice(0, 2)) try { for (const s of (await cachedFetch(`${LS}/date/soccer/${d}/0`, 60, ctx)).Stages || []) evs.push(...(s.Events || [])); } catch {}
  for (const w of miss.slice(0, 6)) {
    const e = evs.find(x => looseName(x.T1?.[0]?.Nm, w.home) && looseName(x.T2?.[0]?.Nm, w.away));
    if (!e) continue;
    try {
      const [sb, st] = await Promise.all([cachedFetch(`${LS}/scoreboard/soccer/${e.Eid}`, 60, ctx),
                                          cachedFetch(`${LS}/statistics/soccer/${e.Eid}`, 60, ctx).catch(() => null)]);
      const goals = [], cards = [], scorers = [];
      let was = [0, 0];
      for (const half of ["1", "2"]) for (const g of sb["Incs-s"]?.[half] || []) {
        const mi = Math.min(Number(g.Min) || 0, half === "1" ? 45 : 90), h = Number(half);
        const sc = (g.Sc || []).map(Number);
        if (sc.length === 2 && sc[0] + sc[1] > was[0] + was[1]) {
          const t = sc[0] > was[0] ? 1 : 2, who = (g.Incs || [g]).find(x => x.Pn);
          goals.push([mi, h, t]); scorers.push([mi, h, t, who?.Pn || "", Number(who?.IT) === 37, Number(who?.IT) === 39]); was = sc;
        }
        for (const x of g.Incs || [g]) if ([43, 44, 45].includes(Number(x.IT))) cards.push([mi, h, x.Nm === "1" || Number(x.Nm) === 1 ? 1 : 2, Number(x.IT) !== 43]);
      }
      const F = matchFacts(goals, cards, scorers), eps = String(sb.Eps || e.Eps || "");
      const state = /^NS$/.test(eps) ? "pre" : /^(FT|AET|AP)$/.test(eps) ? "post" : /Postp|Canc|Aband|Susp/i.test(eps) ? "halt" : "in";
      const detail = eps === "FT" ? "FT" : eps.replace(/^(\d+)\+(\d+)'$/, "$1'+$2'");
      const side = n => { const x = (st?.Stat || []).find(y => Number(y.Tnb) === n); return x && Object.entries(LS_STATS).map(([name, k]) => ({ name, displayValue: x[k] })); };
      if (state !== "pre") teamStats(F, side(1), side(2), state === "post" ? 90 : liveMinute(detail)[0]);
      out[w.event] = { state, detail, clock: null, score: `${F.hg}-${F.ag}`, F, goals, cards, src: "LiveScore",
                       scorers: scorers.filter(x => !x[5]).map(x => x.slice(0, 4)) };
    } catch { /* this match stays unread */ }
  }
  return out;
}

// The ESPN day a match is filed under: its kickoff in US Eastern time (UTC-5).
const espnDay = iso => new Date(new Date(iso).getTime() - 5 * 3600e3).toISOString().slice(0, 10).replace(/-/g, "");
// A match summary, cut down to its team numbers, so a big page is read once a minute and not kept whole.
async function summaryStats(slug, id, ctx) {
  const key = new Request(`https://vigil-cache.internal/stats/${slug}/${id}`);
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const hit = cache && await cache.match(key);
  if (hit) return hit.json();
  let teams = null;
  // if ESPN's main address fails, its second address serves the same summary
  for (const host of ["site.api.espn.com", "site.web.api.espn.com"]) {
    try {
      const r = await fetch(`https://${host}/apis/site/v2/sports/soccer/${slug}/summary?event=${id}`, { headers: { "User-Agent": "Mozilla/5.0 (Vigil app)" } });
      if (!r.ok) continue;
      const sm = await r.json();
      teams = {};
      for (const t of sm.boxscore?.teams || []) if (t.homeAway) teams[t.homeAway] = (t.statistics || []).map(x => ({ name: x.name, displayValue: x.displayValue }));
      break;
    } catch (e) { /* try the next address */ }
  }
  if (cache && teams) {
    const put = cache.put(key, new Response(JSON.stringify(teams), { headers: { "Cache-Control": "public, max-age=60" } }));
    if (ctx?.waitUntil) ctx.waitUntil(put); else await put;
  }
  return teams;
}

// slugs: leagues to read. want: [{ event, slug, kickoff, names }] the board's own matches and the numbers their rules use.
async function live(slugs, ctx, want) {
  const now = Date.now(), d = x => new Date(x).toISOString().slice(0, 10).replace(/-/g, "");
  const days = {};   // slug -> the ESPN days to read
  for (const w of want || []) if (w.slug && w.kickoff) (days[w.slug] ||= new Set()).add(espnDay(w.kickoff));
  for (const slug of slugs) if (!days[slug]) days[slug] = new Set([d(now - 5 * 3600e3)]);   // no kickoff known: today
  const out = {}, slugOf = {};
  let failed = 0;
  const read = async (slug, day) => {
    // 17 Dec 2026: a read that failed used to pass in silence, and every pick showed "to play" mid-match.
    // Now ESPN's second address is tried, and a read that still fails is counted (LiveScore then stands in).
    for (const host of ["site.api.espn.com", "site.web.api.espn.com"]) try {
      const j = await cachedFetch(`https://${host}/apis/site/v2/sports/soccer/${slug}/scoreboard?dates=${day}`, 60, ctx, "json");
      for (const e of j.events || []) { const f = liveFacts(e); if (f) { out[e.id] = f; slugOf[e.id] = slug; } }
      return;
    } catch (e) { /* tried again once */ }
    failed++;
  };
  await Promise.all(Object.entries(days).slice(0, 20).flatMap(([slug, ds]) => [...ds].map(day => read(slug, day))));
  // a match not on its expected day (moved, or filed under the day before or after): look either side once
  const lost = (want || []).filter(w => w.event && w.slug && w.kickoff && !out[w.event]);
  await Promise.all(lost.slice(0, 4).flatMap(w => {
    const t = new Date(w.kickoff).getTime() - 5 * 3600e3;
    return [d(t - 864e5), d(t + 864e5)].map(day => read(w.slug, day));
  }));
  // a number a pick needs that the scoreboard left out (offsides always; corners for some leagues): the match summary
  let asked = 0;
  for (const w of want || []) {
    const f = out[w.event];
    if (!f || f.state === "pre" || f.state === "halt" || !(w.names || []).some(n => f.F[n] === undefined && STAT_NAME.has(n))) continue;
    if (asked++ >= 8) break;   // stay well inside Cloudflare's limit on outside requests
    const teams = await summaryStats(slugOf[w.event], w.event, ctx);
    if (teams?.home && teams?.away) teamStats(f.F, teams.home, teams.away, f.state === "post" ? 90 : liveMinute(f.detail)[0]);
  }
  // what ESPN could not give, from kickoff to the final whistle: the second source
  const miss = (want || []).filter(w => w.event && w.home && w.kickoff && !out[w.event] && Date.parse(w.kickoff) < now + 5 * 60e3 && Date.parse(w.kickoff) > now - 3 * 3600e3);
  if (miss.length) try { const got = await liveScore(miss, ctx); Object.assign(out, got); failed = Math.max(0, failed - Object.keys(got).length); } catch {}
  Object.defineProperty(out, "failed", { value: failed });   // not sent to the app
  return out;
}
const STAT_NAME = new Set(Object.values(STATS).flat());
const ruleNames = l => [l?.win, l?.push].filter(Boolean).join(" ").match(/[A-Za-z_]\w*/g) || [];

// ---------------------------------------------------------------- settling a leg live
// Each ticket leg settled by the same rule the Machine grades it by.
const sameName = (a, b) => { const n = x => x.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  a = n(a); b = n(b); return a === b || (a.split(" ").at(-1) === b.split(" ").at(-1) && a[0] === b[0]); };
// The goal numbers a rule can read, worked out from a list of goals [minute, half, side] (as liveFacts does).
function goalFacts(goals) {
  const F = {}, n = f => goals.filter(f).length;
  F.hg = n(g => g[2] === 1); F.ag = goals.length - F.hg; F.tg = goals.length;
  F.hg1 = n(g => g[2] === 1 && g[1] === 1); F.ag1 = n(g => g[2] === 2 && g[1] === 1); F.tg1 = F.hg1 + F.ag1;
  F.hg2 = F.hg - F.hg1; F.ag2 = F.ag - F.ag1; F.tg2 = F.tg - F.tg1;
  let d = 0, hi = 0, lo = 0, run = 0, rh = 0, ra = 0, prev = 0;
  for (const [, , t] of goals) { d += t === 1 ? 1 : -1; hi = Math.max(hi, d); lo = Math.min(lo, d);
    run = t === prev ? run + 1 : 1; prev = t; if (t === 1) rh = Math.max(rh, run); else ra = Math.max(ra, run); }
  Object.assign(F, { mlh: Math.max(hi, 0), mla: Math.max(-lo, 0), trh: lo < 0, tra: hi > 0, runh: rh, runa: ra,
    fg: goals[0]?.[2] || 0, fgm: goals[0]?.[0] || 0, lg: goals.at(-1)?.[2] || 0,
    g10: n(g => g[0] <= 10), g30: n(g => g[0] <= 30), g50: n(g => g[0] <= 50),
    fg1: goals.find(g => g[1] === 1)?.[2] || 0, fg2: goals.find(g => g[1] === 2)?.[2] || 0 });
  return F;
}
const GOAL_NAMES = new Set(Object.keys(goalFacts([])));
// 17 Dec 2026 (Michael): Monaco "0 to 4 goals" at 5-0 still read LOSING, and a first-half clean sheet at 2-2 at
// half time read LOSING. A pick that only reads goals is settled early once no goals still to come can change it:
// it is played out against every likely rest of the match (up to six more goals, either side, early or late, in
// either order, in the halves still to play) and if every one ends the same way, that is its result.
function decided(l, ev) {
  if (!l?.win || l.player || ev.state !== "in") return false;
  const names = ruleNames(l);
  if (!names.length || !names.every(n => GOAL_NAMES.has(n))) return false;
  const [mi, half] = liveMinute(ev.detail), atHT = /^HT$|half/i.test(ev.detail || "");
  const now = atHT ? 45 : mi, halves = atHT || half === 2 ? [2] : [1, 2];
  const goals = (ev.goals || []).map(g => g.slice(0, 3));
  const judge = gs => { const F = { ...ev.F, ...goalFacts(gs) }; return l.push && rule(l.push, F) ? "void" : rule(l.win, F) ? "win" : "lose"; };
  let first = null;
  try {
    for (let h = 0; h <= 6; h++) for (let a = 0; a + h <= 6; a++) for (const order of [1, 2]) for (const hf of halves) for (const late of [false, true]) {
      const at = hf === 1 ? (late ? 44 : Math.min(now + 1, 44)) : (late ? 89 : Math.max(now + 1, 46));
      const extra = [...Array(h).fill([at, hf, 1]), ...Array(a).fill([at, hf, 2])];
      if (order === 2) extra.reverse();
      const r = judge([...goals, ...extra]);
      if (first === null) first = r; else if (r !== first) return false;
      if (!h && !a) break;
    }
  } catch { return false; }
  return first === "win" || first === "lose" ? first : false;
}
function standing(l, ev) {
  const F = { ...ev.F };
  if (l.player) {
    const mine = ev.scorers.filter(s => sameName(s[3], l.player)), all = ev.scorers;
    Object.assign(F, { pg: mine.length, pg1: mine.filter(s => s[1] === 1).length, pg2: mine.filter(s => s[1] === 2).length,
      pg10: mine.filter(s => s[0] <= 10).length, pfirst: !!all[0] && sameName(all[0][3], l.player),
      plast: !!all.at(-1) && sameName(all.at(-1)[3], l.player) });
  }
  try { if (l.push && rule(l.push, F)) return "void"; return rule(l.win, F) ? "win" : "lose"; } catch { return null; }
}
// ---------------------------------------------------------------- the day, settled live
// app/tickets.json (machine/tickets.py) and the day's board, app/latest.json (machine/finch.py public()):
// every leg and every pick coloured from ESPN while it is played, by the rule the Machine grades it by.
const RES = { win: "win", lose: "lose", push: "void", void: "void" };
async function tickets(env, ctx) {
  const asset = n => env.ASSETS.fetch(new Request("https://assets/" + n)).then(r => r.json()).catch(() => ({}));
  const [doc, board] = await Promise.all([asset("tickets.json"), asset("latest.json")]);
  const day = (doc.days || []).find(d => d.date === doc.today);
  const legs = day ? ["climb", "anchor"].flatMap(k => (day[k] && day[k].legs) || []) : [];
  const picks = [...(board.fixtures || []), ...(board.irrelevant || [])];
  const all = [...legs, ...picks, ...picks.flatMap(p => (p.more || []).map(m => ({ ...m, kickoff: p.kickoff, live: { ...p.live, ...m.live } })))];
  const slugs = [...new Set(all.map(l => l.live?.slug).filter(Boolean))];
  const byEvent = {};
  for (const l of all) {
    if (!l.live?.event) continue;
    const w = byEvent[l.live.event] ||= { event: l.live.event, slug: l.live.slug, kickoff: l.kickoff, home: l.home, away: l.away, names: new Set() };
    for (const n of ruleNames(l.live)) w.names.add(n);
  }
  const want = Object.values(byEvent).map(w => ({ ...w, names: [...w.names] }));
  const ev = slugs.length ? await live(slugs, ctx, want) : {};
  // a match that should be on the pitch now but could not be read: this copy is not the truth, so it is not kept
  const now = Date.now(), due = want.filter(w => { const k = Date.parse(w.kickoff); return k < now - 2 * 60e3 && k > now - 2.5 * 3600e3; });
  const partial = (ev.failed || 0) > 0 && due.some(w => !ev[w.event]);
  const colour = (l, today) => {
    const e = today && l.live && ev[l.live.event];
    const res = RES[l.result] || null;
    l.state = e?.state || (res ? "post" : "pre");
    l.score = e?.score || l.final_score || null;
    l.minute = e && e.state === "in" ? (e.detail || e.clock || null) : null;   // "63'", "HT"
    // a second-half pick waits for the second half: before it, 0-0 in that half says nothing about it
    const names = ruleNames(l.live), secondHalf = names.length > 0 && names.every(n => /^[a-z_]+2$/.test(n));
    l.later = !res && !!e && e.state === "in" && secondHalf && liveMinute(e.detail)[1] !== 2;
    l.standing = res || (e && e.state !== "pre" && e.state !== "halt" && !l.later ? standing(l.live, e) : null);
    l.waiting = !res && !!e && e.state === "in" && !l.later && l.standing === null;   // its numbers (e.g. corners) are not in yet
    // settled before the final whistle: no goal still to come can change it (the app shows LANDED or FELL)
    l.decided = !res && !!e && !l.later && (l.standing === "win" || l.standing === "lose") && decided(l.live, e) === l.standing;
    // 17 Dec 2026: the board's match pages need the match's ESPN league and id for form, numbers and lineups
    if (l.live?.slug) { l.slug = l.live.slug; l.event = l.live.event; }
    delete l.live;
  };
  for (const d of doc.days || []) for (const k of ["climb", "anchor"]) for (const l of (d[k] && d[k].legs) || []) colour(l, d === day);
  // half-time calls are read before the picks lose their rules to colouring
  let ht = [];
  const tides = [];
  try { ht = await liveCalls(picks, ev, ctx, env, tides); } catch (e) { ht = []; }
  for (const c of ht) for (const o of [...c.options, ...c.earlier.flatMap(x => x.options)]) { o.kickoff = c.kickoff; colour(o, true); }
  for (const p of picks) {
    for (const m of p.more || []) { if (m.live) m.live.event = m.live.event || p.live?.event; colour(m, true); }
    colour(p, true);
  }
  doc.board = { date: board.date, studied: board.studied, matches: board.matches,
                relevant: board.fixtures || [], irrelevant: board.irrelevant || [], record: board.record || null, halftime: ht, tides, score_rule: board.score_rule || 1 };
  if (partial) Object.defineProperty(doc, "partial", { value: true });
  // the database working for users: today's pulse, the live record, and settled calls written down
  try {
    await OPS.settleCalls(env, ht);
    [doc.pulse, doc.live_record] = await Promise.all([OPS.pulse(env, board.date), OPS.liveRecord(env)]);
  } catch {}
  return doc;
}

// ---------------------------------------------------------------- THE MACHINE, live: THE TIDE (18 Dec 2026, Admin)
// "Read a live match so it can tell which direction the game is heading, using every factor that matters."
// Every minute each match being played is written down (shots, on target, corners, key passes, possession,
// goals, red cards). THE TIDE is read from the last stretch of that record, the newest minutes counting most
// (half-life TIDE_HL minutes): each side's pressure (on target 3, other shots 1, corners 0.7, key passes 0.5),
// where the ball lives (possession), and the heat (how much is happening against an ordinary game).
//   tide  -1 .. 1   who the game is flowing toward (home +, away -)
//   heat   0 .. 2+  how open it is (1 = an ordinary game's pace)
// The rest of the match is then played out from what the brain believed before kickoff, moved by: what each side
// made over the whole match (a third at most), the tide (recent pressure, a third at most), the heat, the score
// (a side behind pushes, two up eases off) and red cards. Every market still open is priced.
// A call is made when the game says something the clock and the score alone don't: for every option, its
// chance with the evidence against its chance with the clock and score only ("flat"). The call is the surest
// option the game itself raised (by TIDE_RAISE or more) that is more likely than not, at its fair odds. No
// floor, no last minute, no quiet hours: when the game turns, the phone hears it.
// Moments that bring a call: a goal, a red card, half time, the tide turning or surging, a first look.
const TIDE_HL = 6, TIDE_RAISE = 0.04, TIDE_GAP = 5, LIVE_OPEN = 8;
const pois = (l, n = 10) => { const out = [Math.exp(-l)]; for (let k = 1; k < n; k++) out.push(out[k - 1] * l / k); return out; };
async function liveKept(ev, calls, ctx, env, p) {
  // the database first (one record for every phone, and for the minute watch); the edge cache if it can't answer
  if (await ready(env)) try {
    if (!calls) { const r = await env.DB.prepare("SELECT v FROM calls WHERE ev = ?").bind(String(ev)).first(); return r ? JSON.parse(r.v) : []; }
    await env.DB.prepare("INSERT INTO calls (ev, v, at, home, away) VALUES (?, ?, ?, ?, ?) ON CONFLICT(ev) DO UPDATE SET v = excluded.v, at = excluded.at")
      .bind(String(ev), JSON.stringify(calls), Date.now(), p?.home || "", p?.away || "").run();
    return calls;
  } catch (e) { DB_OK = false; }
  const cache = typeof caches !== "undefined" ? caches.default : null; if (!cache) return calls || [];
  const key = new Request(`https://vigil-cache.internal/live/${ev}`);
  if (!calls) { const hit = await cache.match(key); return hit ? (await hit.json()).calls || [] : []; }
  const put = cache.put(key, new Response(JSON.stringify({ calls }), { headers: { "Cache-Control": "public, max-age=21600" } }));
  if (ctx?.waitUntil) ctx.waitUntil(put); else await put;
  return calls;
}
// the match's record, minute by minute (D1 "tide"): this minute written once, the last 20 minutes read back
const SNAP = ["hs", "as_", "hst", "ast", "hc", "ac", "hk", "ak", "hp", "ap", "hg", "ag", "hr", "ar"];
async function trace(env, ev, m, F) {
  if (!await ready(env)) return [];
  const v = Object.fromEntries(SNAP.map(k => [k, Number.isFinite(F[k]) ? F[k] : null]));
  try {
    await env.DB.prepare("INSERT OR IGNORE INTO tide (ev, m, v, at) VALUES (?, ?, ?, ?)").bind(String(ev), m, JSON.stringify(v), Date.now()).run();
    const rows = (await env.DB.prepare("SELECT m, v FROM tide WHERE ev = ? AND m >= ? ORDER BY m").bind(String(ev), m - 20).all()).results || [];
    return rows.map(r => ({ m: r.m, ...JSON.parse(r.v) }));
  } catch { return [{ m, ...v }]; }
}
// pressure a side made between two snapshots (null numbers count as nothing new)
const push = (a, b, s) => { const d = k => Math.max(0, (b[k] ?? 0) - (a[k] ?? 0));
  return s === 1 ? 3 * d("hst") + Math.max(0, d("hs") - d("hst")) + 0.7 * d("hc") + 0.5 * d("hk")
                 : 3 * d("ast") + Math.max(0, d("as_") - d("ast")) + 0.7 * d("ac") + 0.5 * d("ak"); };
const BASE10 = 6.1;   // pressure an ordinary game makes in ten minutes, both sides together
function tideOf(tr, m) {
  if (!tr || tr.length < 2) return null;
  let ph = 0, pa = 0, w = 0;
  const raw = { hs: 0, as_: 0, hst: 0, ast: 0, hc: 0, ac: 0 };
  for (let i = 1; i < tr.length; i++) {
    const k = Math.pow(0.5, (m - tr[i].m) / TIDE_HL), span = Math.max(1, tr[i].m - tr[i - 1].m);
    ph += k * push(tr[i - 1], tr[i], 1); pa += k * push(tr[i - 1], tr[i], 2); w += k * span;
    if (m - tr[i].m < 10) for (const x of Object.keys(raw)) raw[x] += Math.max(0, (tr[i][x] ?? 0) - (tr[i - 1][x] ?? 0));
  }
  if (w < 2) return null;
  const last = tr.at(-1), poss = Number.isFinite(last.hp) && Number.isFinite(last.ap) && last.hp + last.ap > 0 ? (last.hp - last.ap) / (last.hp + last.ap) : 0;
  const tide = Math.max(-1, Math.min(1, (ph - pa) / (ph + pa + 2) + 0.15 * poss));
  const heat = (ph + pa) / (BASE10 * w / 10);
  return { tide: +tide.toFixed(3), heat: +heat.toFixed(3), recent: raw, span: Math.round(w) };
}
// the share of a match's goals expected by minute m: 45 in the first half, 55 in the second
const byMinute = m => m <= 45 ? 0.45 * m / 45 : 0.45 + 0.55 * Math.min(m - 45, 45) / 45;
function readAt(p, e, m, shots, td) {
  let [lh, la] = Array.isArray(p.lam) && p.lam.length === 2 ? p.lam.map(Number) : [1.45, 1.15];
  if (!Array.isArray(p.lam) && /^\d+-\d+$/.test(p.predicted || "")) { const [a, b] = p.predicted.split("-").map(Number); lh = (lh + a + 0.35) / 2; la = (la + b + 0.3) / 2; }
  lh = Math.max(lh, 0.2); la = Math.max(la, 0.2);
  const upto = x => x[1] === 1 ? m >= 45 || x[0] <= m : x[0] <= m && m > 45;
  const g = (e.goals || []).filter(upto), H = g.filter(x => x[2] === 1).length, A = g.length - H;
  const reds = (e.cards || []).filter(x => x[3] && upto(x)), hr = reds.some(x => x[2] === 1), ar = reds.some(x => x[2] === 2);
  const so = byMinute(m), rest = (1 - so) * 1.05;   // 1.05: added time
  // 21 Dec 2026: the brain's own match (machine/cortex): when each side scores (six quarter hours, from its
  // history) and how it plays ahead and behind. Without it, an ordinary side's clock.
  const left = k => Array.isArray(p.prof?.[k]) ? 1.05 * p.prof[k].reduce((s, x, i) => s + x * Math.min(1, Math.max(0, (15 * (i + 1) - m) / 15)), 0) / p.prof[k].reduce((s, x) => s + x, 0) : rest;
  const [restH, restA] = [left(0), left(1)];
  const ahead = k => p.lead?.[k] ?? 1.05, behind = k => p.trail?.[k] ?? 1.12;
  const d = H - A;
  // the clock and the score only ("flat"): what anyone could say without watching
  const flat = (rh, ra) => {
    if (d < 0) { rh *= behind(0); ra *= ahead(1); } else if (d > 0) { ra *= behind(1); rh *= ahead(0); }
    if (d >= 2) rh *= 0.9; if (d <= -2) ra *= 0.9;
    if (hr) { rh *= 0.7; ra *= 1.25; } if (ar) { ra *= 0.7; rh *= 1.25; }
    return [rh, ra];
  };
  // 1. what each side made over the whole match, against what was expected of it by now (a third at most)
  const made = shots ? [0.32 * shots.hst + 0.06 * Math.max(shots.hs - shots.hst, 0), 0.32 * shots.ast + 0.06 * Math.max(shots.as_ - shots.ast, 0)]
                     : [0.7 * H + 0.3 * so * lh, 0.7 * A + 0.3 * so * la];
  const lean = (x, l) => Math.min(1.35, Math.max(0.65, (x + so * l) / (2 * so * l)));
  let rh = restH * lh * lean(made[0], lh), ra = restA * la * lean(made[1], la);
  // 2. THE TIDE: where the game is flowing now, and how open it is (each a third at most)
  if (td) {
    const s = 0.33 * td.tide * Math.min(1, td.heat);
    rh *= 1 + s; ra *= 1 - s;
    const t = Math.max(0.85, Math.min(1.2, 0.85 + 0.15 * td.heat));
    rh *= t; ra *= t;
  }
  [rh, ra] = flat(rh, ra);
  // and all of it together never expects more than 1.3 times the goals it expected for the time left
  const cap = 1.3 * (restH * lh + restA * la) / (rh + ra); if (cap < 1) { rh *= cap; ra *= cap; }
  const [fh, fa] = flat(restH * lh, restA * la);
  // the rest of the match, every score
  const h2 = (e.goals || []).filter(x => x[1] === 2 && upto(x)), H2 = h2.filter(x => x[2] === 1).length, A2 = h2.length - H2;
  const grid = (xh, xa) => { const ph = pois(xh), pa = pois(xa); return f => { let s = 0; for (let i = 0; i < 10; i++) for (let j = 0; j < 10; j++) if (f(H + i, A + j, H2 + i, A2 + j)) s += ph[i] * pa[j]; return s; }; };
  const chance = grid(rh, ra), chance0 = grid(fh, fa);
  const t = H + A, opts = [];
  const add = (id, label, market, selection, win, f) => { const q = chance(f); opts.push({ id, label, market, selection, win, p: q, raise: q - chance0(f) }); };
  for (let k = t; k <= t + 2; k++) add(`ft-over-${k}-5`, `Over ${k}.5 Goals`, "Total Goals", `Over ${k}.5`, `(tg > ${k}.5)`, (h, a) => h + a > k + 0.5);
  for (let k = t + 1; k <= t + 3; k++) add(`ft-under-${k}-5`, `Under ${k}.5 Goals`, "Total Goals", `Under ${k}.5`, `(tg < ${k}.5)`, (h, a) => h + a < k + 0.5);
  if (m <= 45) {
    add("2h-over-0-5", "2nd Half: Over 0.5 Goals", "2nd Half - Total", "Over 0.5", "(tg2 > 0.5)", (h, a, i, j) => i + j > 0);
    add("2h-over-1-5", "2nd Half: Over 1.5 Goals", "2nd Half - Total", "Over 1.5", "(tg2 > 1.5)", (h, a, i, j) => i + j > 1);
    add("2h-under-1-5", "2nd Half: Under 1.5 Goals", "2nd Half - Total", "Under 1.5", "(tg2 < 1.5)", (h, a, i, j) => i + j < 2);
  }
  add("dc-1x", `${p.home} or draw`, "Double Chance", "Home or Draw", "(hg >= ag)", (h, a) => h >= a);
  add("dc-x2", `${p.away} or draw`, "Double Chance", "Away or Draw", "(ag >= hg)", (h, a) => a >= h);
  add("dc-12", `${p.home} or ${p.away} to win`, "Double Chance", "Home or Away", "(hg != ag)", (h, a) => h !== a);
  add("win-1", `${p.home} to win`, "Match Result", "Home", "(hg > ag)", (h, a) => h > a);
  add("win-2", `${p.away} to win`, "Match Result", "Away", "(ag > hg)", (h, a) => a > h);
  add("draw", "Draw", "Match Result", "Draw", "(hg == ag)", (h, a) => h === a);
  add("btts-yes", "Both teams to score", "Both Teams To Score", "Yes", "((hg > 0) & (ag > 0))", (h, a) => h > 0 && a > 0);
  add("btts-no", "Not both teams to score", "Both Teams To Score", "No", "(~((hg > 0) & (ag > 0)))", (h, a) => !(h > 0 && a > 0));
  add("home-again", `${p.home} to score ${H ? "again" : ""}`.trim(), "Home Total", `Over ${H}.5`, `(hg > ${H}.5)`, h => h > H);
  add("away-again", `${p.away} to score ${A ? "again" : ""}`.trim(), "Away Total", `Over ${A}.5`, `(ag > ${A}.5)`, (h, a) => a > A);
  // the call: the surest option the game itself raised, more likely than not, at its fair odds
  const live = opts.filter(o => o.p >= 0.5 && o.p <= 0.985 && o.raise >= TIDE_RAISE)
    .map(o => ({ ...o, odds: Math.max(1.01, Math.round(100 / o.p) / 100) })).sort((x, y) => y.p - x.p);
  // the read, in words: where the game is heading, then what lands the call
  const why = [], top = live[0];
  if (td && td.heat >= 0.5 && Math.abs(td.tide) >= 0.25) {
    const s = td.tide > 0 ? 1 : 2, who = s === 1 ? p.home : p.away, r = td.recent, sh = s === 1 ? r.hs : r.as_, on = s === 1 ? r.hst : r.ast, co = s === 1 ? r.hc : r.ac;
    why.push(`${who} are taking over: ${sh} ${sh === 1 ? "shot" : "shots"}${on ? `, ${on} on target` : ""}${co ? `, ${co} ${co === 1 ? "corner" : "corners"}` : ""} in the last ten minutes`);
  } else if (td && td.heat >= 1.4) why.push("the game has opened up, chances at both ends");
  else if (td && td.heat <= 0.45) why.push("the game has gone quiet");
  else if (shots) {
    const [s1, s2] = [shots.hst, shots.ast];
    if (s1 >= s2 + 3) why.push(`${p.home} have ${s1} shots on target to ${s2}`); else if (s2 >= s1 + 3) why.push(`${p.away} have ${s2} shots on target to ${s1}`);
    else why.push(`${s1} shots on target to ${s2}`);
  }
  if (hr) why.push(`${p.home} are down to ten`); if (ar) why.push(`${p.away} are down to ten`);
  if (d < 0) why.push(`${p.home} have to come out`); else if (d > 0) why.push(`${p.away} have to come out`);
  const goals = x => `${x} more ${x === 1 ? "goal" : "goals"}`;
  const over = /^(ft|2h)-over-(\d+)-5$/.exec(top?.id || ""), under = /^ft-under-(\d+)-5$/.exec(top?.id || "");
  if (under) { const room = +under[1] - t; why.push(room ? `up to ${goals(room)} still lands it` : "no more goals lands it"); }
  else if (over) why.push(`${goals(over[1] === "2h" ? +over[2] + 1 - (H2 + A2) : +over[2] + 1 - t)} lands it`);
  const at = x => x ? (x[1] === 1 ? Math.min(x[0], 45) : x[0]) : 0, lg = g.at(-1)?.[2] || 0;
  return { score: `${H}-${A}`, say: why.length ? why.join(", ").replace(/^./, c => c.toUpperCase()) + "." : "", exact: !!shots,
    options: live.slice(0, 6), H, A, rd: reds.length, lastGoal: lg, goalAt: at(g.at(-1)), redAt: at(reds.at(-1)), shots,
    tide: td ? td.tide : null, heat: td ? td.heat : null };
}
// what makes this moment a call: something happened, or the tide turned
function moment(p, last, r, m, atHT) {
  const ago = last || { H: 0, A: 0, rd: 0, at: "", tide: null };
  const fresh = t => last || m - t <= 5;          // what happened long before THE MACHINE first saw the match is no news
  if (r.rd > ago.rd && fresh(r.redAt)) return "A red card changes it.";
  if (r.H + r.A > ago.H + ago.A && fresh(r.goalAt)) return `${r.lastGoal === 1 ? p.home : p.away} just scored.`;
  if (atHT && ago.at !== "HT") return "Half time.";
  if (last && m - last.m < TIDE_GAP) return null;
  if (r.tide !== null && r.heat >= 0.8 && Math.abs(r.tide) >= 0.4) {
    if (!last || last.tide === null || last.tide === undefined || Math.sign(r.tide) !== Math.sign(last.tide)) return "The tide has turned.";
    if (Math.abs(r.tide) - Math.abs(last.tide) >= 0.3) return "The pressure is building.";
  }
  if (!last && m >= 10) return "";                 // a first look: the read says how it stands
  return null;
}
async function liveCalls(picks, ev, ctx, env, tides = []) {
  const out = [];
  for (const p of picks) {
    const e = p.live?.event && ev[p.live.event];
    if (!e || !(e.state === "in" || e.state === "post")) continue;
    const [mi, half] = liveMinute(e.detail), atHT = /^HT$|half/i.test(e.detail || "");
    const m = atHT ? 45 : half === 2 ? mi : half === 1 ? Math.min(mi, 44) : 0;
    let calls = await liveKept(p.live.event, null, ctx, env);
    if (e.state === "in" && m >= 1) {
      const F = e.F || {}, shots = ["hs", "as_", "hst", "ast"].every(k => Number.isFinite(F[k])) ? { hs: F.hs, as_: F.as_, hst: F.hst, ast: F.ast } : null;
      const td = tideOf(await trace(env, p.live.event, m, { ...F, hg: F.hg, ag: F.ag }), m);
      const r = readAt(p, e, m, shots, td), why = moment(p, calls.at(-1), r, m, atHT);
      if (why !== null && r.options.length) {
        const at = atHT ? "HT" : m + "'";
        calls = await liveKept(p.live.event, [...calls, { m, at, H: r.H, A: r.A, rd: r.rd, tide: r.tide, heat: r.heat,
          score: r.score, read: `${why} ${r.say}`.trim(), exact: r.exact,
          t: Date.now(), options: r.options.map(o => ({ id: `${atHT ? "HT" : m}-${o.id}`, label: o.label, market: o.market, selection: o.selection, odds: o.odds, win: o.win })) }].slice(-10), ctx, env, p);
        // 21 Dec 2026: one alert per match, its first call; later reads wait in the app for whoever asks
        if (calls.length === 1) await announce(env);
      }
      if (td) tides.push({ fixture_id: p.fixture_id, tide: td.tide, heat: td.heat, m });
    }
    if (!calls.length) continue;
    const c = calls.at(-1), F = e.F || {};
    const open = e.state === "in" && m - c.m <= LIVE_OPEN && (F.hg ?? c.H) + (F.ag ?? c.A) === c.H + c.A;
    const opt = o => ({ id: o.id, label: o.label, market: o.market, selection: o.selection, odds: o.odds,
      live: { event: p.live.event, slug: p.live.slug, win: o.win, push: null } });
    out.push({ fixture_id: p.fixture_id, event: p.live.event, home: p.home, away: p.away, competition: p.competition, kickoff: p.kickoff,
      look: c.m, at: c.at, ht: c.score, read: c.read, exact: c.exact, open, left: open ? Math.max(1, LIVE_OPEN - (m - c.m)) : 0, options: c.options.map(opt),
      // earlier calls on the same match, so a slip that took one still follows it
      earlier: calls.slice(0, -1).map(x => ({ look: x.m, at: x.at, options: x.options.map(opt) })) });
  }
  return out.sort((a, b) => b.open - a.open || b.look - a.look || new Date(a.kickoff) - new Date(b.kickoff));
}

// ---------------------------------------------------------------- the database (Cloudflare D1, "blackbox")
// What lives here, and nothing else: the live calls (one record every phone shares), the phones that asked for
// alerts, and a count of phones using the app (a random number each phone makes; no names, no accounts).
// THE MACHINE's own memory stays where it is (data/vigil.db with the code). If the database can't answer
// (not there, or past its free daily allowance), everything else carries on as before: DB_OK goes false.
let DB_OK = null;
async function ready(env) {
  if (!env?.DB || DB_OK === false) return false;
  if (DB_OK) return true;
  try {
    await env.DB.batch([
      "CREATE TABLE IF NOT EXISTS calls (ev TEXT PRIMARY KEY, v TEXT, at INTEGER, home TEXT, away TEXT)",
      // subs.endpoint is Ade's keyed hash of the push address; the address itself is sealed in box (ops.js vault)
      "CREATE TABLE IF NOT EXISTS subs (endpoint TEXT PRIMARY KEY, phone TEXT, at INTEGER, box TEXT)",
      "CREATE TABLE IF NOT EXISTS outbox (endpoint TEXT PRIMARY KEY, at INTEGER)",
      "CREATE TABLE IF NOT EXISTS phones (id TEXT PRIMARY KEY, first TEXT, last TEXT, days INTEGER, kind TEXT, home INTEGER)",
      "CREATE TABLE IF NOT EXISTS seen (day TEXT, id TEXT, PRIMARY KEY (day, id))",
      "CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)",
      // THE TIDE: each match being played, minute by minute (kept a day)
      "CREATE TABLE IF NOT EXISTS tide (ev TEXT, m INTEGER, v TEXT, at INTEGER, PRIMARY KEY (ev, m))"].map(q => env.DB.prepare(q)));
    try { await env.DB.prepare("ALTER TABLE subs ADD COLUMN box TEXT").run(); } catch { /* already there */ }
    return DB_OK = true;
  } catch (e) { return DB_OK = false; }
}
// Ade seals push addresses written before the vault (once each; the plain address is then gone from the database)
async function sealOld(env) {
  const rows = (await env.DB.prepare("SELECT endpoint, phone, at FROM subs WHERE box IS NULL LIMIT 50").all()).results || [];
  for (const r of rows) {
    const id = await OPS.tag(env, r.endpoint), box = await OPS.seal(env, r.endpoint);
    await env.DB.batch([env.DB.prepare("DELETE FROM subs WHERE endpoint = ?").bind(r.endpoint),
      env.DB.prepare("INSERT OR REPLACE INTO subs (endpoint, phone, at, box) VALUES (?, ?, ?, ?)").bind(id, r.phone, r.at, box),
      env.DB.prepare("DELETE FROM outbox WHERE endpoint = ?").bind(r.endpoint)]);
  }
  return rows.length;
}
const lagosDay = (ms = Date.now()) => new Date(ms + 3600e3).toISOString().slice(0, 10);
const b64u = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

// a phone says hello once a day: that is the whole of the user count
async function hello(env, body) {
  const id = String(body?.id || "").slice(0, 24), kind = ["android", "iphone", "computer", "app"].includes(body?.kind) ? body.kind : "other";
  if (!/^[a-z0-9]{4,24}$/i.test(id) || !await ready(env)) return;
  const day = lagosDay();
  const fresh = (await env.DB.prepare("INSERT OR IGNORE INTO seen (day, id) VALUES (?, ?)").bind(day, id).run()).meta?.changes;
  if (!fresh) return;
  await env.DB.prepare(`INSERT INTO phones (id, first, last, days, kind, home) VALUES (?1, ?2, ?2, 1, ?3, ?4)
    ON CONFLICT(id) DO UPDATE SET last = ?2, days = days + 1, kind = ?3, home = max(home, ?4)`).bind(id, day, kind, body?.home ? 1 : 0).run();
}
// alerts with the app closed (Web Push, with no message inside: the phone wakes, asks for the newest call and shows it)
async function vapid(env) {
  const get = async () => (await env.DB.prepare("SELECT v FROM kv WHERE k = 'vapid'").first())?.v;
  let v = await get();
  if (!v) {
    const k = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
    v = JSON.stringify({ priv: await crypto.subtle.exportKey("jwk", k.privateKey), pub: b64u(await crypto.subtle.exportKey("raw", k.publicKey)) });
    await env.DB.prepare("INSERT OR IGNORE INTO kv (k, v) VALUES ('vapid', ?)").bind(v).run();
    v = await get();
  }
  return JSON.parse(v);
}
// a new call: every phone with alerts on goes in the outbox (once, however many calls come together)
async function announce(env) {
  try { if (await ready(env)) await env.DB.prepare("INSERT OR IGNORE INTO outbox (endpoint, at) SELECT endpoint, ? FROM subs").bind(Date.now()).run(); } catch {}
}
// the minute watch sends from the outbox: a free worker may make 50 requests a run, so 30 alerts a minute
async function sendOutbox(env) {
  const rows = (await env.DB.prepare("SELECT o.endpoint AS id, s.box FROM outbox o LEFT JOIN subs s ON s.endpoint = o.endpoint ORDER BY o.at LIMIT 30").all()).results || [];
  if (!rows.length) return 0;
  const v = await vapid(env), key = await crypto.subtle.importKey("jwk", v.priv, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const enc = o => b64u(new TextEncoder().encode(JSON.stringify(o))), jwt = {};
  for (const { id, box } of rows) {
    await env.DB.prepare("DELETE FROM outbox WHERE endpoint = ?").bind(id).run();
    const endpoint = box && await OPS.unseal(env, box);
    if (!endpoint) continue;
    try {
      const aud = new URL(endpoint).origin;
      if (!jwt[aud]) { const h = enc({ typ: "JWT", alg: "ES256" }) + "." + enc({ aud, exp: Math.floor(Date.now() / 1e3) + 43200, sub: SITE_URL });
        jwt[aud] = h + "." + b64u(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, new TextEncoder().encode(h))); }
      const r = await fetch(endpoint, { method: "POST", headers: { TTL: "900", Urgency: "high", Authorization: `vapid t=${jwt[aud]}, k=${v.pub}` } });
      if (r.status === 404 || r.status === 410) await env.DB.prepare("DELETE FROM subs WHERE endpoint = ?").bind(id).run();
    } catch {}
  }
  return rows.length;
}
// the newest open calls, for a phone woken by an alert
async function openCalls(env) {
  if (!await ready(env)) return [];
  const rows = (await env.DB.prepare("SELECT v, home, away FROM calls WHERE at >= ? ORDER BY at DESC LIMIT 5").bind(Date.now() - LIVE_OPEN * 6e4).all()).results || [];
  return rows.map(r => { const c = JSON.parse(r.v).at(-1), o = c?.options[0];
    return o && Date.now() - (c.t || 0) <= LIVE_OPEN * 6e4 ? { home: r.home, away: r.away, at: c.at, score: c.score, label: o.label, odds: o.odds, read: c.read } : null; }).filter(Boolean);
}
// Kemi's morning note, for a phone woken in the three hours after she sent it (machine/crew/kemi.py writes it)
async function morningNote(env) {
  try {
    const at = JSON.parse((await env.DB.prepare("SELECT v FROM kv WHERE k = 'kemi_note_at'").first())?.v || "0");
    if (Date.now() - at > 3 * 3600e3) return null;
    const doc = await (await env.ASSETS.fetch(new Request("https://assets/latest.json"))).json();
    return doc.note || null;
  } catch { return null; }
}
// every minute: while a match on the board is being played, THE MACHINE watches it, then the outbox goes out
async function watch(env, ctx) {
  if (!await ready(env)) return { ok: false, reason: "no database" };
  let playing = false;
  try {
    const doc = await (await env.ASSETS.fetch(new Request("https://assets/latest.json"))).json();
    const ko = [...(doc?.fixtures || []), ...(doc?.irrelevant || [])].map(p => Date.parse(p.kickoff)).filter(Number.isFinite);
    playing = ko.some(k => Date.now() >= k && Date.now() - k <= 150 * 6e4);
  } catch {}
  if (playing) try { await tickets(env, ctx); } catch {}
  const sent = await sendOutbox(env);
  // THE MIND, always on: one agent's round a minute, each on its own beat (mind.js)
  let agent = null;
  try { agent = await MIND.pulse(env, { dispatch: async () => !!env.GH_TOKEN && await dispatch(env, ...NIGHT), flush: () => sendOutbox(env),
                                         seal: () => sealOld(env), announce: () => announce(env) }); } catch {}
  return { ok: true, playing, sent, agent };
}
const SITE_URL = "https://the-machine.showemimomichael99.workers.dev";

// ---------------------------------------------------------------- alarm clock
// GitHub runs its own schedules hours late, but runs started on request
// begin at once. Cloudflare's timers are on time, so they make the request.
// Needs the secret GH_TOKEN (a GitHub token allowed to run this repo's Actions).
const REPO = "Saintx10/pick-engine";
// one night run (00:00 Lagos since 18 Dec 2026, no waiting inside it) and nothing else
const NIGHT = ["daily.yml", { mode: "auto" }];

async function dayNeedsRedo(env) {
  try {
    const doc = await (await env.ASSETS.fetch(new Request("https://assets/latest.json"))).json();
    const today = new Date(Date.now() + 3600e3).toISOString().slice(0, 10);   // Lagos
    // if the night run made today's board but published nothing by mistake -> redo it;
    // else if the board is still yesterday's after 04:00 Lagos (the night run and its backup both failed) -> run it again,
    // once an hour until 17:00 Lagos, so the day is never left without a board when nobody is watching
    if (doc.date === today) return !doc.pick_bar && !(doc.fixtures || []).length;
    const h = new Date().getUTCHours();
    return h >= 3 && h <= 16;
  } catch { return false; }
}


async function dispatch(env, workflow, inputs) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "vigil-alarm" },
    body: JSON.stringify(inputs ? { ref: "main", inputs } : { ref: "main" }) });
  return r.status === 204;
}

// 23:00 UTC = 00:00 Lagos the night run (18 Dec 2026, Admin: "every night at 12 AM it relearns everything");
// every hour at :50 the mechanic's check: a day without a board (or one that published nothing by mistake) is run
// again, once an hour from 04:00 to 17:00 Lagos, so the day is never left empty
async function ring(env, cron) {
  if (!env.GH_TOKEN) return { ok: false, reason: "GH_TOKEN not set" };
  const night = [23, 0, 1].includes(new Date().getUTCHours());   // the night run is at work (00:00-02:30 Lagos)
  if (cron === "50 * * * *" && (night || !await dayNeedsRedo(env))) return { ok: true, skipped: true };
  return { ok: await dispatch(env, ...NIGHT) };
}

// ---------------------------------------------------------------------- route
// ------------------------------------------------------------ TODAY'S FIXTURES (16 Dec, Michael)
// Every match today in every league Blackbox covers, with the goals THE MACHINE expects each side to score.
// Two parts, so each call stays well inside Cloudflare's limit on outside requests. Ratings come from the night
// run (app/ratings.json, machine/elo.export_app); a team it has no rating for is read from this season's
// record on ESPN instead, and the app says so.
const FX_PARTS = [
  ["eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "ned.1", "por.1",
   "eng.2", "sco.1", "bel.1", "tur.1", "gre.1", "ger.2", "ita.2", "esp.2", "fra.2", "eng.fa", "eng.league_cup", "arg.1", "bra.1"],
  ["usa.1", "eng.3", "eng.4", "eng.5", "sco.2", "aut.1", "den.1", "nor.1", "rou.1", "swe.1", "sui.1",
   "jpn.1", "mex.1", "irl.1", "fin.1", "chn.1", "esp.copa_del_rey", "ita.coppa_italia", "ger.dfb_pokal", "sco.tennents", "ned.cup"]];
const FX_LATE = new Set(["usa.1", "arg.1", "bra.1", "mex.1"]);
const FX_SWAP = { "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "å": "a", "Å": "A", "ß": "ss", "ı": "i", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D" };
const fxNorm = n => String(n || "").replace(/[øØæÆåÅßıłŁđĐ]/g, c => FX_SWAP[c]).normalize("NFKD").replace(/[^\x00-\x7f]/g, "")
  .toLowerCase().replace(/[^a-z0-9.' ]+/g, " ").replace(/\s+/g, " ").trim();
function fxRatings(R) {
  const stop = new Set(R.stop || []), tok = n => new Set(fxNorm(n).split(/[\s.\-/']+/).filter(t => t && !stop.has(t)));
  const names = Object.keys(R.clubs || {}), toks = new Map(names.map(n => [n, tok(n)]));
  const inside = (a, b) => [...a].every(x => b.has(x));
  return name => {
    const k = fxNorm(name), al = (R.alias || {})[k];
    if (al && R.clubs[al]) return R.clubs[al];
    if (R.clubs[k]) return R.clubs[k];
    if ((R.deny || []).includes(k)) return null;
    const te = tok(name); if (!te.size) return null;
    const c = names.filter(n => toks.get(n).size && (inside(toks.get(n), te) || inside(te, toks.get(n)))).sort((a, b) => R.clubs[b][1] - R.clubs[a][1]);
    if (!c.length || (c.length > 1 && R.clubs[c[0]][1] < 3 * R.clubs[c[1]][1])) return null;
    return R.clubs[c[0]];
  };
}
// this season's record, "W-D-L", as a rating: points per game around an ordinary 1.35, trusted more as games pass
function fxForm(team) {
  const rec = (team.records || []).find(r => /^\d+-\d+-\d+$/.test(r.summary || ""));
  if (!rec) return null;
  const [w, d, l] = rec.summary.split("-").map(Number), gp = w + d + l;
  if (!gp) return null;
  return 1500 + (gp / (gp + 5)) * ((3 * w + d) / gp - 1.35) * 220;
}
// ---------------------------------------------------------------- one match's page: form, lineups, numbers
// The same ESPN match summary THE MACHINE already reads for team sheets (machine/players.py), trimmed to what a
// match page shows. Lineups appear about an hour before kickoff; the numbers once the match starts.
const STAT_ROWS = [["possessionPct", "Possession", "%"], ["totalShots", "Shots"], ["shotsOnTarget", "On target"], ["wonCorners", "Corners"],
  ["foulsCommitted", "Fouls"], ["yellowCards", "Yellow cards"], ["redCards", "Red cards"]];
async function matchInfo(ctx, slug, id) {
  if (!/^[a-z0-9.]+$/.test(slug) || !/^\d+$/.test(id)) return { error: "bad match" };
  let d;
  try { d = await cachedFetch(`https://site.api.espn.com/apis/site/v2/sports/soccer/${slug}/summary?event=${id}`, 60, ctx); }
  catch (e) { return { error: "no summary" }; }
  const side = (arr, ha) => (arr || []).find(x => x.homeAway === ha) || {};
  const comp = d.header?.competitions?.[0]?.competitors || [];
  const form = { home: side(comp, "home").team?.form || "", away: side(comp, "away").team?.form || "" };
  const lineup = ha => {
    const r = side(d.rosters, ha), xi = (r.roster || []).filter(x => x.starter);
    if (xi.length < 11) return null;
    const bench = (r.roster || []).filter(x => !x.starter);
    return { formation: r.formation || "", xi: xi.map(x => ({ n: x.jersey || "", name: x.athlete?.displayName || "", pos: x.position?.abbreviation || "", off: !!x.subbedOut })),
      on: bench.filter(x => x.subbedIn).map(x => x.athlete?.displayName || "") };
  };
  const stat = (ha, k) => (side(d.boxscore?.teams, ha).statistics || []).find(x => x.name === k)?.displayValue;
  const stats = STAT_ROWS.map(([k, label, unit]) => ({ label, unit: unit || "", home: stat("home", k), away: stat("away", k) }))
    .filter(x => x.home != null && x.away != null && !(x.home === "0" && x.away === "0"));
  const started = (d.header?.competitions?.[0]?.status?.type?.state || "pre") !== "pre";
  return { form, lineups: { home: lineup("home"), away: lineup("away") }, stats: started ? stats : [] };
}
async function fixtures(env, ctx, part) {
  const day = lagosDay(), cache = caches.default, key = new Request(`https://blackbox.internal/fixtures/${part}/${day}`);
  const hit = await cache.match(key); if (hit) return hit.json();
  const R = await env.ASSETS.fetch(new Request("https://assets/ratings.json")).then(r => r.json()).catch(() => null);
  const rate = R ? fxRatings(R) : () => null, gm = R?.goals?.clubs || { a_h: 0.32, a_a: 0.27, b: 0.67 }, adv = R?.home_adv?.clubs ?? 55;
  // ESPN refuses a date range (400 since Dec 2026), so one day per request: the Lagos day, and for the Americas
  // also the day before (their late kickoffs land after midnight in Lagos but on ESPN's previous day)
  const ymd = ms => new Date(ms).toISOString().slice(0, 10).replace(/-/g, "");
  const noon = Date.parse(day + "T11:00:00Z");
  let failed = 0;
  const leagues = await Promise.all((FX_PARTS[part] || []).map(async slug => {
    try {
      const days = FX_LATE.has(slug) ? [noon - 864e5, noon] : [noon];
      const one = t => cachedFetch(`https://site.api.espn.com/apis/site/v2/sports/soccer/${slug}/scoreboard?dates=${ymd(t)}`, 90, ctx);
      const sbs = await Promise.all(days.map(t => one(t).catch(() => one(t))));   // a failed read is tried once more
      const name = sbs[0].leagues?.[0]?.name || slug, list = [], seen = new Set();
      for (const e of sbs.flatMap(sb => sb.events || [])) {
        if (seen.has(e.id)) continue; seen.add(e.id);
        const t = Date.parse(e.date); if (!Number.isFinite(t) || lagosDay(t) !== day) continue;
        const c = e.competitions?.[0] || {}, side = Object.fromEntries((c.competitors || []).map(x => [x.homeAway, x]));
        if (!side.home || !side.away) continue;
        const st = c.status?.type || e.status?.type || {};
        const rh = rate(side.home.team?.displayName), ra = rate(side.away.team?.displayName);
        let x, basis;
        if (rh && ra) { x = (rh[0] + (c.neutralSite ? 0 : adv) - ra[0]) / 400; basis = "ratings"; }
        else { const fh = fxForm(side.home), fa = fxForm(side.away);
          x = ((fh ?? 1500) + (c.neutralSite ? 0 : adv) - (fa ?? 1500)) / 400; basis = fh != null && fa != null ? "form" : "thin"; }
        const lh = Math.exp(gm.a_h + gm.b * x), la = Math.exp(gm.a_a - gm.b * x);
        const team = s => ({ name: s.team?.displayName || "?", logo: s.team?.logo || "", score: s.score ?? null });
        list.push({ id: String(e.id), kickoff: e.date, state: st.state || "pre", detail: st.shortDetail || "", clock: c.status?.displayClock || "",
          home: team(side.home), away: team(side.away), lam: [Math.round(lh * 1000) / 1000, Math.round(la * 1000) / 1000], basis });
      }
      list.sort((a, b) => Date.parse(a.kickoff) - Date.parse(b.kickoff));
      return list.length ? { slug, name, fixtures: list } : null;
    } catch { failed++; return null; }
  }));
  const out = { date: day, part, leagues: leagues.filter(Boolean) };
  if (failed === (FX_PARTS[part] || []).length) return { ...out, error: "fixtures unavailable" };  // never cache a total failure
  const live = out.leagues.some(l => l.fixtures.some(f => f.state === "in"));
  // 17 Dec 2026: EVERY MATCH showed 4 games, then 25: a list with leagues missing was kept for five minutes.
  // Now a list with any league missing says so (the app keeps what it had) and is kept for 15 seconds only.
  if (failed) out.partial = failed;
  ctx.waitUntil(cache.put(key, new Response(JSON.stringify(out), { headers: { "Cache-Control": `max-age=${failed ? 15 : live ? 60 : 300}` } })));
  return out;
}

// The Android app (16 Dec, Michael): /get-app sends the phone to the newest APK that android.yml published as a
// GitHub release. GitHub is asked at most once an hour; if it can't be reached, the releases page opens instead.
const RELEASES = "https://github.com/Saintx10/pick-engine/releases/latest";
async function getApp(ctx) {
  const key = new Request("https://blackbox.internal/get-app"), cache = caches.default;
  let url = (await cache.match(key))?.headers.get("x-apk");
  if (!url) {
    try {
      const r = await fetch("https://api.github.com/repos/Saintx10/pick-engine/releases/latest",
        { headers: { "User-Agent": "blackbox-worker", Accept: "application/vnd.github+json" } });
      const asset = r.ok ? (await r.json()).assets?.find(x => /\.apk$/i.test(x.name)) : null;
      url = asset?.browser_download_url || "";
      if (url.startsWith("https://github.com/Saintx10/pick-engine/releases/download/"))
        ctx.waitUntil(cache.put(key, new Response("", { headers: { "x-apk": url, "Cache-Control": "max-age=3600" } })));
      else url = "";
    } catch { url = ""; }
  }
  return Response.redirect(url || RELEASES, 302);
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(event.cron === "* * * * *" ? watch(env, ctx)
      : Promise.all([ring(env, event.cron), event.cron === "50 * * * *" ? OPS.hourly(env) : null]));
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url), p = url.pathname;
    const w = await OPS.who(request, env);
    // the admin console and its API
    if (p === "/admin" || p === "/admin/") return OPS.harden(new Response(ADMIN_HTML, { headers: {
      "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" } }),
      { "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'" });
    if (p.startsWith("/api/admin/")) {
      if (OPS.limited("a" + w, 60)) { ctx.waitUntil(OPS.audit(env, w, "rate_limited", p)); return OPS.json({ error: "slow down" }, 429); }
      await ready(env);          // the user-side tables (phones, seen, calls) exist before the console reads them
      return OPS.admin(request, env, ctx, url, w);
    }
    // the night run's internal files are not for the public
    if (OPS.INTERNAL.has(p) || p === "/stats.html") { ctx.waitUntil(OPS.audit(env, w, "blocked", p)); return OPS.json({ error: "not found" }, 404); }
    if (p.startsWith("/api/") && OPS.limited(w, 240)) { ctx.waitUntil(OPS.audit(env, w, "rate_limited", p)); return OPS.json({ error: "slow down" }, 429); }
    if (p === "/api/e" && request.method === "POST") {
      try { const b = await request.json(); ctx.waitUntil(OPS.track(env, b)); } catch {}
      return respond({ ok: true }, 0);
    }
    if (p === "/api/headlines") {  // raw headlines about a club (for the night run's team news reading)
      if (env.AGENT_KEY && (request.headers.get("Authorization") || "") !== "Bearer " + env.AGENT_KEY) return OPS.json({ error: "no" }, 401);
      const q = url.searchParams.get("q") || "";
      if (!q || q.length > 80) return respond({ error: "q required" }, 0);
      try {
        // kind=presser: what the manager said in his press conference, as the papers reported it
        const what = url.searchParams.get("kind") === "presser" ? `"${q}" press conference` : `"${q}" injury news`;
        const r = await fetch(bing(what), { headers: { "User-Agent": "Mozilla/5.0 (Vigil)" }, cf: { cacheTtl: 1800 } });
        const items = parseRSS(await r.text()).map(it => ({ title: it.title, summary: it.summary, date: it.date, source: it.source }));
        return respond({ items }, 1800);
      } catch { return oops(); }
    }
    if (url.pathname === "/api/tickets") {
      // if-then-else, so the app always has something true to show:
      // a copy made in the last 10 seconds -> that copy; else build it now -> keep it as the last good copy;
      // building failed -> the last good copy (marked stale); none at all -> the error.
      const cache = typeof caches !== "undefined" ? caches.default : null;
      const fresh = new Request("https://vigil-cache.internal/tickets/fresh"), good = new Request("https://vigil-cache.internal/tickets/good");
      const hit = cache && await cache.match(fresh);
      if (hit) return respond(await hit.json(), 0);
      try {
        const doc = await tickets(env, ctx);
        if (doc.partial) {   // the scores could not all be read this time: the last good copy is truer
          const last = cache && await cache.match(good);
          if (last) return respond({ ...(await last.json()), stale: true }, 0);
          return respond(doc, 0);
        }
        if (cache) {
          const body = JSON.stringify(doc);
          ctx.waitUntil(Promise.all([
            cache.put(fresh, new Response(body, { headers: { "Cache-Control": "public, max-age=10" } })),
            cache.put(good, new Response(body, { headers: { "Cache-Control": "public, max-age=86400" } }))]));
        }
        return respond(doc, 0);
      } catch (e) {
        const last = cache && await cache.match(good);
        if (last) return respond({ ...(await last.json()), stale: true }, 0);
        return oops();
      }
    }
    if (url.pathname === "/api/live") {   // the state of the Machine's matches while they are played
      const slugs = [...new Set((url.searchParams.get("slugs") || "").split(",").filter(s => /^[a-z0-9._]+$/.test(s)))];
      return respond({ at: new Date().toISOString(), events: await live(slugs, ctx) }, 0);
    }
    if (url.pathname === "/api/hello" && request.method === "POST") {
      try { await hello(env, await request.json()); } catch {}
      return respond({ ok: true }, 0);
    }
    if (url.pathname === "/api/calls") return respond({ calls: await openCalls(env), note: await morningNote(env) }, 0);
    if (url.pathname === "/api/push") {
      if (!await ready(env)) return respond({ error: "alerts are resting" }, 0);
      if (request.method === "GET") return respond({ key: (await vapid(env)).pub }, 0);
      try {
        const b = await request.json(), ep = String(b?.endpoint || "");
        if (!/^https:\/\/[^\s]{10,600}$/.test(ep)) return respond({ error: "endpoint" }, 0);
        const id = await OPS.tag(env, ep);
        if (b.off) await env.DB.prepare("DELETE FROM subs WHERE endpoint = ? OR endpoint = ?").bind(id, ep).run();
        else await env.DB.prepare("INSERT OR REPLACE INTO subs (endpoint, phone, at, box) VALUES (?, ?, ?, ?)").bind(id, String(b.id || "").slice(0, 24), Date.now(), await OPS.seal(env, ep)).run();
        return respond({ ok: true }, 0);
      } catch (e) { return respond({ error: "bad request" }, 0); }
    }
    if (url.pathname === "/get-app") return getApp(ctx);
    if (url.pathname === "/api/match") return respond(await matchInfo(ctx, url.searchParams.get("slug") || "", url.searchParams.get("id") || ""), 60);
    if (url.pathname === "/api/fixtures") return respond(await fixtures(env, ctx, Math.min(1, Math.max(0, Number(url.searchParams.get("part")) || 0))), 30);
    if (p === "/api/slip") {
      if (request.method === "POST") { if (OPS.limited("s" + w, 12)) return OPS.json({ error: "slow down" }, 429); try { return respond(await OPS.keepSlip(env, await request.json()), 0); } catch { return respond({ error: "slip" }, 0); } }
      return respond(await OPS.readSlip(env, url.searchParams.get("c") || ""), 300);
    }
    if (p === "/api/tone") return respond((await OPS.tone(env)) || { mood: "steady" }, 300);
    if (p === "/api/mind") {   // THE MIND and the user numbers for the CORE screen (counts only)
      await ready(env);
      try { const m = await OPS.mind(env); Object.assign(m, await MIND.minds(env)); return respond(m, 30); }
      catch { return respond({ agents: [], brains: [], people: null }, 30); }
    }
    if (p === "/api/word") return respond((await MIND.lookup(env, url.searchParams.get("t") || "")) || { error: "unknown" }, 3600);
    // which version of Blackbox is live (17 Dec 2026): Cloudflare's own id and time for this deploy, and the app's
    if (p === "/api/version") return respond({ build: BUILD, app: APP_CACHE, deploy: env.CF_VERSION_METADATA ?
      { id: env.CF_VERSION_METADATA.id, tag: env.CF_VERSION_METADATA.tag || null, at: env.CF_VERSION_METADATA.timestamp || null } : null }, 0);
    if (url.pathname.startsWith("/api/")) return respond({ error: "unknown endpoint" }, 0);
    return OPS.harden(await env.ASSETS.fetch(request));
  },
};
