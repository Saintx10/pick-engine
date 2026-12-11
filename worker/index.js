// Vigil (Cloudflare Worker): serves the app and three small endpoints.
//   /api/tickets    the two tickets of the day (CLIMB, ANCHOR), each leg settled live
//   /api/live       the state of the Machine's matches while they are played (ESPN)
//   /api/headlines  raw headlines about a club, for the team-news reader (Bing News RSS)
//   /api/alarm      whether the alarm that wakes the Machine can reach GitHub
// Hourly and nightly alarms dispatch the Machine's runs on GitHub Actions.

// ------------------------------------------------------------------ helpers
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
const respond = (data, maxAge = 60) => new Response(JSON.stringify(data), {
  headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${maxAge}`, "Access-Control-Allow-Origin": "*" } });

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
  const cnt = (t, red, half) => cards.filter(x => x[2] === t && x[3] === red && (!half || x[1] === half)).length;
  const hy = cnt(1, false), ay = cnt(2, false), hy1 = cnt(1, false, 1), ay1 = cnt(2, false, 1);
  const hr = Math.min(cnt(1, true), 1), ar = Math.min(cnt(2, true), 1), hr1 = Math.min(cnt(1, true, 1), 1), ar1 = Math.min(cnt(2, true, 1), 1);
  Object.assign(F, { hr, ar, hr1, ar1, rd: hr + ar, rd1: hr1 + ar1, hbk: hy + 2 * hr, abk: ay + 2 * ar,
    hbk1: hy1 + 2 * hr1, abk1: ay1 + 2 * ar1, hbp: 10 * hy + 25 * hr, abp: 10 * ay + 25 * ar,
    cd: hy + ay + hr + ar, cd1: hy1 + ay1 + hr1 + ar1, fb: cards[0]?.[2] || 0, fb1: cards.find(x => x[1] === 1)?.[2] || 0,
    pens: scorers.filter(s => s[4]).length });
  F.bk = F.hbk + F.abk; F.bk1 = F.hbk1 + F.abk1; F.bp = F.hbp + F.abp; F.bp1 = 10 * (hy1 + ay1) + 25 * (hr1 + ar1); F.cd2 = F.cd - F.cd1;
  const stat = (x, name) => { const s = (x.statistics || []).find(s => s.name === name); return s ? Number(s.displayValue) : null; };
  const hc = stat(side.home, "wonCorners"), ac = stat(side.away, "wonCorners");
  if (hc !== null && ac !== null) Object.assign(F, { hc, ac, tc: hc + ac });
  const st = c.status?.type || e.status?.type || {};
  // 9 Dec 2026: ESPN calls a suspended, postponed or abandoned match "post" but not completed (Rayo v
  // Athletic showed FULL TIME 0-0 before kickoff). Such a match is "halt": no score is judged.
  const halt = st.state === "post" && st.completed === false;
  return { state: halt ? "halt" : st.state, detail: halt ? (st.description || st.detail || "Suspended") : (st.shortDetail || st.detail),
           clock: c.status?.displayClock,
           score: `${F.hg}-${F.ag}`, F, scorers: scorers.filter(s => !s[5]).map(s => [s[0], s[1], s[2], s[3]]) };
}

async function live(slugs, ctx) {
  const today = new Date(Date.now() + 3600e3), y = new Date(today - 864e5);
  const d = x => x.toISOString().slice(0, 10).replace(/-/g, "");
  const out = {};
  for (const slug of slugs.slice(0, 20)) {
    for (const day of [d(y), d(today)]) {
      try {
        const j = await cachedFetch(`https://site.api.espn.com/apis/site/v2/sports/soccer/${slug}/scoreboard?dates=${day}`, 60, ctx, "json");
        for (const e of j.events || []) { const f = liveFacts(e); if (f) out[e.id] = f; }
      } catch (e) { /* that board is unavailable for a minute */ }
    }
  }
  return out;
}

// ---------------------------------------------------------------- settling a leg live
// Each ticket leg settled by the same rule the Machine grades it by.
const pyToJs = s => s.replace(/~/g, "!").replace(/&/g, "&&").replace(/\|/g, "||");
const sameName = (a, b) => { const n = x => x.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  a = n(a); b = n(b); return a === b || (a.split(" ").at(-1) === b.split(" ").at(-1) && a[0] === b[0]); };
function standing(l, ev) {
  const F = { ...ev.F };
  if (l.player) {
    const mine = ev.scorers.filter(s => sameName(s[3], l.player)), all = ev.scorers;
    Object.assign(F, { pg: mine.length, pg1: mine.filter(s => s[1] === 1).length, pg2: mine.filter(s => s[1] === 2).length,
      pg10: mine.filter(s => s[0] <= 10).length, pfirst: !!all[0] && sameName(all[0][3], l.player),
      plast: !!all.at(-1) && sameName(all.at(-1)[3], l.player) });
  }
  const run = expr => Function(...Object.keys(F), `return (${pyToJs(expr)});`)(...Object.values(F));
  try { if (l.push && run(l.push)) return "void"; return run(l.win) ? "win" : "lose"; } catch { return null; }
}
// ---------------------------------------------------------------- the two tickets, settled live
// app/tickets.json (machine/tickets.py) with each leg of the day's tickets coloured from ESPN while played.
async function tickets(env, ctx) {
  const doc = await (await env.ASSETS.fetch(new Request("https://assets/tickets.json"))).json().catch(() => ({}));
  const day = (doc.days || []).find(d => d.date === doc.today);
  const legs = day ? ["climb", "anchor"].flatMap(k => (day[k] && day[k].legs) || []) : [];
  const slugs = [...new Set(legs.map(l => l.live?.slug).filter(Boolean))];
  const ev = slugs.length ? await live(slugs, ctx) : {};
  for (const d of doc.days || []) for (const k of ["climb", "anchor"]) for (const l of (d[k] && d[k].legs) || []) {
    const e = d === day && l.live && ev[l.live.event];
    l.state = e?.state || (l.result ? "post" : "pre");
    l.score = e?.score || null;
    l.standing = l.result || (e && e.state !== "pre" && e.state !== "halt" ? standing(l.live, e) : null);
    delete l.live;
  }
  return doc;
}

// ---------------------------------------------------------------- alarm clock
// GitHub runs its own schedules hours late, but runs started on request
// begin at once. Cloudflare's timers are on time, so they make the request.
// Needs the secret GH_TOKEN (a GitHub token allowed to run this repo's Actions).
const REPO = "Saintx10/pick-engine";
// UTC times: 00:15 and 00:45 UTC = 01:15 and 01:45 Lagos, just after the
// API's daily quota resets; Monday 02:41 UTC = weekly dream (written MON: Cloudflare counts weekdays from
// Sunday = 1, so "1" ran it on Sundays until 8 Dec)
// UTC. 23:00 night run (+23:35 retry), Monday shadow review, and an hourly alarm that starts the
// daily extras below and redoes a day published empty by mistake.
const ALARMS = { "0 23 * * *": ["daily.yml", { mode: "auto" }], "35 23 * * *": ["daily.yml", { mode: "auto" }],
  "41 2 * * MON": ["dream.yml", null], "50 * * * *": ["daily.yml", { mode: "teamsheet" }] };

async function dayNeedsRedo(env) {
  try {
    const doc = await (await env.ASSETS.fetch(new Request("https://assets/latest.json"))).json();
    const today = new Date(Date.now() + 3600e3).toISOString().slice(0, 10);   // Lagos
    return doc.date === today && !doc.pick_bar && !(doc.fixtures || []).length;
  } catch { return false; }
}

// GitHub's own timer has started these 8-10 hours late (Dec 2026), so the hourly alarm starts them on time:
// Wikipedia at 22:50 Lagos (before the night run), the self-upgrade check at 04:50 Lagos (after it).
// Both are safe to start twice: the upgrade skips until 3 days have passed, Wikipedia just reads again.
// 10 Dec 2026: GitHub's own timer skipped every manager watch on 9 Dec, so the worker starts it (every 2 hours,
// 08:50 to 22:50 Lagos) as it starts the rest
const DAILY_EXTRAS = { 21: ["wiki.yml", "managerwatch.yml"], 3: ["upgrade.yml"], 7: ["managerwatch.yml"], 9: ["managerwatch.yml"],
                       11: ["managerwatch.yml"], 13: ["managerwatch.yml"], 15: ["managerwatch.yml"], 17: ["managerwatch.yml"],
                       19: ["managerwatch.yml"] };

async function dispatch(env, workflow, inputs) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "vigil-alarm" },
    body: JSON.stringify(inputs ? { ref: "main", inputs } : { ref: "main" }) });
  return r.status === 204;
}

async function ring(env, cron) {
  const extra = cron === "50 * * * *" && env.GH_TOKEN ? DAILY_EXTRAS[new Date().getUTCHours()] : null;
  if (extra) for (const w of extra) await dispatch(env, w, null);
  // A day made without the blind-tested bar published nothing by mistake: the Machine redoes it itself.
  const night = [23, 0, 1].includes(new Date().getUTCHours());   // the night run is at work (00:00-02:00 Lagos)
  const redo = cron === "50 * * * *" && !night && await dayNeedsRedo(env);
  if (redo) cron = "0 23 * * *";
  else if (cron === "50 * * * *" && night) return { ok: true, skipped: "the night run is at work", extra };
  // 11 Dec 2026: the hourly team-sheet check went with the old picks (the tickets are made once a day)
  else if (cron === "50 * * * *") return { ok: true, skipped: "no hourly check", extra };
  const [workflow, inputs] = ALARMS[cron] || [];
  if (!workflow || !env.GH_TOKEN) return { ok: false, reason: env.GH_TOKEN ? "no alarm for " + cron : "GH_TOKEN not set" };
  return { ok: await dispatch(env, workflow, inputs), extra };
}

// ---------------------------------------------------------------------- route
export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(ring(env, event.cron));
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/headlines") {  // raw headlines about a club (for team news reading)
      const q = url.searchParams.get("q") || "";
      if (!q || q.length > 80) return respond({ error: "q required" }, 0);
      try {
        // kind=presser: what the manager said in his press conference, as the papers reported it
        const what = url.searchParams.get("kind") === "presser" ? `"${q}" press conference` : `"${q}" injury news`;
        const r = await fetch(bing(what), { headers: { "User-Agent": "Mozilla/5.0 (Vigil)" }, cf: { cacheTtl: 1800 } });
        const items = parseRSS(await r.text()).map(it => ({ title: it.title, summary: it.summary, date: it.date, source: it.source }));
        return respond({ items }, 1800);
      } catch (e) { return respond({ error: String(e.message || e) }, 0); }
    }
    if (url.pathname === "/api/tickets") {
      try { return respond(await tickets(env, ctx), 0); } catch (e) { return respond({ error: String(e.message || e) }, 0); }
    }
    if (url.pathname === "/api/live") {   // the state of the Machine's matches while they are played
      const slugs = [...new Set((url.searchParams.get("slugs") || "").split(",").filter(s => /^[a-z0-9._]+$/.test(s)))];
      return respond({ at: new Date().toISOString(), events: await live(slugs, ctx) }, 0);
    }
    if (url.pathname === "/api/alarm") {
      let github = null;
      if (env.GH_TOKEN && url.searchParams.has("check")) {  // read-only: can the token see the workflow?
        const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/daily.yml`, {
          headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "vigil-alarm" } });
        github = r.status;
      }
      return respond({ token_set: !!env.GH_TOKEN, github, alarms: Object.keys(ALARMS) }, 0);
    }
    if (url.pathname.startsWith("/api/")) return respond({ error: "unknown endpoint" }, 0);
    return env.ASSETS.fetch(request);
  },
};
