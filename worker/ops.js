// Operations layer: everything a user never sees.
//   - security: headers, rate limits, the audit trail, admin sessions
//   - analytics: anonymous usage events, one row per action
//   - the five agents' worker-side duties (hourly), and their reports from the night run
//   - the admin API (/api/admin/*), only with a valid admin session
//
// Secrets (Cloudflare dashboard, never in the repository):
//   ADMIN_KEY  the admin's passphrase for /admin
//   AGENT_KEY  shared with GitHub Actions: lets the night run read /api/headlines

export const AGENTS = {     // 21 Dec 2026: the five who work for the brain (machine/crew has their night work)
  ade:   { name: "Ade",   role: "Butler: security, encryption, housekeeping" },
  kemi:  { name: "Kemi",  role: "The human touch: words, humour, the morning note" },
  tunde: { name: "Tunde", role: "Simulations and game theory" },
  bisi:  { name: "Bisi",  role: "Maintenance: the runs, the feeds, the alerts" },
  femi:  { name: "Femi",  role: "Upkeep and the match film" },
};

const enc = new TextEncoder();
export const lagosDay = (ms = Date.now()) => new Date(ms + 3600e3).toISOString().slice(0, 10);

// ------------------------------------------------------------------ database
const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS events (at INTEGER, day TEXT, id TEXT, ev TEXT, k TEXT)",
  "CREATE INDEX IF NOT EXISTS events_day ON events (day)",
  "CREATE TABLE IF NOT EXISTS audit (at INTEGER, who TEXT, kind TEXT, path TEXT, detail TEXT)",
  "CREATE INDEX IF NOT EXISTS audit_at ON audit (at)",
  "CREATE TABLE IF NOT EXISTS reports (agent TEXT, day TEXT, at INTEGER, v TEXT, PRIMARY KEY (agent, day))",
  "CREATE TABLE IF NOT EXISTS strikes (who TEXT PRIMARY KEY, n INTEGER, until INTEGER)",
  // slips people lock (anonymous): short share codes, and how many phones hold each pick today
  "CREATE TABLE IF NOT EXISTS slips (code TEXT PRIMARY KEY, day TEXT, keys TEXT, id TEXT, at INTEGER, total REAL, locked INTEGER DEFAULT 0)",
  "CREATE TABLE IF NOT EXISTS slip_legs (day TEXT, k TEXT, id TEXT, PRIMARY KEY (day, k, id))",
  // every live call's first option, settled: the live record users see
  "CREATE TABLE IF NOT EXISTS callres (ev TEXT, at TEXT, day TEXT, label TEXT, odds REAL, result TEXT, PRIMARY KEY (ev, at))",
];
let OPS_OK = null;
export async function opsReady(env) {
  if (!env?.DB || OPS_OK === false) return false;
  if (OPS_OK) return true;
  try { await env.DB.batch(SCHEMA.map(q => env.DB.prepare(q))); return OPS_OK = true; }
  catch { return OPS_OK = false; }
}
const kvGet = async (env, k) => { try { return JSON.parse((await env.DB.prepare("SELECT v FROM kv WHERE k = ?").bind(k).first())?.v || "null"); } catch { return null; } };
const kvSet = (env, k, v) => env.DB.prepare("INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, JSON.stringify(v)).run();

// ------------------------------------------------------------------ crypto
async function hmac(secret, msg) {
  const k = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", k, enc.encode(msg)))].map(b => b.toString(16).padStart(2, "0")).join("");
}
// Ade's vault (21 Dec 2026): a phone's push address is the only thing in the database that leads to a device, so it
// is kept sealed (AES-GCM, a fresh nonce each time) under a key made from the worker's ADMIN_KEY secret, which is
// never in the database or the repository. Rows are found by a keyed hash of the address, never the address.
const b64 = u8 => btoa(String.fromCharCode(...u8)), unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
let VAULT = null;
async function vaultKey(env) {
  return VAULT ||= crypto.subtle.importKey("raw", await crypto.subtle.digest("SHA-256", enc.encode("ade-vault:" + (env.ADMIN_KEY || "bbx"))),
    "AES-GCM", false, ["encrypt", "decrypt"]);
}
export const tag = (env, text) => hmac("ade-tag:" + (env.ADMIN_KEY || "bbx"), text).then(h => h.slice(0, 32));
export async function seal(env, text) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  return b64(iv) + "." + b64(new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, await vaultKey(env), enc.encode(text))));
}
export async function unseal(env, box) {
  try { const [iv, ct] = String(box).split("."); return new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: unb64(iv) }, await vaultKey(env), unb64(ct))); }
  catch { return null; }      // a key that changed: the phone sends its address again the next time the app opens
}
function same(a, b) {               // constant time
  a = String(a || ""); b = String(b || "");
  let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}
// a visitor is known only by a salted hash of their address, rotated daily: no raw IPs are ever stored
export async function who(request, env) {
  const ip = request.headers.get("CF-Connecting-IP") || "0";
  return (await hmac((env.ADMIN_KEY || "bbx") + lagosDay(), ip)).slice(0, 16);
}

// ------------------------------------------------------------------ security
export const HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
  "Strict-Transport-Security": "max-age=31536000",
};
export function harden(res, extra = {}) {
  const r = new Response(res.body, res);
  for (const [k, v] of Object.entries({ ...HEADERS, ...extra })) r.headers.set(k, v);
  return r;
}
export const json = (data, status = 200, maxAge = 0, extra = {}) => harden(new Response(JSON.stringify(data), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": maxAge ? `public, max-age=${maxAge}` : "no-store" } }), extra);

// Internal files the night run writes into app/: served to the admin only.
export const INTERNAL = new Set(["/latest.json", "/tickets.json", "/track.json", "/scorecard.json", "/doctrine.json",
  "/upgrade.json", "/update.json", "/ratings.json", "/wiki.json"]);

// per-isolate token bucket: cheap first line; D1 strikes for logins
const BUCKET = new Map();
export function limited(key, perMin = 120) {
  const now = Date.now(), b = BUCKET.get(key) || { t: now, n: perMin };
  b.n = Math.min(perMin, b.n + (now - b.t) * perMin / 6e4); b.t = now;
  if (BUCKET.size > 5000) BUCKET.clear();
  if (b.n < 1) { BUCKET.set(key, b); return true; }
  b.n -= 1; BUCKET.set(key, b); return false;
}
export async function audit(env, w, kind, path, detail = "") {
  try { if (await opsReady(env)) await env.DB.prepare("INSERT INTO audit (at, who, kind, path, detail) VALUES (?, ?, ?, ?, ?)")
    .bind(Date.now(), w, kind, String(path).slice(0, 120), String(detail).slice(0, 300)).run(); } catch {}
}

// ------------------------------------------------------------------ admin session
const SESSION_H = 12;
async function sessionOk(request, env) {
  if (!env.ADMIN_KEY) return false;
  const m = /(?:^|;\s*)bbx=([0-9]+)\.([0-9a-f]{64})/.exec(request.headers.get("Cookie") || "");
  return !!m && Number(m[1]) > Date.now() && same(m[2], await hmac(env.ADMIN_KEY, "s" + m[1]));
}
async function login(request, env, w) {
  if (!env.ADMIN_KEY || !await opsReady(env)) return json({ error: "admin is not set up" }, 503);
  const s = await env.DB.prepare("SELECT n, until FROM strikes WHERE who = ?").bind(w).first();
  if (s && s.until > Date.now()) { await audit(env, w, "login_locked", "/api/admin/login"); return json({ error: "locked, try later" }, 429); }
  let key = "";
  try { key = String((await request.json())?.key || ""); } catch {}
  if (!same(await hmac("k", key), await hmac("k", env.ADMIN_KEY))) {
    const n = (s?.n || 0) + 1, until = n >= 5 ? Date.now() + Math.min(2 ** (n - 5), 64) * 6e4 * 15 : 0;
    await env.DB.prepare("INSERT INTO strikes (who, n, until) VALUES (?, ?, ?) ON CONFLICT(who) DO UPDATE SET n = ?2, until = ?3").bind(w, n, until).run();
    await audit(env, w, "login_failed", "/api/admin/login", `strike ${n}`);
    return json({ error: "no" }, 401);
  }
  await env.DB.prepare("DELETE FROM strikes WHERE who = ?").bind(w).run();
  await audit(env, w, "login", "/api/admin/login");
  const exp = Date.now() + SESSION_H * 3600e3;
  return json({ ok: true }, 200, 0, { "Set-Cookie": `bbx=${exp}.${await hmac(env.ADMIN_KEY, "s" + exp)}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${SESSION_H * 3600}` });
}

// ------------------------------------------------------------------ analytics
const EVENTS = new Set(["open", "tab", "match", "slip_add", "slip_lock", "slip_build", "share", "push_on", "install", "fixture", "error", "ask", "plan_step"]);
export async function track(env, body) {
  const id = String(body?.id || ""), ev = String(body?.ev || "");
  if (!/^[a-z0-9]{4,24}$/i.test(id) || !EVENTS.has(ev) || !await opsReady(env)) return;
  const k = String(body?.k ?? "").replace(/[^\w .:-]/g, "").slice(0, 40);
  await env.DB.prepare("INSERT INTO events (at, day, id, ev, k) VALUES (?, ?, ?, ?, ?)").bind(Date.now(), lagosDay(), id, ev, k).run();
}

// ------------------------------------------------------------------ the agents, hourly (worker side)
// Each returns a small report that merges with the night run's report for the admin view.
const asset = (env, n) => env.ASSETS.fetch(new Request("https://assets/" + n)).then(r => r.ok ? r.json() : null).catch(() => null);

async function bisi(env) {
  const out = { checks: [], at: Date.now() };
  const check = (name, ok, note) => out.checks.push({ name, ok: !!ok, note });
  const doc = await asset(env, "latest.json"), today = lagosDay(), h = (new Date().getUTCHours() + 1) % 24;
  check("board_today", doc?.date === today || h < 3, doc ? `board ${doc.date}, built ${doc.generated_at}` : "no board file");
  check("board_has_picks", !doc || doc.date !== today || (doc.fixtures || []).length || doc.pick_bar, doc ? `${(doc.fixtures || []).length} picks` : "");
  const tk = await asset(env, "tickets.json");
  check("tickets_today", tk?.today === today || h < 3, tk ? `tickets ${tk.today}` : "no tickets file");
  check("database", await opsReady(env), "D1");
  const backlog = (await env.DB.prepare("SELECT count(*) AS n FROM outbox").first())?.n || 0;
  check("alert_outbox", backlog < 500, `${backlog} waiting`);
  out.ok = out.checks.every(c => c.ok);
  return out;
}

async function femi(env) {
  const day = n => Date.now() - n * 864e5, q = (s, ...a) => env.DB.prepare(s).bind(...a).run().then(r => r.meta?.changes || 0).catch(() => 0);
  return { pruned: {
    events: await q("DELETE FROM events WHERE at < ?", day(90)),
    audit: await q("DELETE FROM audit WHERE at < ?", day(45)),
    calls: await q("DELETE FROM calls WHERE at < ?", day(14)),
    seen: await q("DELETE FROM seen WHERE day < ?", lagosDay(day(400))),
    reports: await q("DELETE FROM reports WHERE at < ?", day(60)),
    strikes: await q("DELETE FROM strikes WHERE until < ? AND until > 0", Date.now()),
    slips: await q("DELETE FROM slips WHERE at < ?", day(90)),
    slip_legs: await q("DELETE FROM slip_legs WHERE day < ?", lagosDay(day(30))),
    callres: await q("DELETE FROM callres WHERE day < ?", lagosDay(day(180))),
  }, at: Date.now() };
}

async function ade(env) {
  const since = Date.now() - 864e5;
  const rows = (await env.DB.prepare("SELECT kind, count(*) AS n FROM audit WHERE at >= ? GROUP BY kind").bind(since).all()).results || [];
  const worst = (await env.DB.prepare("SELECT who, count(*) AS n FROM audit WHERE at >= ? GROUP BY who ORDER BY n DESC LIMIT 5").bind(since).all()).results || [];
  const kinds = Object.fromEntries(rows.map(r => [r.kind, r.n]));
  const threat = (kinds.login_failed || 0) >= 10 || (kinds.rate_limited || 0) >= 200 ? "high" : (kinds.login_failed || kinds.blocked) ? "watch" : "calm";
  return { last24h: kinds, noisiest: worst, threat, secrets: { ADMIN_KEY: !!env.ADMIN_KEY, AGENT_KEY: !!env.AGENT_KEY, GH_TOKEN: !!env.GH_TOKEN }, at: Date.now() };
}

// Kemi: how people use it, and the day's tone for the app (a line chosen from how yesterday went)
async function kemi(env) {
  const today = lagosDay(), y = lagosDay(Date.now() - 864e5);
  const one = async (s, ...a) => (await env.DB.prepare(s).bind(...a).first())?.n || 0;
  const dau = await one("SELECT count(*) AS n FROM seen WHERE day = ?", today);
  const yday = await one("SELECT count(*) AS n FROM seen WHERE day = ?", y);
  const ret = await one("SELECT count(*) AS n FROM seen a JOIN seen b ON a.id = b.id WHERE a.day = ? AND b.day = ?", y, today);
  const tabs = (await env.DB.prepare("SELECT k, count(*) AS n FROM events WHERE day = ? AND ev = 'tab' GROUP BY k ORDER BY n DESC").bind(today).all()).results || [];
  const idx = await env.ASSETS.fetch(new Request("https://assets/boards/index.json")).then(r => r.json()).catch(() => []);
  const last = (idx || []).find(d => d.date < today && (d.landed + d.fell) > 0);
  const rate = last ? last.landed / (last.landed + last.fell) : null;
  const mood = rate == null ? "steady" : rate >= 0.75 ? "high" : rate >= 0.55 ? "steady" : "humble";
  return { dau, yesterday: yday, returned_from_yesterday: ret, retention: yday ? +(ret / yday).toFixed(3) : null, tabs, mood,
    last_day: last ? { date: last.date, landed: last.landed, fell: last.fell } : null, at: Date.now() };
}

async function tunde(env) {
  const doc = await asset(env, "latest.json");
  const picks = (doc?.fixtures || []).filter(p => p.odds);
  const odds = picks.map(p => p.odds);
  return { picks: picks.length, avg_odds: odds.length ? +(odds.reduce((s, x) => s + x, 0) / odds.length).toFixed(2) : null,
    record: doc?.record || null, at: Date.now() };
}

export async function hourly(env) {
  if (!await opsReady(env)) return { ok: false };
  const run = async (name, fn) => { try { return await fn(env); } catch (e) { return { error: String(e?.message || e).slice(0, 200) }; } };
  const live = {};
  for (const [k, fn] of Object.entries({ bisi, femi, ade, kemi, tunde })) live[k] = await run(k, fn);
  await kvSet(env, "agents_live", live);
  await kvSet(env, "tone", { mood: live.kemi?.mood || "steady", day: lagosDay() });
  return { ok: true, bisi: live.bisi?.ok };
}
export const tone = env => kvGet(env, "tone");

// ------------------------------------------------------------------ community (the database working for users)
const KEY_RX = /^[0-9]{1,12}\|[\w.@+-]{1,80}$/;
const CODE_ABC = "abcdefghjkmnpqrstuvwxyz23456789";
// a locked slip: kept under a short code (for a short share link) and counted per pick for today's pulse
export async function keepSlip(env, b) {
  const id = String(b?.id || ""), day = String(b?.day || ""), keys = [...new Set((b?.keys || []).map(String))].filter(k => KEY_RX.test(k)).slice(0, 20);
  if (!/^[a-z0-9]{4,24}$/i.test(id) || !/^\d{4}-\d{2}-\d{2}$/.test(day) || !keys.length || !await opsReady(env)) return { error: "slip" };
  const rnd = crypto.getRandomValues(new Uint8Array(7)), code = [...rnd].map(x => CODE_ABC[x % CODE_ABC.length]).join("");
  const total = Math.min(1e6, Math.max(1, Number(b?.total) || 1));
  await env.DB.batch([
    env.DB.prepare("INSERT INTO slips (code, day, keys, id, at, total, locked) VALUES (?, ?, ?, ?, ?, ?, ?)").bind(code, day, JSON.stringify(keys), id, Date.now(), total, b?.locked ? 1 : 0),
    ...(b?.locked ? keys.map(k => env.DB.prepare("INSERT OR IGNORE INTO slip_legs (day, k, id) VALUES (?, ?, ?)").bind(day, k, id)) : [])]);
  return { code };
}
export async function readSlip(env, code) {
  if (!/^[a-z0-9]{7}$/.test(code) || !await opsReady(env)) return { error: "code" };
  const r = await env.DB.prepare("SELECT day, keys FROM slips WHERE code = ?").bind(code).first();
  return r ? { day: r.day, keys: JSON.parse(r.keys) } : { error: "gone" };
}
// today's pulse: how many phones hold each pick on a locked slip, and how many slips were locked
export async function pulse(env, day) {
  if (!await opsReady(env)) return null;
  const legs = (await env.DB.prepare("SELECT k, count(*) AS n FROM slip_legs WHERE day = ? GROUP BY k").bind(day).all()).results || [];
  const slips = (await env.DB.prepare("SELECT count(*) AS n FROM slips WHERE day = ? AND locked = 1").bind(day).first())?.n || 0;
  return { slips, legs: Object.fromEntries(legs.map(r => [r.k, r.n])) };
}
// live calls settle once their match is over: the first option of each call, written once
export async function settleCalls(env, calls) {
  if (!calls?.length || !await opsReady(env)) return;
  const st = [];
  for (const c of calls) for (const x of [{ at: c.at, options: c.options }, ...(c.earlier || [])]) {
    const o = x.options?.[0], res = o && (o.result || (o.state === "post" ? o.standing : null));
    if (!o || !["win", "lose", "void"].includes(res)) continue;
    st.push(env.DB.prepare("INSERT OR IGNORE INTO callres (ev, at, day, label, odds, result) VALUES (?, ?, ?, ?, ?, ?)")
      .bind(String(c.event), String(x.at), lagosDay(Date.parse(c.kickoff) || Date.now()), String(o.label).slice(0, 120), Number(o.odds) || null, res));
  }
  if (st.length) await env.DB.batch(st);
}
export async function liveRecord(env, days = 30) {
  if (!await opsReady(env)) return null;
  const r = await env.DB.prepare("SELECT sum(result = 'win') AS won, sum(result = 'lose') AS lost, count(*) AS n FROM callres WHERE day >= ?")
    .bind(lagosDay(Date.now() - days * 864e5)).first();
  return { days, landed: r?.won || 0, fell: r?.lost || 0 };
}

// ------------------------------------------------------------------ THE MIND, for everyone (17 Dec 2026, Michael)
// What the app's YOU screen shows: the five agents' state, the brains that challenge the live one, and how many
// people use Blackbox. Counts only: no phone ids, no addresses, nothing that points to a person.
export async function mind(env) {
  const out = { at: Date.now(), agents: [], brains: [], people: null };
  const up = await asset(env, "upgrade.json");
  out.brains = (up?.brains || []).map(b => ({ name: String(b.name || ""), version: b.version || null, tries: b.tries || 0,
    wins: b.wins || 0, last_win: b.last_win || null, took_over: !!b.took_over, date: b.date || null }));
  if (!await opsReady(env)) return out;
  const live = (await kvGet(env, "agents_live")) || {};
  const rows = (await env.DB.prepare("SELECT agent, max(at) AS at, v FROM reports WHERE at >= ? GROUP BY agent").bind(Date.now() - 3 * 864e5).all().catch(() => ({}))).results || [];
  const night = Object.fromEntries(rows.map(r => { try { return [r.agent, { at: r.at, ...JSON.parse(r.v) }]; } catch { return [r.agent, null]; } }));
  for (const [k, m] of Object.entries(AGENTS)) {
    const n = night[k], l = live[k] || {};
    const state = n?.status || (!l.at && !l.checks ? "watch" : l.error ? "watch" : l.ok === false || l.threat === "high" ? "fault" : l.threat === "watch" ? "watch" : "ok");
    let now = "";
    if (k === "bisi" && l.checks) { const bad = l.checks.filter(c => !c.ok).length; now = bad ? `${bad} of ${l.checks.length} checks need a look` : `all ${l.checks.length} checks passing`; }
    if (k === "ade" && l.threat) now = `threat level ${l.threat}`;
    if (k === "femi" && l.pruned) { const t = Object.values(l.pruned).reduce((x, y) => x + y, 0); now = t ? `tidied ${t} old records this hour` : "nothing old to tidy this hour"; }
    if (k === "kemi" && l.mood) now = `${l.dau || 0} using it today, mood ${l.mood}`;
    if (k === "tunde" && l.picks != null) now = `${l.picks} picks tonight${l.avg_odds ? `, average odds ${l.avg_odds}` : ""}`;
    if (!n && !l.at && !l.checks) now = now || "no report yet";
    out.agents.push({ key: k, name: m.name, role: m.role, state, now, said: k === "ade" ? "" : String(n?.summary || "").slice(0, 280),
      night_at: n?.at || null, at: l.at || null });
  }
  const one = async (q, ...a) => { try { return (await env.DB.prepare(q).bind(...a).first())?.n || 0; } catch { return 0; } };
  const today = lagosDay(), d7 = lagosDay(Date.now() - 6 * 864e5), d30 = lagosDay(Date.now() - 29 * 864e5);
  out.people = {
    today: await one("SELECT count(*) AS n FROM seen WHERE day = ?", today),
    week: await one("SELECT count(DISTINCT id) AS n FROM seen WHERE day >= ?", d7),
    month: await one("SELECT count(DISTINCT id) AS n FROM seen WHERE day >= ?", d30),
    all: await one("SELECT count(*) AS n FROM phones"),
    installed: await one("SELECT count(*) AS n FROM phones WHERE home = 1"),
    alerts_on: await one("SELECT count(*) AS n FROM subs"),
    slips_today: await one("SELECT count(*) AS n FROM slips WHERE day = ? AND locked = 1", today),
    slips_week: await one("SELECT count(*) AS n FROM slips WHERE day >= ? AND locked = 1", d7),
    live_record: await liveRecord(env, 30).catch(() => null),
  };
  return out;
}

// ------------------------------------------------------------------ admin API
async function overview(env) {
  const one = async (s, ...a) => (await env.DB.prepare(s).bind(...a).first())?.n || 0;
  const all = (s, ...a) => env.DB.prepare(s).bind(...a).all().then(r => r.results || []);
  const today = lagosDay(), d7 = lagosDay(Date.now() - 6 * 864e5), d30 = lagosDay(Date.now() - 29 * 864e5);
  return {
    users: {
      today: await one("SELECT count(*) AS n FROM seen WHERE day = ?", today),
      week: await one("SELECT count(DISTINCT id) AS n FROM seen WHERE day >= ?", d7),
      month: await one("SELECT count(DISTINCT id) AS n FROM seen WHERE day >= ?", d30),
      all: await one("SELECT count(*) AS n FROM phones"),
      new_today: await one("SELECT count(*) AS n FROM phones WHERE first = ?", today),
      returning: await one("SELECT count(*) AS n FROM phones WHERE days > 1"),
      installed: await one("SELECT count(*) AS n FROM phones WHERE home = 1"),
      alerts_on: await one("SELECT count(*) AS n FROM subs"),
      daily: await all("SELECT day, count(*) AS n FROM seen WHERE day >= ? GROUP BY day ORDER BY day", lagosDay(Date.now() - 29 * 864e5)),
      kinds: await all("SELECT kind, count(*) AS n FROM phones GROUP BY kind ORDER BY n DESC"),
    },
    activity: {
      events: await all("SELECT ev, count(*) AS n FROM events WHERE day >= ? GROUP BY ev ORDER BY n DESC", d7),
      tabs: await all("SELECT k, count(*) AS n FROM events WHERE day >= ? AND ev = 'tab' GROUP BY k ORDER BY n DESC", d7),
      hours: await all("SELECT ((at / 3600000) + 1) % 24 AS h, count(*) AS n FROM events WHERE day >= ? GROUP BY h ORDER BY h", d7),
      live_calls_today: await one("SELECT count(*) AS n FROM calls WHERE at >= ?", Date.parse(today + "T00:00:00+01:00")),
    },
    community: {
      slips_today: await one("SELECT count(*) AS n FROM slips WHERE day = ? AND locked = 1", today),
      slips_week: await one("SELECT count(*) AS n FROM slips WHERE day >= ? AND locked = 1", d7),
      popular: await all("SELECT k, count(*) AS n FROM slip_legs WHERE day = ? GROUP BY k ORDER BY n DESC LIMIT 8", today),
      live_record: await liveRecord(env, 30),
    },
  };
}
async function users(env, page) {
  const rows = (await env.DB.prepare(`SELECT p.id, p.first, p.last, p.days, p.kind, p.home,
      (SELECT count(*) FROM events e WHERE e.id = p.id) AS actions,
      (SELECT count(*) FROM subs s WHERE s.phone = p.id) AS alerts
    FROM phones p ORDER BY p.last DESC, p.days DESC LIMIT 100 OFFSET ?`).bind(page * 100).all()).results || [];
  return { page, users: rows };
}
async function userTrail(env, id) {
  if (!/^[a-z0-9]{4,24}$/i.test(id)) return { error: "id" };
  return { id, phone: await env.DB.prepare("SELECT * FROM phones WHERE id = ?").bind(id).first(),
    events: (await env.DB.prepare("SELECT at, ev, k FROM events WHERE id = ? ORDER BY at DESC LIMIT 300").bind(id).all()).results || [] };
}
async function agents(env) {
  const rows = (await env.DB.prepare("SELECT agent, day, at, v FROM reports WHERE at >= ? ORDER BY at DESC").bind(Date.now() - 14 * 864e5).all()).results || [];
  const night = {};
  for (const r of rows) (night[r.agent] ||= []).push({ day: r.day, at: r.at, ...JSON.parse(r.v) });
  return { meta: AGENTS, live: await kvGet(env, "agents_live"), night };
}
async function ingest(request, env) {
  const auth = request.headers.get("Authorization") || "";
  if (!env.AGENT_KEY || !same(auth, "Bearer " + env.AGENT_KEY)) return json({ error: "no" }, 401);
  let b; try { b = await request.json(); } catch { return json({ error: "body" }, 400); }
  const day = /^\d{4}-\d{2}-\d{2}$/.test(b?.day) ? b.day : lagosDay();
  const stmts = [];
  for (const a of Object.keys(AGENTS)) if (b?.reports?.[a]) {
    const v = JSON.stringify(b.reports[a]);
    if (v.length > 200000) continue;
    stmts.push(env.DB.prepare("INSERT INTO reports (agent, day, at, v) VALUES (?, ?, ?, ?) ON CONFLICT(agent, day) DO UPDATE SET at = ?3, v = ?4").bind(a, day, Date.now(), v));
  }
  if (stmts.length) await env.DB.batch(stmts);
  return json({ ok: true, filed: stmts.length });
}

export async function admin(request, env, ctx, url, w) {
  const p = url.pathname;
  if (p === "/api/admin/ingest" && request.method === "POST") return ingest(request, env);
  if (p === "/api/admin/login" && request.method === "POST") return login(request, env, w);
  if (!await sessionOk(request, env)) { await audit(env, w, "admin_denied", p); return json({ error: "no" }, 401); }
  if (request.method === "POST" && request.headers.get("Origin") && new URL(request.headers.get("Origin")).host !== url.host)
    return json({ error: "origin" }, 403);
  if (!await opsReady(env)) return json({ error: "database resting" }, 503);
  if (p === "/api/admin/logout") return json({ ok: true }, 200, 0, { "Set-Cookie": "bbx=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0" });
  if (p === "/api/admin/overview") return json(await overview(env));
  if (p === "/api/admin/users") return json(await users(env, Math.max(0, Number(url.searchParams.get("page")) || 0)));
  if (p === "/api/admin/user") return json(await userTrail(env, url.searchParams.get("id") || ""));
  if (p === "/api/admin/agents") return json(await agents(env));
  if (p === "/api/admin/audit") return json({ rows: (await env.DB.prepare("SELECT at, who, kind, path, detail FROM audit ORDER BY at DESC LIMIT 200").all()).results || [] });
  if (p === "/api/admin/run" && request.method === "POST") { await hourly(env); return json(await agents(env)); }
  if (p === "/api/admin/file") {          // the night run's internal files
    const n = "/" + (url.searchParams.get("n") || "");
    return INTERNAL.has(n) ? json(await asset(env, n.slice(1))) : json({ error: "file" }, 404);
  }
  return json({ error: "unknown" }, 404);
}
