// BLACKBOX logic (Revamp 2): no drawing here. Formats, a pick's state, crests and club colours, the slip on this phone,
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
const WORD = {win: "Landed", lose: "Fell", void: "Void", in: "Live", "": "To play"};
const word = l => st(l) === "in" ? ({win: "Winning", lose: "Losing", void: "Level"}[l.standing] || (l.later ? "2nd half" : "Live")) : WORD[st(l)];
const tag = l => { const s = st(l); return s === "" ? "" : `<span class="tag ${s === "in" ? (how(l) || "in") : s}">${word(l)}</span>`; };
const minute = l => st(l) === "in" || l.state === "in" ? l.minute || "" : "";
const scoreNow = l => st(l) !== "" ? l.score || l.final_score || "" : "";

// ------------------------------------------------------------ crests and club colours
let CLUBS = null;
get("clubs.json").then(d => { CLUBS = d?.clubs || {}; typeof render === "function" && render(); });
const shortName = n => CLUBS?.[n]?.[3] || n;
const initials = n => String(n || "?").replace(/\b(FC|CF|AFC|SC|AC)\b/g, "").trim().split(/\s+/).map(w => w[0]).join("").slice(0, 3).toUpperCase();
const crestUrl = (name, logo) => logo || (CLUBS?.[name]?.[0] ? `https://a.espncdn.com/i/teamlogos/soccer/500/${CLUBS[name][0]}.png` : "");
// a club's crest on its disc; its initials when the picture can't load
function crest(name, logo, small) {
  const u = crestUrl(name, logo), cl = "disc" + (small ? " s" : ""), x = esc(initials(name));
  return u ? `<span class="${cl}"><img src="${esc(u)}" alt="" loading="lazy" data-x="${x}"></span>` : `<span class="${cl} x">${x}</span>`;
}
document.addEventListener("error", e => { const i = e.target; if (i.tagName === "IMG" && i.dataset.x) { i.parentNode.classList.add("x"); i.replaceWith(i.dataset.x); } }, true);
const pair = p => `<span class="pair">${crest(p.home, p.home_logo, 1)}${crest(p.away, p.away_logo, 1)}</span>`;
const SPARE = ["8a1538", "1b4f9c", "0f6b4f", "c4571b", "5a3a9e", "0e7490", "a3123f", "3f4a5a"];
const rgb = h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
const apart = (a, b) => Math.hypot(...rgb(a).map((v, i) => v - rgb(b)[i]));
const dark = h => { const [r, g, b] = rgb(h); return r * .299 + g * .587 + b * .114 < 150; };
const hues = n => [CLUBS?.[n]?.[1], CLUBS?.[n]?.[2], SPARE[[...String(n)].reduce((a, c) => a * 31 + c.charCodeAt(0) >>> 0, 7) % SPARE.length]].filter(x => /^[0-9a-f]{6}$/i.test(x || ""));
// the two houses' colours, never too alike: the visitors change to their second colour, as teams do
function colours(home, away) {
  const h = hues(home)[0], a = hues(away).find(c => apart(c, h) > 110) || (dark(h) ? "e9e4d8" : "22252c");
  const soft = c => `color-mix(in srgb,#${c} 88%,#10131c)`;                    // a shade off, so a pure blue never glares
  return `--h:${soft(h)};--a:${soft(a)};--ht:${dark(h) ? "#fff" : "#17150f"};--at:${dark(a) ? "#fff" : "#17150f"}`;
}
// the banner. mid: what sits on the bolt; x: where the bolt stands (0 to 100, 50 is the middle)
const plate = (p, mid = "", {big, x = 50} = {}) => `<span class="plate ${big ? "big" : ""}" style="${colours(p.home, p.away)};--x:${x}%">
  <span class="house">${crest(p.home, p.home_logo)}<span>${esc(shortName(p.home))}</span></span><span class="house a">${crest(p.away, p.away_logo)}<span>${esc(shortName(p.away))}</span></span>${mid}</span>`;
const midOf = p => { const s = scoreNow(p), on = st(p) === "in" || p.state === "in";
  return `<span class="score ${on ? "in" : ""}">${esc(s || hhmm(p.kickoff))}${s ? `<small>${on ? esc(minute(p) || "Live") : "Full time"}</small>` : ""}</span>`; };

// ------------------------------------------------------------ the slip on this phone (a day's picks), locked slips
let T = null;                                            // the day, from api/tickets (app.js)
const board = () => T?.board || {relevant: [], irrelevant: []};
const allMatches = () => [...allPicks(), ...(board().none || [])];           // every match the Machine read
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
    return o ? {...o, id, label: `${o.label} (live, ${c.at})`, home: c.home, away: c.away, home_logo: c.home_logo, away_logo: c.away_logo, kickoff: c.kickoff, fixture_id: c.fixture_id} : null;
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
function lockSlip(keys, from = "slip", find = findLeg) {
  const legs = keys.map(k => [k, find(k)]).filter(x => x[1]).map(([k, l]) => snap(k, l));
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

// ------------------------------------------------------------ past days (app/boards/<day>.json): results for old slips
const BOARDS = {};
const boardOf = d => BOARDS[d] ??= get(`boards/${d}.json`).then(b => { if (!b) delete BOARDS[d]; return b; });
function legIn(b, k) {
  const [fid, id] = k.split("|"), p = [...(b?.fixtures || []), ...(b?.irrelevant || [])].find(x => String(x.fixture_id) === fid);
  if (!p) return null;
  if (p.id === id) return p;
  const m = (p.more || []).find(x => x.id === id);
  return m ? {...m, home: p.home, away: p.away, home_logo: p.home_logo, away_logo: p.away_logo, kickoff: p.kickoff, fixture_id: p.fixture_id, final_score: p.final_score} : null;
}
async function settlePast() {
  const a = locks(); let changed = false;
  for (const d of new Set(a.filter(x => x.date < boardDate() && x.legs.some(s => !s.result)).map(x => x.date))) {
    const b = await boardOf(d);
    for (const x of a) if (x.date === d) for (const s of x.legs) { const l = !s.result && legIn(b, s.key);
      if (l?.result) { s.result = l.result === "push" ? "void" : l.result; s.score = l.final_score || s.score; changed = true; } }
  }
  if (changed) saveLocks(a);
  return changed;
}

// ------------------------------------------------------------ a slip from an ask: "10 fixtures 100 odds", "5 odds"
// Legs: each match's answer and its ladder (machine/cortex/pick.py), real bookmaker prices of 1.30 or more, one per
// match, matches not yet started. Of every slip with that many fixtures whose total lands between the target and a
// quarter above it, the one most likely to land (a dynamic programme over log odds). Every "can't" says why.
const LEG_MIN = 1.30, MAX_TARGET = 100000, MAX_LEGS = 10;
const chance = l => Number.isFinite(l?.p) && l.p > 0 ? l.p : l?.odds > 1 ? 0.95 / l.odds : null;
function legsOf(p, min = LEG_MIN) {
  const base = {home: p.home, away: p.away, kickoff: p.kickoff, fixture_id: p.fixture_id, home_logo: p.home_logo, away_logo: p.away_logo};
  return [p, ...(p.more || []).map(m => ({...m, ...base}))].filter(l => l.id && l.book && l.odds >= min)
    .map(l => ({key: legKey(p.fixture_id, l.id), leg: l, odds: l.odds, lo: Math.log(l.odds), lp: Math.log(chance(l))}));
}
function slipFor(target, picks, now = Date.now(), want = 0, min = LEG_MIN) {
  const no = (say, extra = {}) => ({say, options: [], ...extra});
  if (!Number.isFinite(target) || target <= 1) return no("Say the odds you want, like 5, or fixtures and odds, like 10 fixtures 100 odds.");
  if (target > MAX_TARGET) return no(`${odd(target)} can't be done. Try a smaller number.`);
  const games = picks.filter(p => st(p) === "" && p.kickoff && new Date(p.kickoff) - now > 5 * 60e3).map(p => legsOf(p, min)).filter(g => g.length).slice(0, 40);
  if (!games.length) return no("No match left today has a pick at a real bookmaker price. The next board comes with tonight's run.");
  const n = Math.min(Math.max(0, Math.round(want) || 0), 20), K = n || MAX_LEGS;
  if (n > games.length) return no(`Only ${games.length} ${games.length === 1 ? "match is" : "matches are"} left to play today, so ${n} fixtures can't be done. Try ${games.length} or fewer.`);
  const prod = a => a.reduce((x, y) => x * y, 1);
  const least = prod(games.map(g => Math.min(...g.map(x => x.odds))).sort((a, b) => a - b).slice(0, n || 1));
  const most = prod(games.map(g => Math.max(...g.map(x => x.odds))).sort((a, b) => b - a).slice(0, K));
  if (n && target < least * 0.97) return no(`${n} fixtures can't make ${odd(target)}: every pick is ${odd(min)} or more, so ${n} make about ${odd(least)} at the least. Try fewer fixtures or more odds.`, {most});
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
// usage, counted without names (worker/ops.js): which screens and buttons earn their place
const track = (ev, k = "") => { fetch("api/e", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: String(devId()), ev, k: String(k)}), keepalive: true}).catch(() => {}); };
const slipLink = (keys, date = boardDate()) => SITE() + "#s=" + [date, ...keys].map(encodeURIComponent).join("~");
function readSlipLink(h) {
  const parts = h.slice(3).split("~").map(x => { try { return decodeURIComponent(x); } catch { return ""; } });
  return {date: parts[0], keys: [...new Set(parts.slice(1).filter(k => k.includes("|")))].slice(0, 20)};
}
