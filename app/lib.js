// BLACKBOX logic (Revamp 2): no drawing here. Formats, a pick's state, crests and houses, the slip on this phone,
// locked slips, and the slip builder ("10 fixtures 100 odds"). Everything about a person stays on the phone.
'use strict';
const $ = s => document.querySelector(s);
const TZ = "Africa/Lagos";
const NATIVE = window.VigilApp || null;                 // the Android app's bridge (android/)
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = (iso, o) => new Date(iso).toLocaleString("en-GB", {timeZone: TZ, ...o});
const hhmm = iso => iso ? fmt(iso, {hour: "2-digit", minute: "2-digit"}) : "";
const dayName = iso => fmt(iso, {weekday: "short", day: "numeric", month: "short"});
const odd = x => x == null ? "" : Number(x).toFixed(2);
const get = u => fetch(u, {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null);
const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} }};
const json = (k, d) => { try { return JSON.parse(store.get(k)) ?? d; } catch { return d; } };
const buzz = (ms = 8) => { try { navigator.vibrate?.(ms); } catch {} };
const lagosDay = (ms = Date.now()) => new Date(ms + 3600e3).toISOString().slice(0, 10);

// ------------------------------------------------------------ a pick: what it says and where it stands
const said = l => l.label || `${l.selection} · ${l.market}`;
const bk = l => l.market && l.selection ? `${l.market} · ${l.selection}` : "";
// settled (win, lose, void), being played ("in"), or to play (""); a pick no goal can change is settled already
const st = l => l.result === "push" ? "void" : l.result || (l.decided && l.standing) || (l.state === "in" || l.state === "halt" ? "in" : l.standing || "");
const how = l => l.result === "push" ? "void" : l.result || (l.state === "in" && l.standing === "void" ? "" : l.standing || "");
const WORD = {win: "LANDED", lose: "FELL", void: "VOID", "": "TO PLAY"};
const word = l => st(l) === "in" ? ({win: "WINNING", lose: "LOSING", void: "LEVEL"}[l.standing] || (l.later ? "2ND HALF" : "LIVE")) : WORD[st(l)];
const tag = l => { const s = st(l); return s === "" ? "" : `<span class="tag ${s === "in" ? (how(l) || "in") : s}">${word(l)}</span>`; };
const minute = l => st(l) === "in" || l.state === "in" ? l.minute || "" : "";
const scoreNow = l => st(l) !== "" ? l.score || l.final_score || "" : "";

// ------------------------------------------------------------ crests and houses
let CLUBS = null;
get("clubs.json").then(d => { CLUBS = d; });
const initials = n => String(n || "?").replace(/\b(FC|CF|AFC|SC|AC)\b/g, "").trim().split(/\s+/).map(w => w[0]).join("").slice(0, 3).toUpperCase();
function crestUrl(name, logo) {
  if (logo) return logo;
  const c = CLUBS?.clubs?.[name];
  return c?.[0] ? `https://a.espncdn.com/i/teamlogos/soccer/500/${c[0]}.png` : "";
}
// a club's crest everywhere; its initials on a disc when the picture can't load
const crest = (name, logo, big) => { const u = crestUrl(name, logo), cl = "crest" + (big ? " l" : "");
  return u ? `<img class="${cl}" src="${esc(u)}" alt="" loading="lazy" onerror="this.outerHTML='<span class=&quot;${cl} x&quot;>${esc(initials(name))}</span>'">`
           : `<span class="${cl} x">${esc(initials(name))}</span>`; };
// each league a house with its own banner colour (the same competition always the same colour)
const HOUSES = {"eng.1": "#7b2cbf", "esp.1": "#e63946", "ita.1": "#1d6fd8", "ger.1": "#d00000", "fra.1": "#2a9d8f", "ned.1": "#f77f00",
  "por.1": "#2b9348", "eng.2": "#4361ee", "bel.1": "#c9a227", "tur.1": "#e5383b", "sco.1": "#3a86ff", "uefa.champions": "#c0c7d6",
  "uefa.europa": "#ff8800", "uefa.europa.conf": "#2ec4b6", "bra.1": "#ffd60a", "arg.1": "#74c0fc", "mex.1": "#40916c", "usa.1": "#9d4edd"};
const house = slug => HOUSES[slug] || (slug ? `hsl(${[...slug].reduce((a, c) => a * 31 + c.charCodeAt(0) >>> 0, 7) % 360} 55% 55%)` : "var(--amber)");

// ------------------------------------------------------------ the slip on this phone (a day's picks), locked slips
let T = null;                                            // the day, from api/tickets (app.js)
const board = () => T?.board || {relevant: [], irrelevant: []};
const allPicks = () => [...(board().relevant || []), ...(board().irrelevant || [])];
const boardDate = () => T?.board?.date || T?.today || "";
const legKey = (fid, id) => fid + "|" + id;
const slip = () => json("slip-" + boardDate(), []);
const tellNative = () => { try { NATIVE?.slip?.(boardDate(), JSON.stringify([...new Set([...slip(), ...todayLocks().flatMap(x => x.legs.map(l => l.key))])])); } catch {} };
const saveSlip = s => { store.set("slip-" + boardDate(), JSON.stringify(s)); tellNative(); };
function findLeg(k) {
  const [fid, id] = String(k).split("|");
  if (id?.startsWith("ht-")) {
    const c = (board().halftime || []).find(x => String(x.fixture_id) === fid);
    const o = c && [...c.options, ...(c.earlier || []).flatMap(x => x.options)].find(x => "ht-" + x.id === id);
    return o ? {...o, id, label: `${o.label} (live, ${c.at})`, home: c.home, away: c.away, kickoff: c.kickoff, fixture_id: c.fixture_id} : null;
  }
  for (const p of allPicks()) {
    if (String(p.fixture_id) !== fid) continue;
    if (p.id === id) return p;
    const m = (p.more || []).find(x => x.id === id);
    if (m) return {...m, home: p.home, away: p.away, home_logo: p.home_logo, away_logo: p.away_logo, kickoff: p.kickoff, fixture_id: p.fixture_id};
  }
  return null;
}
const LOCKS = "bb-locked";
const locks = () => json(LOCKS, []);
const saveLocks = a => store.set(LOCKS, JSON.stringify(a.filter(x => x.at > Date.now() - 60 * 864e5).slice(-400)));
const todayLocks = () => locks().filter(x => x.date === boardDate());
const snap = (k, l) => ({key: k, fixture_id: l.fixture_id, id: l.id, label: said(l), market: l.market || "", selection: l.selection || "",
  home: l.home, away: l.away, home_logo: l.home_logo, away_logo: l.away_logo, kickoff: l.kickoff, odds: l.odds, result: l.result || null, score: l.score || l.final_score || null});
function lockSlip(keys, from = "slip") {
  const legs = keys.map(k => [k, findLeg(k)]).filter(x => x[1]).map(([k, l]) => snap(k, l));
  if (!legs.length) return null;
  const x = {id: Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36), date: boardDate(), at: Date.now(), from, legs};
  saveLocks([...locks(), x]); tellNative();
  return x;
}
// a locked leg as it stands now; a result seen once is written in, so history keeps it
const nowLeg = s => { const l = findLeg(s.key); return l ? {...s, state: l.state, standing: l.standing, minute: l.minute, later: l.later, decided: l.decided,
  score: l.score || s.score, result: l.result || s.result} : s; };
function keepResults() {
  const a = locks(); let changed = false;
  for (const x of a) if (x.date === boardDate()) for (const s of x.legs) {
    const l = !s.result && findLeg(s.key), r = l && (l.result || (l.state === "post" && ["win", "lose", "void"].includes(l.standing) ? l.standing : null));
    if (r) { s.result = r === "push" ? "void" : r; s.score = l.score || l.final_score || s.score; changed = true; }
  }
  if (changed) saveLocks(a);
}
// a slip as a whole: red once a leg fell, green when all landed
function overall(legs) {
  const s = legs.map(st);
  if (s.includes("lose")) return "lose";
  if (s.every(x => ["win", "void"].includes(x))) return s.includes("win") ? "win" : "void";
  return s.includes("in") ? "in" : "";
}
const total = legs => legs.reduce((a, l) => a * (l.odds || 1), 1);
const slipText = (legs, name = "MY SLIP") => `${name} ${odd(total(legs))}\n` + legs.map(l => `${l.home} v ${l.away}: ${said(l)}${bk(l) ? ` [${bk(l)}]` : ""} (${odd(l.odds)})`).join("\n");

// ------------------------------------------------------------ a slip from an ask: "10 fixtures 100 odds", "5 odds"
// Legs: each match's answer and its ladder (machine/cortex/pick.py), real bookmaker prices of 1.30 or more, one per
// match, matches not yet started. Of every slip with that many fixtures whose total lands between the target and a
// quarter above it, the one most likely to land (a dynamic programme over log odds). Every "can't" says why.
const LEG_MIN = 1.30, MAX_TARGET = 100000, MAX_LEGS = 10;
const chance = l => Number.isFinite(l?.p) && l.p > 0 ? l.p : l?.odds > 1 ? 0.95 / l.odds : null;
function legsOf(p) {
  const base = {home: p.home, away: p.away, kickoff: p.kickoff, fixture_id: p.fixture_id, home_logo: p.home_logo, away_logo: p.away_logo};
  return [p, ...(p.more || []).map(m => ({...m, ...base}))].filter(l => l.id && l.book && l.odds >= LEG_MIN)
    .map(l => ({key: legKey(p.fixture_id, l.id), leg: l, odds: l.odds, lo: Math.log(l.odds), lp: Math.log(chance(l))}));
}
function slipFor(target, picks, now = Date.now(), want = 0) {
  const no = (say, extra = {}) => ({say, options: [], ...extra});
  if (!Number.isFinite(target) || target <= 1) return no("Say the odds you want, like 5, or fixtures and odds, like 10 fixtures 100 odds.");
  if (target > MAX_TARGET) return no(`${odd(target)} can't be done. Try a smaller number.`);
  const games = picks.filter(p => st(p) === "" && p.kickoff && new Date(p.kickoff) - now > 5 * 60e3).map(legsOf).filter(g => g.length).slice(0, 40);
  if (!games.length) return no("No match left today has a pick at a real bookmaker price. The next board comes with tonight's run.");
  const n = Math.min(Math.max(0, Math.round(want) || 0), 20), K = n || MAX_LEGS;
  if (n > games.length) return no(`Only ${games.length} ${games.length === 1 ? "match is" : "matches are"} left to play today, so ${n} fixtures can't be done. Try ${games.length} or fewer.`);
  const prod = a => a.reduce((x, y) => x * y, 1);
  const least = prod(games.map(g => Math.min(...g.map(x => x.odds))).sort((a, b) => a - b).slice(0, n || 1));
  const most = prod(games.map(g => Math.max(...g.map(x => x.odds))).sort((a, b) => b - a).slice(0, K));
  if (n && target < least * 0.97) return no(`${n} fixtures can't make ${odd(target)}: every pick is 1.30 or more, so ${n} make about ${odd(least)} at the least. Try fewer fixtures or more odds.`, {most});
  if (target > most * 1.03) return no(`${odd(target)} can't be done${n ? ` with ${n} fixtures` : ""} today. The most the matches left can reach is about ${odd(most)}.`, {most});
  const STEP = 0.01, hi = Math.log(target * 1.25), lo = Math.log(target * 0.97), B = Math.ceil(hi / STEP) + 1;
  let cur = new Float64Array((K + 1) * B).fill(-Infinity); cur[0] = 0;
  const back = [];
  for (const g of games) {
    const nxt = cur.slice(), from = new Int32Array((K + 1) * B).fill(-1);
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
  if (!best) return no(`It can't land near ${odd(target)}${n ? ` with ${n} fixtures` : ""} with the prices left today.`, {most});
  const legs = [];
  for (let i = games.length - 1, k = best.k, b = best.b; i >= 0 && k > 0; i--) {
    const f = back[i][k * B + b]; if (f < 0) continue;
    legs.push(games[i][f % 64]); b = Math.floor(f / 64); k--;
  }
  legs.reverse();
  const tot = prod(legs.map(x => x.odds));
  return {say: tot > target * 1.08 ? `The closest it can make is ${odd(tot)}.` : "", options: [{legs, tot, P: Math.exp(best.v)}], most};
}
// what the person asked for: {n fixtures, target odds}
function readAsk(q) {
  const t = String(q || "").toLowerCase().replace(/,/g, " ");
  const fx = /(\d+)\s*(?:fixtures?|games?|matches?|legs?|picks?|selections?)/.exec(t);
  const od = /(\d+(?:\.\d+)?)\s*(?:odds?|x)?/.exec((fx ? t.replace(fx[0], " ") : t).replace(/odds?\s*(?:of)?\s*(\d)/, "$1"));
  return {n: fx ? Number(fx[1]) : 0, target: od ? Number(od[1]) : NaN};
}
function devId() {
  let d = Number(store.get("bb-dev"));
  if (!d) { d = Math.floor(Math.random() * 2 ** 31) + 1; store.set("bb-dev", d); }
  return d;
}
const SITE = () => location.origin + location.pathname;
const slipLink = (keys, date = boardDate()) => SITE() + "#s=" + [date, ...keys].map(encodeURIComponent).join("~");
function readSlipLink(h) {
  const parts = h.slice(3).split("~").map(x => { try { return decodeURIComponent(x); } catch { return ""; } });
  return {date: parts[0], keys: [...new Set(parts.slice(1).filter(k => k.includes("|")))].slice(0, 20)};
}
