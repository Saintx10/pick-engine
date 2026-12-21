// Blackbox core: the app's logic, no drawing. Pure functions and the phone's own storage.
// (Lifted unchanged from the proven app where noted; the interface lives in ui.js.)
'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const TZ = "Africa/Lagos";
const NATIVE = window.VigilApp || null;
const SHARE_WORD = navigator.share ? "SHARE" : "COPY";   // one button: the phone's share sheet, or copy where there is none
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = (iso, o) => new Date(iso).toLocaleString("en-GB", {timeZone: TZ, ...o});
const hhmm = iso => iso ? fmt(iso, {hour: "2-digit", minute: "2-digit"}) : "";
const odd = x => x == null ? "" : Number(x).toFixed(2);
const get = u => fetch(u, {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null);
const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} }};
const buzz = () => { try { navigator.vibrate?.(8); } catch {} };

// ------------------------------------------------------------ what a pick says
const said = l => l.label || `${l.selection} · ${l.market}`;
// the market and the selection as the bookmaker lists them, so the bet can be found
const bk = l => l.market && l.selection ? `${l.market} · ${l.selection}` : "";
const bkTag = l => bk(l) ? `<span class="bk">${esc(bk(l))}</span>` : "";
const copyLine = l => `${l.home} v ${l.away}: ${said(l)}${bk(l) ? ` [${bk(l)}]` : ""} (${odd(l.odds)})`;
// settled: win, lose or void; while a match is played it is "in". A pick no goal still to come can change
// (decided, set by the worker: Monaco "0 to 4 goals" at 5-0) is settled already: LANDED or FELL, not LOSING.
const st = l => l.result || (l.decided && l.standing) || (l.state === "in" || l.state === "halt" ? "in" : l.standing || "");
// how the pick reads right now: settled, or which way it is going while played ("" before kickoff, or level)
const how = l => l.result || (l.state === "in" && l.standing === "void" ? "" : l.standing || "");
const WORD = {win: "LANDED", lose: "FELL", void: "VOID", "": "TO PLAY"};
const word = l => st(l) === "in"
  ? (l.standing === "win" ? "WINNING" : l.standing === "lose" ? "LOSING" : l.standing === "void" ? "LEVEL" : l.later ? "2ND HALF NEXT" : l.waiting ? "NO STATS YET" : "LIVE")
  : WORD[st(l)];
const pill = l => { const s = st(l), h = how(l);
  return s === "in" && !h ? `<span class="pill live">${word(l)}</span>` : s === "" ? "" : `<span class="pill ${h ? "p-" + h : ""}">${word(l)}</span>`; };
const minute = l => (st(l) === "in" || l.state === "in") && l.minute ? l.minute : "";   // a pick settled early still shows the clock
const when = l => st(l) !== "" && l.score ? esc(l.score) + (minute(l) ? " · " + esc(minute(l)) : "") : hhmm(l.kickoff);
// a ticket or slip as a whole: red once any leg is going badly or fell, green while the started legs go well
function group(legs, result) {
  const h = legs.map(how), live = legs.some(l => st(l) === "in");
  if (result === "lose" || legs.some(l => st(l) === "lose")) return {cls: "lose", word: "FELL"};
  if (h.includes("lose")) return {cls: "lose", word: live ? "LOSING" : "FELL"};
  const done = legs.every(l => l.result);
  if (result === "win" || (done && h.includes("win"))) return {cls: "win", word: "LANDED"};
  if (done) return {cls: "void", word: "VOID"};
  if (h.includes("win")) return {cls: "win", word: "GOING WELL"};
  return {cls: live ? "in" : "", word: live ? "LIVE" : "TO PLAY"};
}

// ------------------------------------------------------------ the day (state is filled by ui.js)
let T = null;
const ORDER = ["today", "picks", "live", "plan", "finch", "me"];
const board = () => T?.board || {relevant: [], irrelevant: []};
const allPicks = () => [...board().relevant, ...board().irrelevant];
const today = () => (T?.days || []).find(d => d.date === T.today) || {};
const HOOKS = {history: () => {}};
// MY SLIP: picks chosen from the board, kept on this phone for the day (and told to the Android app for alerts)
const slipKey = () => "slip-" + (T?.board?.date || T?.today || "");
const slip = () => { try { return JSON.parse(store.get(slipKey()) || "[]"); } catch { return []; } };
const saveSlip = s => { store.set(slipKey(), JSON.stringify(s)); try { NATIVE?.slip?.(T?.board?.date || "", JSON.stringify(s)); } catch {} };
const legKey = (fid, id) => fid + "|" + id;
function findLeg(k) {
  const [fid, id] = k.split("|");
  if (id?.startsWith("ht-")) {
    const c = (board().halftime || []).find(x => String(x.fixture_id) === fid), look = parseInt(id.slice(3));
    const o = c && [...c.options, ...(c.earlier || []).flatMap(x => x.options)].find(x => "ht-" + x.id === id);
    return o ? {...o, id, label: o.label + (look ? ` (at ${look}')` : " (at half time)"), home: c.home, away: c.away, kickoff: c.kickoff, fixture_id: c.fixture_id} : null;
  }
  for (const p of allPicks()) {
    if (String(p.fixture_id) !== fid) continue;
    if (p.id === id) return p;
    const m = (p.more || []).find(x => x.id === id);
    if (m) return {...m, home: p.home, away: p.away, kickoff: p.kickoff, fixture_id: p.fixture_id};
  }
  return null;
}
// ------------------------------------------------------------ locked slips (Michael, 12 Dec)
// A slip, once locked, can't be changed: it is kept on this phone with every pick written down, followed live
// through the day, and moves to MY HISTORY when the day's board changes. Several a day.
const LOCKS = "bb-locked";
const locks = () => { try { return JSON.parse(store.get(LOCKS) || "[]"); } catch { return []; } };
const saveLocks = a => { const cut = Date.now() - 60 * 864e5; store.set(LOCKS, JSON.stringify(a.filter(x => x.at > cut).slice(-400))); };
const boardDate = () => T?.board?.date || T?.today || "";
const todayLocks = () => locks().filter(x => x.date === boardDate());
const snap = (k, l) => ({key: k, fixture_id: l.fixture_id, id: l.id, label: said(l), market: l.market || "", selection: l.selection || "",
  home: l.home, away: l.away, kickoff: l.kickoff, odds: l.odds, result: l.result || null, score: l.score || l.final_score || null});
function lockSlip(entries) {
  if (!entries.length) return;
  const a = locks();
  a.push({id: Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36), date: boardDate(), at: Date.now(), legs: entries.map(([k, l]) => snap(k, l))});
  saveLocks(a); tellNative();
}
const tellNative = () => { try { NATIVE?.slip?.(boardDate(), JSON.stringify([...new Set([...slip(), ...todayLocks().flatMap(x => x.legs.map(l => l.key))])])); } catch {} };
// a locked pick as it stands now: what was written down, with the live state over it
const nowLeg = s => { const l = findLeg(s.key); return l ? {...s, state: l.state, standing: l.standing, minute: l.minute, later: l.later, waiting: l.waiting,
  score: l.score || s.score, result: l.result || s.result} : s; };
// a result, once seen, is written into the locked slip so MY HISTORY keeps it
function keepResults() {
  const a = locks(); let changed = false;
  for (const x of a) if (x.date === boardDate()) for (const s of x.legs) {
    if (s.result) continue;
    const l = findLeg(s.key); if (!l) continue;
    const r = l.result || (l.state === "post" && ["win", "lose", "void"].includes(l.standing) ? l.standing : null);
    if (r) { s.result = r; s.score = l.score || l.final_score || s.score; changed = true; }
  }
  if (changed) saveLocks(a);
}
// a past day's results come from that day's board (app/boards/<date>.json), once per open
const asked = new Set();
async function settlePast() {
  const a = locks(), days = [...new Set(a.filter(x => x.date !== boardDate() && x.legs.some(s => !s.result)).map(x => x.date))];
  let changed = false;
  for (const d of days) {
    if (asked.has(d)) continue; asked.add(d);
    const b = await get(`boards/${d}.json`); if (!b) continue;
    const res = {};
    for (const p of [...(b.fixtures || []), ...(b.irrelevant || [])]) {
      if (p.result) res[legKey(p.fixture_id, p.id)] = [p.result, p.final_score];
      for (const m of p.more || []) if (m.result) res[legKey(p.fixture_id, m.id)] = [m.result, p.final_score];
    }
    for (const x of a) if (x.date === d) for (const s of x.legs) if (!s.result && res[s.key]) { s.result = res[s.key][0] === "push" ? "void" : res[s.key][0]; s.score = res[s.key][1] || s.score; changed = true; }
  }
  if (changed) { saveLocks(a); HOOKS.history(); }
}
const slipText = legs => `MY SLIP ${odd(legs.reduce((a, l) => a * (l.odds || 1), 1))}\n` + legs.map(copyLine).join("\n");
// ------------------------------------------------------------ MY SLIP from a target: "give me odds of about 5"
// Only matches that haven't started. 12 Dec (Michael): its eyes are on the "more from this match" picks, the other
// ways THE MACHINE rates to play a match (RELEVANT matches first), and never the main picks or a leg of THE NUMBER or
// THE ONE, so the slip is its own thing. Only when those can't reach the target does it also use the main picks,
// and it says so. One pick per match, as few legs as it can, the total at the target or
// just above it. Every case gets a plain answer (see slipFor's "say"). 12 Dec (Michael): BUILD and ANOTHER draw a
// fresh random slip each time, steered by those rules, so each tap and each phone gets its own.
const LEG_MIN = 1.30,   // 19 Dec 2026: a leg is a main pick at a real bookmaker price of 1.30 or more
      MAX_TARGET = 100000, MAX_LEGS = 10;
// a pick's chance (the night run's own, met halfway by the bookmaker's); never shown, only used to choose
const chance = l => Number.isFinite(l?.p) && l.p > 0 ? l.p : l?.odds > 1 ? 0.95 / l.odds : null;
// ------------------------------------------------------------ SLIPS (21 Dec 2026, Admin: "10 fixtures, 100 odds")
// The person says how many fixtures and what total odds (or only the odds). The legs come from the matches not yet
// started: each match's own answer and its ladder (machine/cortex/pick.py: in every price band, the likeliest
// markets no reading calls overpriced), all at real bookmaker prices of 1.30 or more, one leg per match. Of every
// slip with exactly that many fixtures whose total lands between the target and a quarter above it, the one most
// likely to land. One answer, the same for everyone; every case that can't be done says why in plain words.
function legsOf(p) {
  const base = {home: p.home, away: p.away, kickoff: p.kickoff, fixture_id: p.fixture_id, home_logo: p.home_logo, away_logo: p.away_logo};
  return [p, ...(p.more || []).map(m => ({...m, ...base}))].filter(l => l.id && l.book && l.odds >= LEG_MIN)
    .map(l => ({key: legKey(p.fixture_id, l.id), leg: l, odds: l.odds, lo: Math.log(l.odds), lp: Math.log(chance(l) || 0.95 / l.odds)}));
}
function slipFor(target, picks, now = Date.now(), want = 0) {
  if (!Number.isFinite(target) || target <= 1) return {say: "Say the odds you want, like 5, or a number of fixtures and odds, like 10 fixtures 100 odds.", options: []};
  if (target > MAX_TARGET) return {say: `${odd(target)} can't be done. Try a smaller number.`, options: []};
  const games = picks.filter(p => st(p) === "" && p.kickoff && new Date(p.kickoff) - now > 5 * 60e3).map(legsOf).filter(g => g.length).slice(0, 40);
  if (!games.length) return {say: "No match left today has a pick at a real bookmaker price. The next board comes with tonight's run.", options: []};
  const n = Math.min(Math.max(0, Math.round(want) || 0), 20), K = n || MAX_LEGS;
  if (n > games.length) return {say: `Only ${games.length} ${games.length === 1 ? "match is" : "matches are"} left to play today, so ${n} fixtures can't be done. Try ${games.length} or fewer.`, options: []};
  const lows = games.map(g => Math.min(...g.map(x => x.odds))).sort((a, b) => a - b), highs = games.map(g => Math.max(...g.map(x => x.odds))).sort((a, b) => b - a);
  const least = lows.slice(0, n || 1).reduce((a, b) => a * b, 1), most = highs.slice(0, K).reduce((a, b) => a * b, 1);
  if (n && target < least * 0.97) return {say: `${n} fixtures can't make ${odd(target)}: every pick is 1.30 or more, so ${n} make about ${odd(least)} at the least. Try fewer fixtures or more odds.`, options: [], most};
  if (target > most * 1.03) return {say: `${odd(target)} can't be done${n ? ` with ${n} fixtures` : ""} today. The most the matches left can reach is about ${odd(most)}.`, options: [], most};
  // exactly k legs from the first i matches, total odds in buckets of 1% (log), best joint chance
  const STEP = 0.01, hi = Math.log(target * 1.25), lo = Math.log(target * 0.97), B = Math.ceil(hi / STEP) + 1, W = K + 1;
  let cur = new Float64Array(W * B).fill(-Infinity); cur[0] = 0;
  const back = [];
  for (const g of games) {
    const nxt = cur.slice(), from = new Int32Array(W * B).fill(-1);
    for (let k = 0; k < K; k++) for (let b = 0; b < B; b++) {
      const v = cur[k * B + b]; if (v === -Infinity) continue;
      g.forEach((x, j) => { const nb = b + Math.round(x.lo / STEP); if (nb >= B) return;
        const at = (k + 1) * B + nb, s = v + x.lp; if (s > nxt[at]) { nxt[at] = s; from[at] = b * 64 + j; } });
    }
    back.push(from); cur = nxt;
  }
  let best = null;
  for (let k = n || 1; k <= (n || K); k++) for (let b = Math.ceil(lo / STEP); b < B; b++) {
    const v = cur[k * B + b]; if (v > -Infinity && (!best || v > best.v + 1e-9)) best = {v, k, b};
  }
  if (!best) return {say: `It can't land near ${odd(target)}${n ? ` with ${n} fixtures` : ""} with the prices left today.`, options: [], most};
  const legs = [];
  for (let i = games.length - 1, k = best.k, b = best.b; i >= 0 && k > 0; i--) {
    const f = back[i][k * B + b]; if (f < 0) continue;
    const j = f % 64; legs.push(games[i][j]); b = Math.floor(f / 64); k--;
  }
  legs.reverse();
  const tot = legs.reduce((a, x) => a * x.odds, 1);
  return {say: tot > target * 1.08 ? `The closest it can make is ${odd(tot)}.` : "", options: [{legs, tot, P: Math.exp(best.v)}], most};
}
// "10 fixtures 100 odds", "3 games, 10 odds", "5 fixtures 1.50", "odds of 20", "7": what the person asked for
function readAsk(q) {
  const t = String(q || "").toLowerCase().replace(/,/g, " ");
  const fx = /(\d+)\s*(?:fixtures?|games?|matches?|legs?|picks?|selections?)/.exec(t);
  const rest = fx ? t.replace(fx[0], " ") : t;
  const od = /(\d+(?:\.\d+)?)\s*(?:odds?|x)?/.exec(rest.replace(/odds?\s*(?:of)?\s*(\d)/, "$1"));
  return {n: fx ? Number(fx[1]) : 0, target: od ? Number(od[1]) : NaN};
}
// randomness for the slips: this phone's own number, mixed with the moment and a fresh random draw, so every
// tap on every phone starts somewhere new
function devId() {
  let dev = Number(store.get("bb-dev"));
  if (!dev) { dev = Math.floor(Math.random() * 2 ** 31) + 1; store.set("bb-dev", dev); }
  return dev;
}
function rng() {
  const dev = devId();
  let a = (dev ^ Date.now() ^ Math.floor(Math.random() * 2 ** 31)) >>> 0;
  try { a = (a ^ crypto.getRandomValues(new Uint32Array(1))[0]) >>> 0; } catch {}
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
// ------------------------------------------------------------ LIVE: THE MACHINE watching (worker: liveCalls)
// THE MACHINE watches each match while it's played and makes a call whenever what it sees is worth one. Each call
// carries THE MACHINE's own price: the odds to play.
const HT = () => board().halftime || [];
const htOpen = () => HT().filter(c => c.open);
let lbuilt = null, lwant = store.get("bb-ltarget") || "";
function liveSlip(target) {
  const games = htOpen().map(c => c.options.map((o, i) => ({c, o, key: legKey(c.fixture_id, "ht-" + o.id), odds: o.odds, rank: i})));
  if (!Number.isFinite(target) || target <= 1) return {say: "Type the total odds you want, like 1.5 or 3.", options: []};
  if (!games.length) return {say: "No live call is open right now. One comes when THE MACHINE sees something in a match worth a call.", options: []};
  const most = games.map(g => Math.max(...g.map(c => c.odds))).sort((x, y) => y - x).slice(0, MAX_LEGS).reduce((x, y) => x * y, 1);
  const aim = Math.min(target, most), top = games.map(g => g[0]);
  let best = null;
  (function walk(i, legs, tot) {
    if (legs.length && tot >= aim * 0.999) { if (!best || legs.length < best.legs.length || (legs.length === best.legs.length && tot < best.tot)) best = {legs: [...legs], tot}; return; }
    if (i >= top.length || legs.length >= MAX_LEGS) return;
    legs.push(top[i]); walk(i + 1, legs, tot * top[i].odds); legs.pop(); walk(i + 1, legs, tot);
  })(0, [], 1);
  return {say: most < target * 0.999 ? `The open live calls reach ${odd(most)} at most right now.` : "", options: best ? [best] : []};
}
// ------------------------------------------------------------ a match's score: the brain's own (machine/future.py
// grid_score, 19 Dec 2026: the likeliest score that agrees with the pick)
const scoreOf = p => ({score: p?.predicted || "", also: []});
// ------------------------------------------------------------ a slip sent with a link (16 Dec, Michael)
// The link holds the day and the picks, nothing about the person: #s=2026-12-16~fixture|pick~fixture|pick
const slipLink = (keys, date = boardDate()) => SITE() + "#s=" + [date, ...keys].map(encodeURIComponent).join("~");
function readSlipLink(h) {
  const parts = h.slice(3).split("~").map(x => { try { return decodeURIComponent(x); } catch { return ""; } });
  return {date: parts[0], keys: [...new Set(parts.slice(1).filter(k => k.includes("|")))].slice(0, 20)};
}
const SITE = () => location.origin + location.pathname;
