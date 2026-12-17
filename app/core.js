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
const ORDER = ["today", "picks", "live", "slip", "me"];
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
// and it says so. One pick per match, never a leg under 1.25, as few legs as it can, the total at the target or
// just above it. Every case gets a plain answer (see slipFor's "say"). 12 Dec (Michael): BUILD and ANOTHER draw a
// fresh random slip each time, steered by those rules, so each tap and each phone gets its own.
const FLOOR = 1.25, MAX_TARGET = 100000, MAX_LEGS = 10, NEAR = 0.7;
// ------------------------------------------------------------ how sure, in words (17 Dec 2026: never a percentage)
// "p" is the night run's calibrated chance; older boards and live calls fall back to the price
const chance = l => Number.isFinite(l?.p) && l.p > 0 ? l.p : l?.odds > 1 ? 0.95 / l.odds : null;
const band = l => { const p = chance(l); return p == null ? null : p >= 0.78 ? {k: "strong", word: "STRONG"} : p >= 0.70 ? {k: "solid", word: "SOLID"} : {k: "fair", word: "FAIR"}; };
const KINDS = [["cards", "Cards", /Booking|Card|Sending Off/], ["corners", "Corners", /Corner/], ["halves", "Halves", /^1st Half|^2nd Half|Half/],
  ["handicap", "Handicaps", /Handicap/], ["goals", "Goals", /Goal|Over|Under|GG|Score/]];
const kindOf = l => (KINDS.find(([, , rx]) => rx.test(l?.market || "")) || ["result"])[0];
// a slip as a whole: its chance is every leg landing (the legs are different matches)
function outlook(legs) {
  const ps = legs.map(chance);
  if (!legs.length || ps.some(p => p == null)) return null;
  const P = ps.reduce((a, b) => a * b, 1);
  return P >= 0.6 ? {k: "steady", word: "STEADY", say: "More likely to land than not. Still football."}
    : P >= 0.35 ? {k: "fair", word: "FAIR SHOT", say: "A real chance either way. Most nights it is close."}
    : P >= 0.15 ? {k: "long", word: "LONG SHOT", say: "It falls more often than it lands. Stake small."}
    : P >= 0.05 ? {k: "longer", word: "VERY LONG SHOT", say: "Most nights a slip like this falls. Only what you'd happily lose."}
    : {k: "moon", word: "MOONSHOT", say: "For fun only. Almost every night, something on it goes wrong."};
}
// what the person asked for: how brave, and kinds of bet to leave out
const PREF = {feel: store.get("bb-feel") || "balanced", avoid: new Set(JSON.parse(store.get("bb-avoid") || "[]"))};
const savePref = () => { store.set("bb-feel", PREF.feel); store.set("bb-avoid", JSON.stringify([...PREF.avoid])); };
const FEEL_COST = {safer: 7, balanced: 2.5, bold: 0};

function slipFor(target, picks, now = Date.now()) {
  const tk = new Set(["climb", "anchor"].flatMap(k => (today()[k]?.legs || []).map(l => legKey(l.fixture_id, l.id))));
  const first = slipFrom(target, picks, now, false, tk);
  if (!first.short) return first;
  const wide = slipFrom(target, picks, now, true, tk);
  if (!wide.options.length && !wide.far || wide.most <= first.most * 1.001) return first;
  if (!wide.far) wide.say = (wide.say + " It also uses THE MACHINE's main picks to get there.").trim();
  return wide;
}
function slipFrom(target, picks, now, wide, tk) {
  if (!Number.isFinite(target) || target <= 1) return {say: "Type the total odds you want, like 2 or 5.", options: []};
  if (target > MAX_TARGET) return {say: `${odd(target)} can't be done. Try a smaller number.`, options: []};
  const open = picks.filter(p => st(p) === "" && p.kickoff && new Date(p.kickoff) - now > 5 * 60e3);
  if (!open.length) return {say: "Every match on today's board has started or finished. The next board comes with tonight's run.", options: []};
  const rel = new Set(board().relevant.map(p => p.fixture_id));
  // each match: its choices, best first. 0 = another way it rates on a RELEVANT match, 1 = another way on an
  // IRRELEVANT match; only when widened: 2 = THE MACHINE's pick on a RELEVANT match, 3 = the lean on an
  // IRRELEVANT match (the leans landed least often in the graded record). Legs of THE NUMBER and THE ONE stay
  // out of the first try too.
  const games = open.map(p => {
    const R = rel.has(p.fixture_id), ch = [];
    for (const m of (p.more || []).slice(0, 6)) { const key = legKey(p.fixture_id, m.id);
      if (m.id && m.odds >= FLOOR && m.id !== p.id && (wide || !tk.has(key)) && !PREF.avoid.has(kindOf(m)))
        ch.push({p, leg: {...m, home: p.home, away: p.away, kickoff: p.kickoff, fixture_id: p.fixture_id}, key, odds: m.odds, rank: R ? 0 : 1}); }
    if (wide && p.id && p.odds >= FLOOR && !PREF.avoid.has(kindOf(p))) ch.push({p, leg: p, key: legKey(p.fixture_id, p.id), odds: p.odds, rank: R ? 2 : 3});
    return ch.sort((a, b) => a.rank - b.rank);
  }).filter(ch => ch.length).sort((a, b) => a[0].rank - b[0].rank);
  if (!games.length) return {say: PREF.avoid.size ? "Nothing is left once those kinds of bet are left out. Let one back in and ask again." : "None of the matches left has a pick at 1.25 or more.", options: [], short: true, most: 1};
  const goal = Math.max(target, FLOOR);
  // the biggest total it can make: the best price on each of the 10 strongest matches (one pick per match)
  const most = games.map(ch => Math.max(...ch.map(c => c.odds))).sort((x, y) => y - x).slice(0, MAX_LEGS).reduce((x, y) => x * y, 1);
  // 16 Dec (Michael): far out of reach (the most is under 70 out of every 100 asked) gets a plain no, with the
  // most it can make offered on its own button. Near it gets the closest slip, with a note.
  if (most < goal * NEAR) return {say: `${odd(target)} can't be done today. With the matches left, the most a slip can reach is about ${odd(most)}.`, options: [], far: true, short: true, most};
  // just short of it, it aims close to the most, so ANOTHER still has a few choices to draw from
  const aim = most < goal * 0.999 ? most * 0.92 : goal;
  const sig = legs => legs.map(c => c.key).sort().join(",");
  // Every slip is drawn fresh (Michael, 12 Dec): random, but the logic still steers it. Each draw shuffles the
  // matches and gives every pick a small random weight, so no two taps (and no two phones) draw alike. The
  // costs still say what a good slip is: as few picks as it can, "more from this match" picks before main
  // picks, RELEVANT matches before IRRELEVANT, the total at the target or just above. Picks and matches the last
  // slips used cost a little more, so ANOTHER moves on, and a slip already shown is never drawn twice.
  const rnd = rng(), seen = new Set(), recent = [];
  function draw(prune = true, cap = 60000) {
    const noise = new Map(), jit = c => { if (!noise.has(c.key)) noise.set(c.key, rnd() * 1.6); return noise.get(c.key); };
    const fix = new Map(), keys = new Set();
    recent.slice(-3).forEach(o => o.legs.forEach(c => { fix.set(c.p.fixture_id, (fix.get(c.p.fixture_id) || 0) + 1); keys.add(c.key); }));
    const extra = c => jit(c) + (fix.get(c.p.fixture_id) || 0) * 1.5 + (keys.has(c.key) ? 2 : 0) + (1 - (chance(c.leg) ?? 0.7)) * FEEL_COST[PREF.feel];
    const order = games.map(ch => [...ch].sort((x, y) => x.rank + jit(x) - y.rank - jit(y)));
    for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
    // the most the matches from i on can still add with r picks left, so the walk never wastes its steps on a
    // slip that can no longer reach the target
    const mx = order.map(ch => Math.max(...ch.map(c => c.odds)));
    const reach = order.map((_, i) => { const m = mx.slice(i).sort((x, y) => y - x), pr = [1]; for (let r = 0; r < MAX_LEGS; r++) pr.push(pr[r] * (m[r] || 1)); return pr; });
    let best = null, steps = 0;
    const score = (legs, tot) => legs.length * 1.2 + legs.reduce((x, c) => x + c.rank * 0.45 + extra(c), 0) + Math.abs(Math.log(tot / aim)) * 9 + (tot < aim * 0.999 ? 50 : 0);
    const keep = (legs, tot) => { const sc = score(legs, tot); if (best && sc >= best.sc) return; if (seen.has(sig(legs))) return; best = {legs: [...legs], tot, sc}; };
    (function walk(i, legs, tot) {
      if (++steps > cap) return;
      if (legs.length && tot >= aim * 0.999) { keep(legs, tot); return; }   // reached it: adding more only overshoots
      if (i >= order.length || legs.length >= MAX_LEGS) { if (legs.length) keep(legs, tot); return; }
      if (prune && tot * reach[i][MAX_LEGS - legs.length] < aim * 0.999) return;
      for (const c of order[i]) if (tot * c.odds <= aim * 1.35) { legs.push(c); walk(i + 1, legs, tot * c.odds); legs.pop(); }
      walk(i + 1, legs, tot);   // or leave this match out
    })(0, [], 1);
    return best;
  }
  // a new slip: a few draws, keep the closest to the target; when every slip has been shown, start over
  function another() {
    let pick = null;
    for (let k = 0; k < 4; k++) {
      const o = draw() || draw(false); if (!o) break;
      if (!pick || Math.abs(Math.log(o.tot / aim)) < Math.abs(Math.log(pick.tot / aim))) pick = o;
      if (pick.tot >= aim * 0.999 && pick.tot <= aim * 1.12) break;
    }
    if (!pick && seen.size) { seen.clear(); return another(); }
    if (!pick) return null;
    seen.add(sig(pick.legs)); recent.push(pick);
    return pick;
  }
  const first = another();
  if (!first) return {say: `The smallest pick left today is already above ${odd(target * 1.35)}. The closest is one pick:`, options: [[games.flat().sort((x, y) => x.odds - y.odds)[0]]].map(l => ({legs: l, tot: l[0].odds})), most};
  let say;
  if (target < FLOOR) say = `The Machine never takes a leg under 1.25, so the closest is ${odd(first.tot)}.`;
  else if (most < target * 0.999) say = `${odd(target)} is just out of reach today. This is the closest it can build: ${odd(first.tot)}.`;
  else if (first.tot > target * 1.12) say = `It can't hit ${odd(target)} exactly with the matches left. The closest is ${odd(first.tot)}.`;
  else say = wide ? "" : "Built from the other ways THE MACHINE rates to play a match.";
  return {say, options: [first], another: games.length > 1 || games[0].length > 1 ? another : null, most, short: most < target * 0.999};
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
// carries the lowest price worth taking, since it can't see a bookmaker's live price.
const HT = () => board().halftime || [];
const htOpen = () => HT().filter(c => c.open);
let lbuilt = null, lwant = store.get("bb-ltarget") || "";
function liveSlip(target) {
  const games = htOpen().map(c => c.options.map((o, i) => ({c, o, key: legKey(c.fixture_id, "ht-" + o.id), odds: o.odds, rank: i})));
  if (!Number.isFinite(target) || target <= 1) return {say: "Type the total odds you want, like 1.5 or 3.", options: []};
  if (!games.length) return {say: "No live call is open right now. One comes when THE MACHINE sees something in a match worth a call.", options: []};
  const rnd = rng(), seen = new Set();
  const most = games.map(g => Math.max(...g.map(c => c.odds))).sort((x, y) => y - x).slice(0, MAX_LEGS).reduce((x, y) => x * y, 1);
  const aim = Math.min(target, most);
  function draw() {
    const noise = new Map(), jit = c => { if (!noise.has(c.key)) noise.set(c.key, rnd() * 1.2); return noise.get(c.key); };
    const order = games.map(g => [...g].sort((x, y) => x.rank + jit(x) - y.rank - jit(y)));
    for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
    let best = null, steps = 0;
    const sc = (legs, tot) => legs.length + legs.reduce((x, c) => x + c.rank * 0.35 + jit(c), 0) + Math.abs(Math.log(tot / aim)) * 9 + (tot < aim * 0.999 ? 50 : 0);
    (function walk(i, legs, tot) {
      if (++steps > 40000) return;
      const fin = () => { const k = legs.map(c => c.key).sort().join(","), v = sc(legs, tot); if (!seen.has(k) && (!best || v < best.sc)) best = {legs: [...legs], tot, sc: v, k}; };
      if (legs.length && tot >= aim * 0.999) return fin();
      if (i >= order.length || legs.length >= MAX_LEGS) return legs.length ? fin() : undefined;
      for (const c of order[i]) if (tot * c.odds <= aim * 1.35) { legs.push(c); walk(i + 1, legs, tot * c.odds); legs.pop(); }
      walk(i + 1, legs, tot);
    })(0, [], 1);
    if (!best && seen.size) { seen.clear(); return draw(); }
    if (best) seen.add(best.k);
    return best;
  }
  const first = draw();
  return {say: most < target * 0.999 ? `The open live calls reach ${odd(most)} at most right now.` : "", options: first ? [first] : [], another: games.flat().length > 1 ? draw : null};
}
// ------------------------------------------------------------ a match's own score (16 Dec, Michael: no more of the
// same common score everywhere). From the goals THE MACHINE expects each side to score, it lays out every score
// from 0-0 to 6-6, keeps the result it rates most likely, and among the scores of that result close to the top
// (at least 55 out of every 100 of the likeliest), takes the one this match makes most unusual against an
// ordinary match (1.45 home goals, 1.15 away). So a lopsided match gets 0-3 or 3-0, an open one 3-2, a tight one
// 1-0 or 0-0, each fixture its own. The two likeliest other scores show under it.
const pois = (k, l) => { let p = Math.exp(-l); for (let i = 1; i <= k; i++) p *= l / i; return p; };
function grid(lh, la) {
  const P = []; let Z = 0;
  for (let h = 0; h < 7; h++) for (let a = 0; a < 7; a++) { let v = pois(h, lh) * pois(a, la); if (h === a && h < 2) v *= 1.08; P.push([h, a, v]); Z += v; }
  P.forEach(x => x[2] /= Z);
  return P;
}
// The score and the lines beside it are one read (17 Dec 2026): the score is chosen inside what the lines say,
// the leaning result, over or under 2.5 goals, both teams scoring. Where all three can't hold at once (a home
// win, under 2.5 and both scoring), the line nearer a coin flip gives way. The brain does the same (future.py).
function scoreFor(lh, la, L) {
  const P = grid(lh, la);
  const res = ([h, a]) => h > a ? 0 : h === a ? 1 : 2, out = [0, 0, 0];
  P.forEach(x => out[res(x)] += x[2]);
  L = L || lines(out, P.reduce((t, [h, a, v]) => t + (h + a >= 3 ? v : 0), 0), P.reduce((t, [h, a, v]) => t + (h > 0 && a > 0 ? v : 0), 0), "", "");
  const side = L.o.indexOf([...L.o].sort((x, y) => y.p - x.p)[0]), onSide = x => res(x) === side;
  const weakB = Math.abs(L.btts.p - 0.5) <= Math.abs(L.goals.p - 0.5);
  const tries = [x => onSide(x) && L.goals.ok(x[0], x[1]) && L.btts.ok(x[0], x[1]),
    x => onSide(x) && (weakB ? L.goals : L.btts).ok(x[0], x[1]), onSide, () => true];
  const cand = tries.map(f => P.filter(f)).find(c => c.length), top = Math.max(...cand.map(x => x[2]));
  const lift = x => x[2] * x[2] / (pois(x[0], 1.45) * pois(x[1], 1.15));
  const pick = cand.filter(x => x[2] >= 0.55 * top).sort((x, y) => lift(y) - lift(x))[0];
  return {score: pick[0] + "-" + pick[1], also: P.filter(x => x !== pick).sort((x, y) => y[2] - x[2]).slice(0, 2).map(x => x[0] + "-" + x[1]), out};
}
// the three lines from the shares of each result, of over 2.5 goals and of both teams scoring
function lines(o3, over, both, home, away) {
  const o = [["1", home + " to win", (h, a) => h > a], ["X", "Draw", (h, a) => h === a], ["2", away + " to win", (h, a) => a > h]].map(([k, label, ok], i) => ({k, label, ok, p: o3[i]}));
  const by = [...o].sort((x, y) => y.p - x.p);
  let lean = by[0];
  if (lean.p < 0.45) { const two = [by[0], by[1]].sort((x, y) => "1X2".indexOf(x.k) - "1X2".indexOf(y.k)), ks = two.map(x => x.k).join("");
    lean = {k: ks, label: ks === "12" ? `${home} or ${away}, no draw` : ks === "1X" ? `${home} or draw` : `${away} or draw`, ok: (h, a) => two.some(x => x.ok(h, a)), p: two[0].p + two[1].p}; }
  const goals = over >= 0.5 ? {label: "Over 2.5 goals", p: over, ok: (h, a) => h + a >= 3} : {label: "Under 2.5 goals", p: 1 - over, ok: (h, a) => h + a < 3};
  const btts = both >= 0.5 ? {label: "Both teams score", p: both, ok: (h, a) => h > 0 && a > 0} : {label: "Not both teams score", p: 1 - both, ok: (h, a) => !(h > 0 && a > 0)};
  return {o, lean, goals, btts};
}
// Everything a match's numbers say, for EVERY MATCH and the match page: the result it leans to (a double chance
// when no single result is likely enough, under 45 out of 100), goals over or under 2.5, whether both teams
// score, and its score. Each line with THE MACHINE's own price: the lowest worth taking. A board match brings the
// brain's own shares (pub, from the same futures as its score); others are read from their expected goals.
function reads(lh, la, home, away, pub) {
  const P = grid(lh, la), sum = f => P.reduce((x, [h, a, v]) => x + (f(h, a) ? v : 0), 0);
  const ok3 = Array.isArray(pub?.o) && pub.o.length === 3 && Number.isFinite(pub.over) && Number.isFinite(pub.btts);
  const L = ok3 ? lines(pub.o, pub.over, pub.btts, home, away)
    : lines([sum((h, a) => h > a), sum((h, a) => h === a), sum((h, a) => a > h)], sum((h, a) => h + a >= 3), sum((h, a) => h > 0 && a > 0), home, away);
  return {...scoreFor(lh, la, L), ...L, lam: [lh, la]};
}
const price = p => p > 0 ? odd(Math.max(1.01, 1 / p)) : "--";
// how a read stands against a score ("2-1"): "win" or "lose", or "" with no score yet
const against = (x, sc) => { const m = /^(\d+)\s*-\s*(\d+)$/.exec(String(sc || "").trim()); return m ? (x.ok(+m[1], +m[2]) ? "win" : "lose") : ""; };
// the read as a block on a match page: a bar for each result with its price, the goals each side should score,
// and the three lines. Once the match is over (or while it's played) each line shows how it's going.
// with the pick; older boards get it worked out here from lam.
function scoreOf(p) {
  const lam = Array.isArray(p?.lam) && p.lam.length === 2 && p.lam.every(Number.isFinite), s = lam ? reads(p.lam[0], p.lam[1], p.home, p.away, p.reads) : {score: "", also: []};
  if (board().score_rule >= 2 && p?.predicted) return {score: p.predicted, also: lam ? [s.score, ...s.also].filter(x => x !== p.predicted).slice(0, 2) : []};
  return s.score ? s : {score: p?.predicted || "", also: []};
}
// ------------------------------------------------------------ a slip sent with a link (16 Dec, Michael)
// The link holds the day and the picks, nothing about the person: #s=2026-12-16~fixture|pick~fixture|pick
const slipLink = (keys, date = boardDate()) => SITE() + "#s=" + [date, ...keys].map(encodeURIComponent).join("~");
function readSlipLink(h) {
  const parts = h.slice(3).split("~").map(x => { try { return decodeURIComponent(x); } catch { return ""; } });
  return {date: parts[0], keys: [...new Set(parts.slice(1).filter(k => k.includes("|")))].slice(0, 20)};
}
const SITE = () => location.origin + location.pathname;
