// Vigil hub program (Cloudflare Worker).
// Serves the app's static files and four live endpoints for the Clubs tab:
//   /api/hub/<id>/news     headlines about the club and everyone tied to it
//   /api/hub/<id>/matches  next / live / last matches, form, Vigil's pick
//   /api/hub/<id>/info     league table, squad, videos, club summary
//   /api/hub/messi/stats   Messi's numbers from his recent matches
// Sources are free and public: Google News RSS, ESPN's public JSON,
// YouTube channel RSS and Wikipedia. Everything is cached for a few minutes.

const ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer";
const ESPN_V2 = "https://site.api.espn.com/apis/v2/sports/soccer";

export const HUBS = {
  liverpool: {
    name: "Liverpool", match: ["Liverpool"],
    teams: [{ id: "364", label: "Liverpool", leagues: ["eng.1", "uefa.champions", "eng.fa:board", "eng.league_cup:board"], roster: "eng.1" }],
    table: "eng.1", wiki: "Liverpool_F.C.", youtube: "UC9LQwHZoucFT94I2h6JOcjw",
    feeds: ["https://feeds.bbci.co.uk/sport/football/teams/liverpool/rss.xml", "https://www.theguardian.com/football/liverpool/rss",
      "https://www.skysports.com/rss/11669", "espn:eng.1:364"],
    club: ['"Liverpool FC"', 'Liverpool Anfield'],
    legends: ["Jürgen Klopp", "Steven Gerrard", "Jamie Carragher", "Kenny Dalglish", "Ian Rush", "Robbie Fowler",
      "Michael Owen", "Fernando Torres", "Luis Suárez", "Philippe Coutinho", "Sadio Mané", "Roberto Firmino",
      "Jordan Henderson", "Trent Alexander-Arnold", "Xabi Alonso", "Javier Mascherano", "Rafael Benítez",
      "Daniel Sturridge", "Raheem Sterling", "Fabinho", "Georginio Wijnaldum", "James Milner", "Divock Origi",
      "Dirk Kuyt", "Pepe Reina", "John Barnes", "Graeme Souness", "Sami Hyypiä", "Joel Matip", "Thiago Alcântara"],
  },
  barcelona: {
    name: "Barcelona", match: ["Barcelona"],
    teams: [{ id: "83", label: "Barcelona", leagues: ["esp.1", "uefa.champions", "esp.copa_del_rey:board", "esp.super_cup:board"], roster: "esp.1" }],
    table: "esp.1", wiki: "FC_Barcelona", youtube: "UC14UlmYlSNiQCBe9Eookf_A",
    feeds: ["https://feeds.bbci.co.uk/sport/football/teams/barcelona/rss.xml", "espn:esp.1:83"],
    club: ['"FC Barcelona"', 'Barça LaLiga'],
    legends: ["Xavi Hernández", "Andrés Iniesta", "Carles Puyol", "Ronaldinho", "Samuel Eto'o", "Neymar",
      "Luis Suárez", "Gerard Piqué", "Sergio Busquets", "Jordi Alba", "Pep Guardiola", "Rivaldo", "Thierry Henry",
      "Dani Alves", "Hristo Stoichkov", "Luis Enrique", "Ronald Koeman", "Víctor Valdés", "Ivan Rakitić",
      "Lionel Messi", "Johan Cruyff", "Ronaldo Nazário", "Patrick Kluivert", "Deco", "Javier Mascherano"],
  },
  messi: {
    name: "Messi", match: ["Inter Miami", "Argentina"], player: "Lionel Messi",
    teams: [
      { id: "20232", label: "Inter Miami", leagues: ["usa.1", "concacaf.champions:board", "concacaf.leagues.cup:board"], roster: "usa.1" },
      { id: "202", label: "Argentina", leagues: ["fifa.friendly", "fifa.worldq.conmebol", "fifa.world:board", "conmebol.america:board"], roster: "fifa.friendly" },
    ],
    table: "usa.1", wiki: "Lionel_Messi", youtube: "UCcFuqX01k0dCBULXl1YvCsA",
    feeds: ["espn:usa.1:20232"],
    club: ['"Inter Miami"', 'Argentina Scaloni', '"Leo Messi"'],
    legends: ["Luis Suárez", "Sergio Busquets", "Jordi Alba", "Javier Mascherano", "Lionel Scaloni", "David Beckham",
      "Ángel Di María", "Sergio Agüero", "Rodrigo De Paul"],
  },
};

const LEAGUE_NAMES = {
  "eng.1": "Premier League", "uefa.champions": "Champions League", "eng.fa": "FA Cup", "eng.league_cup": "League Cup",
  "esp.1": "LaLiga", "esp.copa_del_rey": "Copa del Rey", "esp.super_cup": "Supercopa", "usa.1": "MLS",
  "concacaf.champions": "CONCACAF Champions Cup", "concacaf.leagues.cup": "Leagues Cup", "usa.open": "US Open Cup",
  "fifa.friendly": "International friendly", "fifa.worldq.conmebol": "World Cup qualifier", "fifa.world": "World Cup",
  "conmebol.america": "Copa América",
};

const TTL = { news: 600, schedule: 600, live: 45, table: 1800, roster: 43200, videos: 1800, wiki: 86400, summary: 21600 };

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

const ERRORS = [];
const settle = async (promises) => (await Promise.allSettled(promises)).map(p => {
  if (p.status === "fulfilled") return p.value;
  ERRORS.push(String(p.reason?.message || p.reason).slice(0, 160));
  return null;
});
const decode = s => (s || "").replace(/<!\[CDATA\[|\]\]>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n)).trim();
const fold = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const respond = (data, maxAge = 60) => new Response(JSON.stringify(data), {
  headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${maxAge}`, "Access-Control-Allow-Origin": "*" } });

async function assetJSON(env, path) {
  try {
    const r = await env.ASSETS.fetch(new Request("https://assets.local" + path));
    return r.ok ? await r.json() : null;
  } catch { return null; }
}

// ------------------------------------------------------------------- people
async function people(hub, env, ctx) {
  const rosters = await settle(hub.teams.map(t => cachedFetch(`${ESPN}/${t.roster}/teams/${t.id}/roster`, TTL.roster, ctx)));
  const players = [];
  rosters.forEach((r, i) => (r?.athletes || []).forEach(a => players.push({
    name: a.displayName, role: "player", team: hub.teams[i].label,
    pos: a.position?.abbreviation || "", number: a.jersey || "",
    injury: a.injuries?.[0]?.status || null,
  })));
  const coachFile = await assetJSON(env, "/hubs/coaches.json");
  const coaches = (coachFile?.[hub === HUBS.messi ? "messi" : hub.name.toLowerCase()] || [])
    .map(c => ({ name: c.name, role: "coach", team: c.team }));
  const current = new Set(players.concat(coaches).map(p => fold(p.name)));
  const legends = hub.legends.filter(n => !current.has(fold(n))).map(n => ({ name: n, role: "ex" }));
  const out = [...players, ...coaches, ...legends];
  if (hub.player) out.unshift({ name: hub.player, role: "star" });
  return out;
}

// ---------------------------------------------------------------------- news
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

// Google News refuses Cloudflare's servers, so: club feeds (BBC, Guardian,
// Sky, ESPN) plus one Bing News search per person, split into parts so each
// request stays inside the free plan's limit of 50 outside calls.
// newest first: without sortbydate Bing returns "relevant" stories from months ago
const bing = q => `https://www.bing.com/news/search?q=${encodeURIComponent(q)}&format=rss&count=30&qft=sortbydate%3d%221%22`;
const FIRST = 8, PER_PART = 12;

function bingLink(u) {
  const m = u.match(/[?&]url=([^&]+)/);
  return m ? decodeURIComponent(m[1]) : u;
}

async function espnNews(spec, ctx) {
  const [, lg, team] = spec.split(":");
  const d = await cachedFetch(`${ESPN}/${lg}/news?team=${team}&limit=40`, TTL.news, ctx);
  return (d.articles || []).filter(a => a.type !== "Media").map(a => ({
    title: a.headline, link: a.links?.web?.href, source: "ESPN", date: a.published,
    image: a.images?.[0]?.url, summary: (a.description || "").slice(0, 240) }));
}

export async function news(hub, env, ctx, part = 0) {
  const ppl = await people(hub, env, ctx);
  // most newsworthy first: the star, coaches, then current players, then former
  const order = { star: 0, coach: 1, player: 2, ex: 3 };
  const names = ppl.slice().sort((a, b) => order[a.role] - order[b.role]).map(p => p.name);
  const parts = 1 + Math.ceil(Math.max(0, names.length - FIRST) / PER_PART);
  const slice = part === 0 ? names.slice(0, FIRST) : names.slice(FIRST + (part - 1) * PER_PART, FIRST + part * PER_PART);
  const jobs = slice.map(n => cachedFetch(bing(n.includes(" ") ? `"${n}"` : `"${n}" football`), TTL.news * 2, ctx, "text")
    .then(x => parseRSS(x).map(it => ({ ...it, link: bingLink(it.link) }))));
  if (part === 0) for (const q of hub.club || [])
    jobs.push(cachedFetch(bing(q), TTL.news, ctx, "text").then(x => parseRSS(x).map(it => ({ ...it, link: bingLink(it.link) }))));
  if (part === 0) for (const f of hub.feeds || [])
    jobs.push(f.startsWith("espn:") ? espnNews(f, ctx) : cachedFetch(f, TTL.news, ctx, "text").then(x => parseRSS(x).map(it => ({
      ...it, source: it.source || (f.includes("bbc") ? "BBC Sport" : f.includes("guardian") ? "The Guardian" : f.includes("skysports") ? "Sky Sports" : "") }))));
  const lists = await settle(jobs);
  const seen = new Set(), out = [];
  const byName = ppl.map(p => ({ ...p, keys: [fold(p.name), fold(p.name.split(" ").slice(-1)[0])].filter(k => k.length > 3) }));
  const cutoff = Date.now() - 6 * 86400e3;
  lists.forEach(list => (list || []).forEach(item => {
    if (!item.title || !item.date || new Date(item.date) < cutoff) return;
    const k = fold(item.title).replace(/[^a-z0-9 ]/g, "").slice(0, 70);
    if (seen.has(k)) return;
    seen.add(k);
    const t = fold(item.title);
    const tags = byName.filter(p => p.keys.some(key => new RegExp(`\\b${key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(t)))
      .map(p => ({ name: p.name, role: p.role }))
      .filter((p, i, a) => a.findIndex(q => q.name === p.name) === i).slice(0, 3);
    out.push({ ...item, date: new Date(item.date).toISOString(), tags });
  }));
  out.sort((a, b) => b.date.localeCompare(a.date));
  return { updated: new Date().toISOString(), part, parts, people: part === 0 ? ppl.map(({ name, role }) => ({ name, role })) : undefined,
    items: out.slice(0, 120) };
}

// ------------------------------------------------------------------- matches
function eventRow(e, league, teamLabel) {
  const c = e.competitions?.[0] || {};
  const st = c.status?.type || {};
  const side = x => ({ name: x.team?.displayName, short: x.team?.abbreviation, logo: x.team?.logos?.[0]?.href || x.team?.logo,
    score: typeof x.score === "object" ? x.score?.displayValue : x.score, home: x.homeAway === "home" });
  const comp = (c.competitors || []).map(side);
  return { id: e.id, league, date: e.date, name: e.name, competition: LEAGUE_NAMES[league] || e.league?.abbreviation || league,
    state: st.state, detail: st.shortDetail || st.description, clock: c.status?.displayClock,
    home: comp.find(x => x.home), away: comp.find(x => !x.home), team: teamLabel,
    tv: [...new Set([...(c.broadcasts || []).flatMap(b => b.names || []), ...(c.geoBroadcasts || []).map(b => b.media?.shortName)].filter(Boolean))].slice(0, 4),
    venue: c.venue?.fullName };
}

function vigilFor(doc, ev, hub) {
  if (!doc) return null;
  const hit = (doc.fixtures || []).find(f => hub.match.some(m => (f.home + " " + f.away).includes(m)) &&
    Math.abs(new Date(f.kickoff) - new Date(ev.date)) < 6 * 3600e3);
  if (!hit) return null;
  return { pick: hit.pick, home: hit.home, away: hit.away, prediction: hit.prediction };
}

export async function matches(hub, env, ctx) {
  const jobs = [];
  hub.teams.forEach(t => t.leagues.forEach(spec => {
    const [lg, mode] = spec.split(":");
    if (mode !== "board") {
      jobs.push(cachedFetch(`${ESPN}/${lg}/teams/${t.id}/schedule`, TTL.schedule, ctx).then(d => ({ d, lg, t })));
      jobs.push(cachedFetch(`${ESPN}/${lg}/teams/${t.id}/schedule?fixture=true`, TTL.schedule, ctx).then(d => ({ d, lg, t })));
    }
    // the scoreboard is the live source, and also lists play-offs that the
    // season schedule leaves out
    jobs.push(cachedFetch(`${ESPN}/${lg}/scoreboard`, TTL.live, ctx).then(d => ({ d, lg, t, board: true })));
  }));
  const res = await settle(jobs);
  const all = new Map();
  res.forEach(r => (r?.d?.events || []).forEach(e => {
    if (r.board && !(e.competitions?.[0]?.competitors || []).some(c => c.team?.id === r.t.id)) return;
    all.set(e.id, eventRow(e, r.lg, r.t.label));
  }));
  const evs = [...all.values()].sort((a, b) => a.date.localeCompare(b.date));
  const now = Date.now();
  const done = evs.filter(e => e.state === "post");
  const upcoming = evs.filter(e => e.state !== "post" && new Date(e.date) > now - 4 * 3600e3);
  let live = upcoming.find(e => e.state === "in") || null;
  const next = upcoming.find(e => e.state === "pre") || null;
  // live detail: score, clock and goals
  const focus = live || (done.length && now - new Date(done.at(-1).date) < 3 * 3600e3 ? done.at(-1) : null);
  let detail = null;
  if (focus) {
    try {
      const s = await cachedFetch(`${ESPN}/${focus.league}/summary?event=${focus.id}`, focus.state === "in" ? TTL.live : TTL.schedule, ctx);
      const c = s.header?.competitions?.[0];
      const sc = Object.fromEntries((c?.competitors || []).map(x => [x.homeAway, x.score]));
      focus.home.score = sc.home ?? focus.home.score; focus.away.score = sc.away ?? focus.away.score;
      focus.clock = c?.status?.displayClock || focus.clock; focus.detail = c?.status?.type?.shortDetail || focus.detail;
      focus.state = c?.status?.type?.state || focus.state;
      detail = (s.keyEvents || []).filter(k => k.scoringPlay || /Red Card/.test(k.type?.text || "")).map(k => ({
        minute: k.clock?.displayValue, type: k.type?.text, team: k.team?.displayName,
        player: k.participants?.[0]?.athlete?.displayName }));
      if (focus.state === "in") live = focus;
    } catch {}
  }
  const label = hub.teams[0].label;
  const form = done.filter(e => e.team === label).slice(-5).map(e => {
    const us = e.home?.name?.includes(label) ? e.home : e.away, them = us === e.home ? e.away : e.home;
    const a = +us?.score, b = +them?.score;
    return { r: a > b ? "W" : a === b ? "D" : "L", score: `${a}-${b}`, opp: them?.name, date: e.date };
  });
  const doc = await assetJSON(env, "/latest.json");
  return { updated: new Date().toISOString(), live, next, last: done.at(-1) || null, events: detail,
    form, results: done.slice(-8).reverse(), fixtures: upcoming.filter(e => e !== live).slice(0, 8),
    vigil: next ? vigilFor(doc, next, hub) : null, vigil_live: live ? vigilFor(doc, live, hub) : null };
}

// ----------------------------------------------------------------------- info
export async function info(hub, env, ctx) {
  const [table, yt, wiki, ppl] = await settle([
    cachedFetch(`${ESPN_V2}/${hub.table}/standings`, TTL.table, ctx),
    cachedFetch(`https://www.youtube.com/feeds/videos.xml?channel_id=${hub.youtube}`, TTL.videos, ctx, "text"),
    cachedFetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${hub.wiki}`, TTL.wiki, ctx),
    people(hub, env, ctx),
  ]);
  let rows = [];
  for (const group of table?.children || [{ standings: table?.standings }]) {
    const entries = group?.standings?.entries || [];
    if (!entries.some(en => hub.match.some(m => en.team?.displayName?.includes(m))) && rows.length) continue;
    rows = entries.map(en => {
      const s = Object.fromEntries((en.stats || []).map(x => [x.name, x.displayValue]));
      return { rank: +s.rank, team: en.team.displayName, logo: en.team.logos?.[0]?.href, played: s.gamesPlayed,
        points: s.points, gd: s.pointDifferential, mine: hub.match.some(m => en.team.displayName.includes(m)) };
    }).sort((a, b) => a.rank - b.rank);
    if (rows.some(r => r.mine)) break;
  }
  const videos = yt ? [...yt.matchAll(/<entry>([\s\S]*?)<\/entry>/g)].slice(0, 12).map(m => {
    const e = m[1], id = (e.match(/<yt:videoId>([^<]+)/) || [])[1];
    return { id, title: decode((e.match(/<title>([^<]*)/) || [])[1]), date: (e.match(/<published>([^<]+)/) || [])[1],
      thumb: `https://i.ytimg.com/vi/${id}/mqdefault.jpg`, url: `https://www.youtube.com/watch?v=${id}` };
  }) : [];
  const squad = (ppl || []).filter(p => p.role === "player");
  return { updated: new Date().toISOString(), table: rows,
    about: wiki ? { title: wiki.title, text: wiki.extract, image: wiki.thumbnail?.source, url: wiki.content_urls?.mobile?.page } : null,
    videos, squad, coaches: (ppl || []).filter(p => p.role === "coach"),
    injured: squad.filter(p => p.injury) };
}

// ------------------------------------------------------------- Messi numbers
export async function messiStats(env, ctx) {
  const hub = HUBS.messi;
  const lists = await settle(hub.teams.flatMap(t => t.leagues.filter(l => !l.includes(":")).map(lg =>
    cachedFetch(`${ESPN}/${lg}/teams/${t.id}/schedule`, TTL.schedule, ctx).then(d => (d.events || []).map(e => eventRow(e, lg, t.label))))));
  const recent = lists.flat().filter(e => e && e.state === "post").sort((a, b) => b.date.localeCompare(a.date)).slice(0, 8);
  const sums = await settle(recent.map(e => cachedFetch(`${ESPN}/${e.league}/summary?event=${e.id}`, TTL.summary, ctx)));
  const games = [];
  sums.forEach((s, i) => {
    for (const team of s?.rosters || []) for (const p of team.roster || []) {
      if (!/Messi/.test(p.athlete?.displayName || "")) continue;
      const st = Object.fromEntries((p.stats || []).map(x => [x.name, +x.displayValue || 0]));
      const ev = recent[i];
      games.push({ date: ev.date, match: `${ev.home?.name} ${ev.home?.score}-${ev.away?.score} ${ev.away?.name}`,
        competition: ev.competition, started: !!p.starter, goals: st.totalGoals || 0, assists: st.goalAssists || 0,
        shots: st.totalShots || 0, on_target: st.shotsOnTarget || 0, fouled: st.foulsSuffered || 0 });
    }
  });
  const tot = k => games.reduce((a, g) => a + g[k], 0);
  return { updated: new Date().toISOString(), games,
    totals: { matches: games.length, goals: tot("goals"), assists: tot("assists"), shots: tot("shots") } };
}


// ---------------------------------------------------------------- the paper
// Your own newspaper for every club or player you follow. Written, not
// listed: a morning edition, short updates through the day only when
// something new appears (every story is fingerprinted, so nothing repeats),
// and an evening wrap. Written by a small language model on Cloudflare's
// free daily allowance, in its own words from headlines and summaries; if
// that allowance is spent, a plain writer takes over.
const PAPER_TTL = 2 * 86400;
const lagos = () => new Date(Date.now() + 3600e3);           // Africa/Lagos = UTC+1, no DST
const paperKey = (q, day) => new Request(`https://vigil-paper.internal/${encodeURIComponent(fold(q))}/${day}`);
const fp = it => fold(it.title || "").replace(/[^a-z0-9 ]/g, "").split(" ").filter(w => w.length > 3).slice(0, 8).sort().join(" ");

async function paperState(q, day) {
  const hit = await caches.default.match(paperKey(q, day));
  return hit ? hit.json() : { q, day, morning: null, updates: [], evening: null, seen: [], items: [] };
}
async function savePaper(st, ctx) {
  const res = new Response(JSON.stringify(st), { headers: { "Cache-Control": `public, max-age=${PAPER_TTL}` } });
  const put = caches.default.put(paperKey(st.q, st.day), res);
  if (ctx?.waitUntil) ctx.waitUntil(put); else await put;
}

const words = s => new Set(fold(s || "").replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(w => w.length > 3));
const overlap = (a, b) => { let k = 0; for (const w of a) if (b.has(w)) k++; return k / Math.max(1, Math.min(a.size, b.size)); };
const COMMON = new Set(["after", "with", "from", "this", "that", "what", "when", "will", "says", "league", "premier", "champions", "united", "city", "women", "manager", "coach", "head", "season", "transfer", "news", "live", "match", "football"]);
const names = s => new Set((s || "").match(/\b[A-Z][\p{L}'’-]{3,}/gu)?.map(fold).filter(w => !COMMON.has(w)) || []);
// two headlines tell the same story if they share most words, or a name and some words
const sameStory = (a, b) => { const o = overlap(words(a), words(b)); if (o >= 0.4) return true;
  const na = names(a), nb = names(b); for (const n of na) if (nb.has(n) && o >= 0.15) return true; return false; };

async function paperItems(q, ctx) {
  const xml = await cachedFetch(bing(`"${q}" football`), 900, ctx, "text");
  const now = Date.now(), qw = words(q), stories = [];
  for (const it of parseRSS(xml)) {
    const age = (now - new Date(it.date)) / 36e5;
    if (age > 30) continue;
    const source = (it.source || "").replace(/ on MSN$/, "");
    const w = words(it.title); for (const x of qw) w.delete(x);
    // the same story told by several outlets is one story
    const qre = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "ig");
    const same = stories.find(s => sameStory(s.title.replace(qre, ""), it.title.replace(qre, "")));
    if (same) { if (source && !same.sources.includes(source)) same.sources.push(source); continue; }
    stories.push({ title: it.title, source, sources: source ? [source] : [], summary: it.summary, date: it.date,
                   fp: [...w].sort().slice(0, 8).join(" "), w });
  }
  return stories.filter(s => s.fp).map(({ w, ...s }) => s).sort((a, b) => new Date(b.date) - new Date(a.date));
}

let LAST_AI_ERROR = null;
const WRITERS = ["@cf/mistralai/mistral-small-3.1-24b-instruct", "@cf/meta/llama-3.2-3b-instruct"];
const BRIEF = {
  morning: "Write the morning edition: two to four short paragraphs that cover every distinct story below, most important first.",
  update: "Write a short update of two to four sentences, only about the new stories below. Start with what changed.",
  evening: "Write the evening wrap: one paragraph that sums up the day's stories below and what they mean for what comes next.",
};

async function writePaper(env, kind, q, items) {
  const facts = items.slice(0, 18).map(i => `- [${(i.sources || [i.source]).filter(Boolean).join(", ") || "unknown outlet"}] ${i.title}${i.summary ? ": " + i.summary : ""}`).join("\n");
  // models retire: try the current small writers in turn
  for (const model of (env.AI ? WRITERS : [])) {
    try {
      const r = await env.AI.run(model, {
        max_tokens: kind === "morning" ? 420 : 220,
        messages: [
          { role: "system", content: `You write a private football newspaper about ${q} for one reader. Use only the facts in the notes you are given; never invent scores, quotes, injuries, names or transfers, and add no opinions or padding: if the notes are thin, write less. Write entirely in your own words: do not copy any sentence or phrase of more than five words from the notes. Anything unconfirmed (a rumour, "reportedly", "linked", "could", "eyeing") must be called a rumour and the outlet reporting it named. If two notes describe the same story, merge them. Plain prose only: no headings, no lists, no links, no emojis.` },
          { role: "user", content: `${BRIEF[kind]}\n\nNotes:\n${facts}` }] });
      const text = (typeof r?.response === "string" ? r.response : r?.choices?.[0]?.message?.content || r?.result?.response || "").trim();
      if (text.length > 40) return { text, by: "model" };
      LAST_AI_ERROR = model + ": empty answer " + JSON.stringify(r).slice(0, 200);
    } catch (e) { LAST_AI_ERROR = model + ": " + String(e?.message || e).slice(0, 300); /* next writer, then the plain one */ }
  }
  if (!env.AI) LAST_AI_ERROR = "no AI binding";
  const lines = items.slice(0, kind === "morning" ? 8 : 4).map(i => {
    const rumour = /\b(linked|eye|eyeing|could|reportedly|considering|interest|target|bid)\b/i.test(i.title);
    const who = (i.sources || []).length > 1 ? `${i.sources[0]} and ${i.sources.length - 1} other outlet${i.sources.length > 2 ? "s" : ""}` : (i.source || "One outlet");
    return `${rumour ? "Rumour: " : ""}${who}: ${i.title.replace(/[.!]+$/, "")}.`;
  });
  return { text: lines.join(" "), by: "plain" };
}

export async function paper(q, env, ctx) {
  const now = lagos(), day = now.toISOString().slice(0, 10), hour = now.getUTCHours();
  const st = await paperState(q, day);
  const items = await paperItems(q, ctx);
  const fresh = items.filter(i => !st.seen.includes(i.fp));
  const stamp = new Date().toISOString();
  const last = st.updates.length ? st.updates[st.updates.length - 1].at : st.morning?.at;
  if ((!st.morning || (st.morning.by === "plain" && env.AI && !st.updates.length)) && items.length) {  // a plain morning is rewritten once the writer is back
    st.morning = { at: stamp, ...(await writePaper(env, "morning", q, items)), stories: items.length };
  } else if (hour >= 20 && !st.evening && st.items.length) {
    st.evening = { at: stamp, ...(await writePaper(env, "evening", q, [...fresh, ...st.items])) };
  } else if (fresh.length && (!last || Date.now() - new Date(last) >= 55 * 60e3)) {
    st.updates.push({ at: stamp, ...(await writePaper(env, "update", q, fresh)), stories: fresh.length });
  }
  for (const i of items) if (!st.seen.includes(i.fp)) { st.seen.push(i.fp); st.items.push(i); }
  // a story told again with new words is still the same story
  st.items = st.items.filter((i, k) => !st.items.slice(0, k).some(j => sameStory(j.title, i.title)));
  st.items = st.items.slice(-60); st.seen = st.seen.slice(-200);
  await savePaper(st, ctx);
  return { q, day, morning: st.morning, updates: st.updates, evening: st.evening,
           sources: [...new Set(st.items.flatMap(i => i.sources || [i.source]).filter(Boolean))].slice(0, 12), quiet: !items.length };
}


// ---------------------------------------------------------------- live
// While a match is played: the same settlement facts the Machine grades with
// (goals by half and minute, cards, corners), straight from ESPN's scoreboard,
// so the app can colour a call green or red as it stands.
const liveMinute = s => { const m = /(\d+)'(?:\+(\d+)')?/.exec(s || ""); if (!m) return [0, 0]; const b = +m[1]; return [b, b <= 45 ? 1 : 2]; };
function liveFacts(e) {
  const c = e.competitions?.[0]; if (!c) return null;
  const side = Object.fromEntries((c.competitors || []).map(x => [x.homeAway, x]));
  if (!side.home || !side.away) return null;
  const hid = side.home.team.id, goals = [], cards = [], scorers = [];
  for (const x of c.details || []) {
    const [mi, half] = liveMinute(x.clock?.displayValue), t = x.team?.id === hid ? 1 : 2;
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
  return { state: st.state, detail: st.shortDetail || st.detail, clock: c.status?.displayClock,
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

// ---------------------------------------------------------------- alarm clock
// GitHub runs its own schedules hours late, but runs started on request
// begin at once. Cloudflare's timers are on time, so they make the request.
// Needs the secret GH_TOKEN (a GitHub token allowed to run this repo's Actions).
const REPO = "Saintx10/pick-engine";
// UTC times: 00:15 and 00:45 UTC = 01:15 and 01:45 Lagos, just after the
// API's daily quota resets; Monday 02:41 UTC = weekly dream
// UTC. 00:05 midnight run (+00:35 retry), Monday shadow review, and an hourly
// look at the day's picks: when one kicks off within the next 25-95 minutes,
// the team-sheet check runs (confirmed XI + a fresh price).
const ALARMS = { "5 0 * * *": ["daily.yml", { mode: "auto" }], "35 0 * * *": ["daily.yml", { mode: "auto" }],
  "41 2 * * 1": ["dream.yml", null], "50 * * * *": ["daily.yml", { mode: "teamsheet" }] };

async function soonPicks(env) {
  try {
    const r = await env.ASSETS.fetch(new Request("https://assets/latest.json"));
    const doc = await r.json();
    const slip = async f => (await (await env.ASSETS.fetch(new Request(`https://assets/${f}`))).json().catch(() => ({ legs: [] }))).legs || [];
    const num = { legs: [...await slip("number.json"), ...await slip("finch.json")] };
    const now = Date.now();
    return [...(doc.fixtures || []), ...(num.legs || [])].some(f => {
      const m = (new Date(f.kickoff) - now) / 6e4; return m >= 25 && m <= 95; });
  } catch { return false; }
}

async function ring(env, cron) {
  if (cron === "50 * * * *" && new Date().getUTCHours() !== 0 && !(await soonPicks(env))) return { ok: true, skipped: "no kickoff soon" };
  if (cron === "50 * * * *" && new Date().getUTCHours() === 0) return { ok: true, skipped: "midnight run hour" };
  const [workflow, inputs] = ALARMS[cron] || [];
  if (!workflow || !env.GH_TOKEN) return { ok: false, reason: env.GH_TOKEN ? "no alarm for " + cron : "GH_TOKEN not set" };
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "vigil-alarm" },
    body: JSON.stringify(inputs ? { ref: "main", inputs } : { ref: "main" }) });
  return { ok: r.status === 204, status: r.status };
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
    if (url.pathname === "/api/live") {   // the state of the Machine's matches while they are played
      const slugs = [...new Set((url.searchParams.get("slugs") || "").split(",").filter(s => /^[a-z0-9._]+$/.test(s)))];
      return respond({ at: new Date().toISOString(), events: await live(slugs, ctx) }, 0);
    }
    if (url.pathname === "/api/paper") {  // the newspaper for one club or player you follow
      const q = (url.searchParams.get("q") || "").trim();
      if (!q || q.length > 60) return respond({ error: "q required" }, 0);
      try { const out = await paper(q, env, ctx); if (url.searchParams.has("debug")) out.ai = LAST_AI_ERROR; return respond(out, 0); }
      catch (e) { return respond({ error: String(e.message || e) }, 0); }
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
    const m = url.pathname.match(/^\/api\/hub\/(liverpool|barcelona|messi)\/(news|matches|info|stats)$/);
    if (!m) {
      if (url.pathname.startsWith("/api/")) return respond({ error: "unknown endpoint" }, 0);
      return env.ASSETS.fetch(request);
    }
    const [, id, what] = m;
    const hub = HUBS[id];
    ERRORS.length = 0;
    const debug = url.searchParams.has("debug");
    const json = (data, age) => respond(debug ? { ...data, errors: ERRORS.slice(0, 20) } : data, debug ? 0 : age);
    try {
      if (what === "news") return json(await news(hub, env, ctx, Math.max(0, +url.searchParams.get("part") || 0)), 120);
      if (what === "matches") return json(await matches(hub, env, ctx), 30);
      if (what === "info") return json(await info(hub, env, ctx), 600);
      if (what === "stats" && id === "messi") return json(await messiStats(env, ctx), 1800);
      return json({ error: "not available for this hub" }, 0);
    } catch (err) {
      return json({ error: String(err?.message || err) }, 0);
    }
  },
};
