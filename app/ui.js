// Blackbox interface (rebuilt 17 Dec 2026). Draws the screens from core.js; nothing here decides a pick.
'use strict';

// ------------------------------------------------------------ usage (anonymous: this phone's random number)
const track = (ev, k = "") => {
  try {
    const body = JSON.stringify({id: String(devId()), ev, k: String(k).slice(0, 40)});
    if (!navigator.sendBeacon?.("api/e", new Blob([body], {type: "application/json"})))
      fetch("api/e", {method: "POST", headers: {"Content-Type": "application/json"}, body, keepalive: true}).catch(() => {});
  } catch {}
};
window.addEventListener("error", e => track("error", String(e.message || "").slice(0, 40)));

// ------------------------------------------------------------ state
let screen = "today", filter = "all", side = "board", openId = null, fxOpen = null, friend = null;
let FX = null, fxAt = 0, built = null, wanted = store.get("bb-target") || "", wantN = Number(store.get("bb-n")) || 0;
const seen = {}, MX = {};
const NAME = () => store.get("bb-name") || "";
HOOKS.history = () => { if (screen === "history") renderHistory(); };

const n = (k, one, many = one + (/[a-z]/.test(one) ? "s" : "S")) => `${k} ${k === 1 ? one : many}`;
const crest = (u, nm, cls = "") => u ? `<img class="${cls}" src="${esc(u)}" alt="" loading="lazy" onerror="this.outerHTML='<span class=&quot;ph ${cls}&quot;>${esc((nm || "?")[0])}</span>'">` : `<span class="ph ${cls}">${esc((nm || "?")[0])}</span>`;
// every club's crest, wherever a team shows (18 Dec 2026): from the board and every fixture of the day, by name;
// a club ESPN has no crest for gets its initial in a small badge
const LOGOS = {t: null, fx: null, m: new Map()};
function logoOf(nm) {
  if (!nm) return "";
  if (LOGOS.t !== T || LOGOS.fx !== FX) {
    const m = new Map(), put = (n, u) => { if (n && u && !m.has(n)) m.set(n, u); };
    for (const p of allPicks()) { put(p.home, p.home_logo); put(p.away, p.away_logo); }
    for (const l of FX?.leagues || []) for (const f of l.fixtures || []) { put(f.home?.name, f.home?.logo); put(f.away?.name, f.away?.logo); }
    Object.assign(LOGOS, {t: T, fx: FX, m});
  }
  return LOGOS.m.get(nm) || "";
}
const crestS = (u, nm) => { u = u || logoOf(nm);
  return u ? `<img class="cr" src="${esc(u)}" alt="" loading="lazy" onerror="this.outerHTML='<span class=&quot;cr ph&quot;>${esc((nm || "").trim()[0] || "")}</span>'">`
    : nm ? `<span class="cr ph">${esc(nm.trim()[0] || "")}</span>` : ""; };
const vs = (h, a, hl, al) => `${crestS(hl, h)}${esc(h)} v ${crestS(al, a)}${esc(a)}`;
const tot = legs => legs.reduce((a, l) => a * (l.odds || 1), 1);
// where a price comes from (19 Dec 2026, Admin: odds must be real): the bookmaker's name, or plainly that none priced it
const src = p => p?.book ? `<span class="src">${esc(String(p.book).toUpperCase())}</span>` : p?.odds ? `<span class="src no">NO BOOKMAKER PRICE · THE MACHINE'S OWN</span>` : "";
const pillG = g => `<span class="pill ${g.cls === "in" ? "live" : g.cls ? "p-" + g.cls : ""}">${g.word}</span>`;
const addBtn = (fid, id) => { const on = slip().includes(legKey(fid, id));
  return `<button class="add ${on ? "in" : ""}" data-add="${esc(legKey(fid, id))}" aria-label="${on ? "Remove from" : "Add to"} my slip">${on ? "✓" : "+"}</button>`; };

// ------------------------------------------------------------ loading
async function load() {
  T = (await get("api/tickets")) || T;
  react(); render();
  if (T) { alertNew(); sayHello(); }
  loadFx();
  if (friend && T && !friend.shown) { friend.shown = true; openSheet(friendView()); }
}
async function loadFx() {
  const live = (FX?.leagues || []).some(l => l.fixtures.some(f => f.state === "in"));
  if (FX && Date.now() - fxAt < (live || FX.down ? 60e3 : 300e3)) return;
  fxAt = Date.now();
  const parts = (await Promise.all([0, 1].map(i => get("api/fixtures?part=" + i)))).filter(x => x?.leagues);
  if (!parts.length) return;
  // 17 Dec 2026: a league that could not be read this time keeps the games it showed before (EVERY MATCH went 4, then 25)
  const got = parts.flatMap(x => x.leagues), have = new Set(got.map(l => l.slug));
  const kept = parts.some(x => x.partial) && FX?.date === parts[0].date ? FX.leagues.filter(l => !have.has(l.slug)) : [];
  if (parts.some(x => x.partial)) fxAt = Date.now() - 250e3;   // ask again in about a minute
  FX = {date: parts[0].date, leagues: [...got, ...kept], down: parts.every(x => x.error)};
  if (screen === "picks") renderPicks();
  if (screen === "match" && fxOpen) renderMatch();
}
const fxAll = () => (FX?.leagues || []).flatMap(l => l.fixtures.map(f => ({...f, league: l.name, slug: l.slug})));
const fxScore = f => f.state !== "pre" && f.home.score != null && f.away.score != null ? `${f.home.score}-${f.away.score}` : "";
const fxBoard = f => allPicks().find(p => String(p.fixture_id) === f.id);

// ------------------------------------------------------------ the person
function greet() {
  const h = Number(fmt(Date.now(), {hour: "2-digit", hour12: false})) % 24;
  return h >= 5 && h < 12 ? "Good morning" : h >= 12 && h < 17 ? "Good afternoon" : h >= 17 && h < 22 ? "Good evening" : "Still up";
}
let lineN = Number(store.get("bb-line") || Math.floor(Math.random() * 10000));
function nextLine() {
  if (typeof LINES_A === "undefined") return "";
  lineN = (lineN + 1) % 10000; store.set("bb-line", lineN);
  const k = (lineN * 7919) % 10000;
  return `${LINES_A[Math.floor(k / 100)]}. ${LINES_B[k % 100]}.`;
}
function askName() {
  const el = document.createElement("div");
  el.className = "hi"; el.id = "hi";
  el.innerHTML = `<span class="mark"><i></i>BLACKBOX</span><h1>${NAME() ? "What should we call you now?" : "Welcome.<br>What should we call you?"}</h1>
    <p>Your name stays on this phone. Nothing about you leaves it.</p>
    <input class="field" id="nm" maxlength="24" autocomplete="given-name" placeholder="Your name" value="${esc(NAME())}">
    <button class="btn go wide" id="nmok" ${NAME() ? "" : "disabled"}>CONTINUE</button>`;
  document.body.appendChild(el);
  const i = $("#nm"), ok = $("#nmok");
  i.addEventListener("input", () => ok.disabled = !i.value.trim());
  const save = () => { const v = i.value.trim().replace(/\s+/g, " "); if (!v) return; store.set("bb-name", v); el.remove(); render(); };
  ok.addEventListener("click", save); i.addEventListener("keydown", e => e.key === "Enter" && save());
  setTimeout(() => i.focus(), 250);
}
function sayHello() {
  const day = new Date(Date.now() + 3600e3).toISOString().slice(0, 10);
  if (store.get("bb-hi") === day) return; store.set("bb-hi", day);
  const ua = navigator.userAgent, kind = NATIVE ? "app" : /android/i.test(ua) ? "android" : /iphone|ipad/i.test(ua) ? "iphone" : "computer";
  fetch("api/hello", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: String(devId()), kind, home: standalone()})}).catch(() => {});
}

// ------------------------------------------------------------ THE SCAN (21 Dec 2026): the board as a radar sweep.
// Each match is a blip: its bearing is its kickoff on the clock face, its distance from the centre how sure the
// answer is (the surest sit closest), its colour how it stands. Tap a blip to open the match.
function radar(rel, lean = []) {
  const blips = [...rel, ...lean].map(p => {
    const k = p.kickoff ? new Date(p.kickoff) : null, a = k ? ((k.getUTCHours() + 1) % 12 + k.getUTCMinutes() / 60) / 12 * 2 * Math.PI : 0;
    const r = 10 + 34 * (1 - Math.min(0.9, Math.max(0.3, chance(p) || 0.5))) / 0.6, s = st(p), c = s === "in" ? "in" : how(p);
    return `<button class="blip ${c} ${lean.includes(p) ? "lean" : ""}" style="left:${(50 + r * Math.sin(a)).toFixed(1)}%;top:${(50 - r * Math.cos(a)).toFixed(1)}%" data-match="${p.fixture_id}" aria-label="${esc(p.home)} v ${esc(p.away)}"></button>`; }).join("");
  return `<div class="radar"><i class="ring" style="inset:16%"></i><i class="ring" style="inset:32%"></i><i class="ax h"></i><i class="ax v"></i><div class="sweep"></div><i class="rmid"></i>${blips}<span class="rlab">${esc(SKINS[skin()][0])} · ${n(rel.length + lean.length, "MATCH", "MATCHES")}</span></div>`;
}
function renderToday() {
  const B = board(), rel = B.relevant, d = today();
  // 17 Dec 2026: "landed" and "fell" count settled picks only; a pick still being played counts as live
  const cnt = k => rel.filter(p => st(p) === k).length;
  let h = `<h1 class="hello"><button data-name>${greet()} · ADMIN:</button> <span>${esc(NAME() || "UNKNOWN")}</span></h1>${radar(rel, B.irrelevant || [])}`;
  if (!T) { $("#s-today").innerHTML = h + `<div class="sk"></div>`.repeat(3); return; }
  const live = cnt("in");
  h += `<div class="trio"><div><span class="k">PICKS</span><b class="num">${rel.length}</b></div>
    <div><span class="k">LANDED</span><b class="num ${cnt("win") ? "c-win" : ""}">${cnt("win")}<span class="mute" style="font-size:15px">${cnt("lose") ? " / " + cnt("lose") : ""}</span></b></div>
    <div><span class="k">${live ? "LIVE" : "NEXT"}</span><b class="num ${live ? "c-in" : ""}" ${live ? "" : `id="count"`} style="${live ? "" : "font-size:20px;margin-top:16px"}">${live || ""}</b></div></div>
    <div class="bar">${rel.length ? rel.map(p => `<i class="${st(p) === "in" ? "in" + (how(p) ? " soft " + how(p) : "") : how(p)}"></i>`).join("") : "<i></i>"}</div>`;
  if (B.note) h += `<div class="voice"><b>KEMI · ${esc(B.note.title || "")}</b><p>${esc(B.note.body ?? B.note)}</p></div>`;
  else h += `<div class="voice"><p id="quote">${esc(nextLine())}</p></div>`;
  const hto = htOpen();
  if (hto.length) h += `<button class="card next alert press" style="margin-top:14px" data-go="live"><div style="min-width:0"><div class="k c-in">LIVE CALL · ${esc(hto[0].at)}</div>
    <div class="m">${esc(hto[0].home)} v ${esc(hto[0].away)}: ${esc(hto[0].options[0].label)}</div></div><div class="t num c-in">${odd(hto[0].options[0].odds)}</div></button>`;
  h += planCard();
  h += `<div class="sec"><span class="k">TICKETS</span></div><div class="grid2">` + ["anchor", "climb"].map(k => {
    const t = d[k], has = t?.legs?.length, g = has ? group(t.legs, t.result) : null;
    return `<button class="tile press ${g ? "b-" + g.cls : ""}" data-ticket="${k}"><div class="k">${esc(T.tickets?.[k]?.name || k)}</div>
      <div><div class="o num">${has ? odd(t.odds) : "--"}</div><div class="w ${g ? "c-" + g.cls : ""}">${g ? g.word : "NONE TODAY"}${has ? " · " + n(t.legs.length, "PICK") : ""}</div></div></button>`; }).join("") + `</div>`;
  const order = [...rel].sort((a, b) => (st(a) === "in" ? -1 : 0) - (st(b) === "in" ? -1 : 0) || new Date(a.kickoff) - new Date(b.kickoff));
  if (rel.length) h += `<div class="sec"><span class="k">TONIGHT</span><span class="k">${rel.length}</span></div>` + order.slice(0, 6).map(row).join("")
    + (rel.length > 6 ? `<button class="more wide" data-go="picks">ALL ${rel.length} PICKS</button>` : "");
  else h += `<p class="empty">No picks on tonight's board. Saying nothing is also a read. The next board comes with tonight's run.</p>`;
  $("#s-today").innerHTML = installCard() + h;
  countdown();
}
function countdown() {
  const c = $("#count"); if (!c) return;
  const up = allPicks().filter(p => p.kickoff && new Date(p.kickoff) > Date.now()).sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff))[0];
  if (!up) { c.textContent = ""; return; }
  const ms = new Date(up.kickoff) - Date.now(), hh = Math.floor(ms / 36e5), mm = Math.floor(ms / 6e4) % 60, ss = Math.floor(ms / 1e3) % 60;
  c.textContent = (hh ? hh + ":" : "") + String(mm).padStart(2, "0") + ":" + String(ss).padStart(2, "0");
  c.title = `${up.home} v ${up.away}`;
}

// ------------------------------------------------------------ PICKS
function row(p) {
  const s = st(p), h = how(p), id = "p" + p.fixture_id;
  const fl = seen[id] !== undefined && seen[id] !== s + h ? " flash" : ""; seen[id] = s + h;
  const top = s !== "" && (p.score || p.final_score) ? esc(p.score || p.final_score) : hhmm(p.kickoff);
  const sub = s === "in" ? esc(minute(p) || "LIVE") : s === "" ? fmt(p.kickoff, {weekday: "short"}).toUpperCase() : "FT";
  return `<button class="row press${fl}" data-match="${p.fixture_id}">
    <div class="when"><b class="num ${h ? "c-" + h : ""}">${top}</b><small>${sub}</small></div>
    <div style="min-width:0"><div class="teams">${vs(p.home, p.away, p.home_logo, p.away_logo)}</div><div class="pk ${h ? "c-" + h : ""}">${esc(said(p))}${s === "" && pulseOf(legKey(p.fixture_id, p.id)) ? `<span class="mute"> · on ${n(pulseOf(legKey(p.fixture_id, p.id)), "slip")}</span>` : ""}</div></div>
    <div class="end"><span class="x num">${odd(p.odds)}</span>${s === "" && !h ? (p.book ? `<span class="play">PLAY</span>` : `<span class="pill">NO BOOK</span>`) : pill(p)}</div></button>`;
}
function fxRow(f) {
  const p = fxBoard(f), sc = fxScore(f), h = p ? how(p) : "";
  const sub = f.state === "in" ? esc(f.clock || "LIVE") : f.state === "post" ? "FT" : "";
  return `<button class="row press ${p ? "" : "dimrow"}" data-fx="${esc(f.id)}">
    <div class="when"><b class="num ${h ? "c-" + h : ""}">${sc || hhmm(f.kickoff)}</b><small>${sub}</small></div>
    <div style="min-width:0"><div class="teams">${vs(f.home.name, f.away.name, f.home.logo, f.away.logo)}</div><div class="pk ${h ? "c-" + h : ""}">${p ? esc(said(p)) + (p.predicted ? `<span class="mute"> · ${esc(p.predicted)}</span>` : "") : `<span class="mute">NOT READ TONIGHT</span>`}</div></div>
    <div class="end">${p ? `<span class="x num">${odd(p.odds)}</span>${p.book ? "" : `<span class="pill">NO BOOK</span>`}` : f.state === "in" ? `<span class="pill live">LIVE</span>` : ""}</div></button>`;
}
function renderPicks() {
  const B = board();
  const keep = s => filter === "all" || (filter === "live" && s === "in") || (filter === "next" && s === "") || (filter === "done" && ["win", "lose", "void", "post"].includes(s));
  let h = `<h2 class="title">Picks</h2><div class="seg">${[["board", `THE BOARD · ${B.relevant.length}`], ["all", `EVERY MATCH${FX ? " · " + fxAll().length : ""}`], ["days", "DAYS"]]
    .map(([k, t]) => `<button data-side="${k}" class="${side === k ? "on" : ""}">${t}</button>`).join("")}</div>
    <div class="chips">${[["all", "ALL"], ["live", "LIVE"], ["next", "TO PLAY"], ["done", "DONE"]].map(([k, t]) => `<button data-f="${k}" class="${filter === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  if (side === "days") { $("#s-picks").innerHTML = h.replace(/<div class="chips">[\s\S]*$/, "") + daysHtml(); return; }
  if (side === "all") {
    if (!FX) h += `<div class="sk"></div>`.repeat(6);
    else {
      const ls = FX.leagues.map(l => ({...l, list: l.fixtures.filter(f => keep(f.state === "pre" ? "" : f.state))})).filter(l => l.list.length);
      h += ls.length ? ls.map((l, i) => `<details ${i < 5 ? "open" : ""}><summary class="sec"><span class="k">${esc(l.name)}</span><span class="k">${l.list.length}</span></summary>${l.list.map(fxRow).join("")}</details>`).join("")
        : `<p class="empty">${FX.down ? "The match list couldn't load just now. It tries again by itself within a minute; pull down to try now." : filter === "all" ? "No matches in the leagues THE MACHINE follows today." : "No matches here right now."}</p>`;
    }
  } else {
    const list = B.relevant.filter(p => keep(st(p)));
    h += list.length ? list.map(row).join("") : `<p class="empty">Nothing here right now.</p>`;
  }
  $("#s-picks").innerHTML = h;
}
// DAYS (19 Dec 2026, Admin: bring it back): any day's board, from app/boards (the last 45 days are kept)
const DAYS = {list: null, day: null, b: null};
async function loadDay(d) {
  DAYS.list = DAYS.list || await get("boards/index.json") || [];
  DAYS.day = d || DAYS.day || DAYS.list.find(x => !x.preview)?.date || T?.today; DAYS.b = null;
  if (side === "days") renderPicks();
  DAYS.b = await get(`boards/${DAYS.day}.json`) || {fixtures: []};
  if (side === "days" && screen === "picks") renderPicks();
}
function daysHtml() {
  if (!DAYS.list) { loadDay(); return `<div class="sk"></div>`.repeat(4); }
  const L = DAYS.list, d = DAYS.day, i = L.find(x => x.date === d) || {};
  let h = `<div class="inrow"><input class="field" type="date" id="dpick" value="${esc(d || "")}" min="${esc(L.at(-1)?.date || "")}" max="${esc(L[0]?.date || "")}" aria-label="Pick a day"></div>
    <div class="chips">${L.slice(0, 14).map(x => `<button data-day="${x.date}" class="${x.date === d ? "on" : ""}">${x.preview ? "EARLY LOOK · " : ""}${esc(fmt(x.date + "T12:00:00Z", {weekday: "short", day: "numeric"}).toUpperCase())}</button>`).join("")}</div>`;
  if (!DAYS.b) return h + `<div class="sk"></div>`.repeat(4);
  const ps = DAYS.b.fixtures || [];
  h += `<div class="sec"><span class="k">${esc(fmt(d + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}).toUpperCase())}</span><span class="k">${i.preview ? "EARLY LOOK" : i.picks != null ? `${i.landed} LANDED · ${i.fell} FELL` : n(ps.length, "PICK")}</span></div>`
    + (i.preview ? `<p class="note">Tomorrow, read on the prices out now. Tonight's run reads it again with the team news, and that board is the one to play.</p>` : "");
  return h + (ps.length ? ps.map(p => row({...p, score: p.final_score})).join("").replace(/data-match="[^"]*"/g, "") : `<p class="empty">No picks were published that day.</p>`);
}

// ------------------------------------------------------------ a match (a full screen: scrolls with the page)
function matchHtml(p) {
  const s = st(p), h = how(p), sc = s !== "" ? p.score || p.final_score : "";
  const out = [...(p.out?.home || []).map(x => `${x} (${p.home})`), ...(p.out?.away || []).map(x => `${x} (${p.away})`)];
  const calls = HT().filter(c => String(c.fixture_id) === String(p.fixture_id)).slice().reverse();
  const so = scoreOf(p), lean = board().irrelevant.includes(p);
  return `<button class="back" data-back>‹ BACK</button><div class="k" style="text-align:center">${esc(p.competition || "")}</div>
    <div class="face"><div class="side">${crest(p.home_logo, p.home)}<span>${esc(p.home)}</span></div>
      <div class="score"><b class="num ${h ? "c-" + h : ""}">${sc ? esc(sc) : hhmm(p.kickoff)}</b><small>${s === "in" || p.state === "in" ? `<span class="pill live">${esc(minute(p) || "LIVE")}</span>` : s === "" ? `<span class="k">${fmt(p.kickoff, {weekday: "short", day: "numeric", month: "short"}).toUpperCase()}</span>` : `<span class="k">FULL TIME</span>`}</small></div>
      <div class="side">${crest(p.away_logo, p.away)}<span>${esc(p.away)}</span></div></div>
    ${lean ? "" : `<div class="the ${h ? "b-" + h : ""}"><div class="k">THE PICK</div>
      <div class="pk ${h ? "c-" + h : ""}">${esc(said(p))}</div>${bkTag(p)}
      <div class="row2"><div><span class="x num">${odd(p.odds)}</span>${src(p)}${st(p) === "" ? `<span class="play big">PLAY IT</span>` : ""}</div><span style="display:flex;align-items:center;gap:6px">${pill(p)}${p.id ? addBtn(p.fixture_id, p.id) : ""}</span></div></div>`}
    <div class="facts"><div class="fact"><span class="k">KICKOFF</span><b class="num">${p.kickoff ? fmt(p.kickoff, {weekday: "short", hour: "2-digit", minute: "2-digit"}) : "--"}</b></div>
      <div class="fact"><span class="k">ITS SCORE</span><b class="num">${esc(so.score || "--")}</b></div>
      ${out.length ? `<div class="fact wide"><span class="k">MISSING</span><b style="font:500 13.5px/1.4 var(--sans)">${esc(out.join(", "))}</b></div>` : ""}</div>
    ${p.story ? `<p class="story">${esc(p.story)}</p>` : ""}
    ${(p.more || []).length ? `<div class="sec"><span class="k">OTHER WAYS TO PLAY IT</span><span class="k">${p.more.length}</span></div>` + p.more.map(m =>
      `<div class="opt"><span><span class="w">${esc(said(m))}</span>${m.book ? `<span class="bk">${esc(String(m.book).toUpperCase())}${st(p) === "" ? "" : " · " + esc(WORD[m.result] || word({...m, state: p.state}))}</span>` : ""}</span><span style="display:flex;align-items:center"><span class="x num">${odd(m.odds)}</span>${addBtn(p.fixture_id, m.id)}</span></div>`).join("") : ""}
    ${p.final_score ? `<div data-film="${esc(p.fixture_id)}">${FILM[p.fixture_id] ? filmHtml(FILM[p.fixture_id]) : ""}</div>` : ""}
    ${calls.length ? `<div class="sec"><span class="k">LIVE CALLS IN THIS MATCH</span><span class="k">${calls.length}</span></div>` + calls.map(c =>
      `<div class="opt"><span><span class="w">${esc(c.options[0].label)}</span><span class="bk">${esc(c.at)} · ${esc(c.ht)}${c.open ? " · OPEN NOW" : ""}</span></span><span style="display:flex;align-items:center"><span class="x num">${odd(c.options[0].odds)}</span>${addBtn(p.fixture_id, "ht-" + c.options[0].id)}</span></div>`).join("") : ""}
    ${memBlock(p.home, p.away)}
    ${(p.slug || p.live?.slug) ? mxBlock(p.slug || p.live.slug, p.event || p.live?.event || p.fixture_id, p.home, p.away) : ""}`;
}
function fxHtml(f) {
  const sc = fxScore(f);
  return `<button class="back" data-back>‹ BACK</button><div class="k" style="text-align:center">${esc(f.league)}</div>
    <div class="face"><div class="side">${crest(f.home.logo, f.home.name)}<span>${esc(f.home.name)}</span></div>
      <div class="score"><b class="num">${sc || hhmm(f.kickoff)}</b><small>${f.state === "in" ? `<span class="pill live">${esc(f.clock || "LIVE")}</span>` : f.state === "post" ? `<span class="k">FULL TIME</span>` : `<span class="k">${fmt(f.kickoff, {weekday: "short", day: "numeric", month: "short"}).toUpperCase()}</span>`}</small></div>
      <div class="side">${crest(f.away.logo, f.away.name)}<span>${esc(f.away.name)}</span></div></div>
    <div class="the dim"><div class="k">NOT READ TONIGHT</div><p class="say">The Machine studies the matches it can price and read best each night. This one was not among them, so it has no pick and no price. Its memory of both clubs is below.</p></div>
    ${memBlock(f.home.name, f.away.name)}
    ${f.slug ? mxBlock(f.slug, f.id, f.home.name, f.away.name) : ""}`;
}
function mxBlock(slug, id, home, away) {
  const k = slug + "|" + id;
  return `<div data-mx="${esc(k)}" data-h="${esc(home)}" data-a="${esc(away)}">${MX[k]?.d ? mxHtml(MX[k].d, home, away) : `<div class="sk" style="height:90px"></div>`}</div>`;
}
function mxHtml(d, home, away) {
  if (!d || d.error) return "";
  let h = "";
  const fm = x => x ? `<span class="frm">${[...x.slice(-5)].map(c => `<i class="${c}">${c}</i>`).join("")}</span>` : `<span class="k">--</span>`;
  if (d.form?.home || d.form?.away) h += `<div class="sec"><span class="k">FORM · LAST FIVE</span></div><div class="fr"><span>${esc(home)}</span>${fm(d.form.home)}</div><div class="fr"><span>${esc(away)}</span>${fm(d.form.away)}</div>`;
  if (d.stats?.length) h += `<div class="sec"><span class="k">THE NUMBERS</span></div>` + d.stats.map(x => {
    const a = parseFloat(x.home) || 0, b = parseFloat(x.away) || 0, t = a + b || 1;
    return `<div class="st"><div class="n"><b>${esc(x.home)}${x.unit}</b><span>${esc(x.label)}</span><b>${esc(x.away)}${x.unit}</b></div><div class="v"><b style="width:${a / t * 100}%"></b><s style="width:${b / t * 100}%"></s></div></div>`; }).join("");
  const L = d.lineups || {}, col = (l, nm) => `<div><span class="fm">${esc(nm.toUpperCase())}${l.formation ? " · " + esc(l.formation) : ""}</span><ol>${l.xi.map(x =>
    `<li class="${x.off ? "off" : ""}"><b>${esc(x.n)}</b>${esc(x.name)}</li>`).join("")}</ol>${l.on?.length ? `<span class="bk">ON: ${esc(l.on.join(", "))}</span>` : ""}</div>`;
  if (L.home && L.away) h += `<div class="sec"><span class="k">LINEUPS</span></div><div class="xi">${col(L.home, home)}${col(L.away, away)}</div>`;
  else h += `<p class="note">Lineups show here once the teams are named, usually an hour before kickoff.</p>`;
  return h;
}
async function fillMx() {
  for (const el of $$("[data-mx]")) {
    const k = el.dataset.mx, c = MX[k], live = !!$("#s-match .pill.live");
    if (c && (c.busy || Date.now() - c.at < (live ? 30e3 : 60e3))) { if (c.d) el.innerHTML = mxHtml(c.d, el.dataset.h, el.dataset.a); continue; }
    MX[k] = {...c, busy: true};
    const [slug, id] = k.split("|"), d = await get(`api/match?slug=${encodeURIComponent(slug)}&id=${encodeURIComponent(id)}`);
    MX[k] = {d: d || c?.d || {error: "none"}, at: Date.now()};
    for (const now of $$("[data-mx]")) if (now.dataset.mx === k) now.innerHTML = mxHtml(MX[k].d, now.dataset.h, now.dataset.a);
  }
}
// THE FILM (Femi): no free source has match video, so the match is rebuilt from its play-by-play
const FILM = {};
function filmHtml(f) {
  if (!f?.reel?.length) return "";
  const top = Math.max(1, ...f.pressure.flat()), T_ = f.totals || {}, pair = k => T_[k] ? `${T_[k][0]} - ${T_[k][1]}` : "--";
  const icon = {goal: "GOAL", on: "ON TARGET", off: "WIDE", blocked: "BLOCKED", corner: "CORNER", yellow: "YELLOW", red: "RED", sub: "SUB", offside: "OFFSIDE", foul: "FOUL"};
  return `<div class="sec"><span class="k">THE FILM · WHO HAD THE GAME</span><span class="k">${esc(f.score || "")}</span></div>
    <div class="film">${f.pressure.map(([a, b]) => `<i title=""><b style="height:${a / top * 50}%"></b><s style="height:${b / top * 50}%"></s></i>`).join("")}</div>
    <div class="fr"><span class="k">${esc(f.home)} ABOVE · ${esc(f.away)} BELOW · FIVE MINUTES A BAR</span></div>
    <div class="facts" style="grid-template-columns:1fr 1fr 1fr"><div class="fact"><span class="k">ATTEMPTS</span><b>${pair("attempts")}</b></div><div class="fact"><span class="k">ON TARGET</span><b>${pair("on_target")}</b></div><div class="fact"><span class="k">CORNERS</span><b>${pair("corners")}</b></div></div>
    <details style="margin-top:10px"><summary class="k">THE REEL · ${f.reel.length} MOMENTS</summary><div class="reel">${f.reel.filter(r => r[3] !== "foul").map(([m, , , k, t]) =>
      `<p class="${k === "goal" ? "goal" : ""}"><b>${m}'</b><span>${icon[k] || ""} · ${esc(t)}</span></p>`).join("")}</div></details>`;
}
async function fillFilm() {
  for (const el of $$("[data-film]")) {
    const id = el.dataset.film; if (id in FILM) continue;
    FILM[id] = null; FILM[id] = await get(`films/${id}.json`);
    for (const now of $$(`[data-film="${id}"]`)) now.innerHTML = filmHtml(FILM[id]);
  }
}
function renderMatch() {
  let h = "";
  if (openId) { const p = allPicks().find(x => String(x.fixture_id) === String(openId)); h = p ? matchHtml(p) : ""; }
  else if (fxOpen) { const f = fxAll().find(x => x.id === String(fxOpen)); h = f ? fxHtml(f) : ""; }
  $("#s-match").innerHTML = h || `<button class="back" data-back>‹ BACK</button><p class="empty">This match isn't on today's list any more.</p>`;
  fillMx(); fillMem(); fillFilm();
}

// ------------------------------------------------------------ LIVE: a tracker that reacts while matches are played
const FEED = [];            // what just happened, newest first (this phone, this session)
const held = () => new Set([...slip(), ...todayLocks().flatMap(x => x.legs.map(l => l.key))]);
const holds = p => { const h = held(); return h.has(legKey(p.fixture_id, p.id)) || (p.more || []).some(m => h.has(legKey(p.fixture_id, m.id))); };
let PREV = null;
function react() {
  const now = {};
  for (const p of allPicks()) now[p.fixture_id] = {score: p.score || p.final_score || "", st: st(p), how: how(p)};
  if (PREV) for (const p of allPicks()) {
    const a = PREV[p.fixture_id], b = now[p.fixture_id]; if (!a) continue;
    const mine = holds(p), at = minute(p) ? " · " + minute(p) : "";
    if (b.score && a.score !== b.score && b.st === "in") event(`GOAL${at}`, `${p.home} ${b.score} ${p.away}`, mine ? "in" : "", mine);
    if (["win", "lose", "void"].includes(b.how) && a.how !== b.how && (b.st !== "in" || p.result))
      event(b.how === "win" ? "LANDED" : b.how === "lose" ? "FELL" : "VOID", `${said(p)} · ${p.home} v ${p.away}`, b.how, mine);
    else if (b.st === "in" && a.st === "in" && a.how !== b.how && b.how) event(b.how === "win" ? "GOING WELL" : "GOING BADLY", `${said(p)} · ${p.home} ${b.score} ${p.away}`, b.how, mine);
  }
  PREV = now;
}
function event(head, line, cls, loud) {
  FEED.unshift({head, line, cls, at: Date.now()}); FEED.length = Math.min(FEED.length, 20);
  if (loud) { toast(`${head}: ${line}`); try { navigator.vibrate?.(cls === "lose" ? [60] : [20, 40, 20]); } catch {} }
}
// Live is a glance: one line of where things stand, one call per match (its other options fold away),
// your matches first, five calls before SHOW ALL. Opened folds survive the 30-second refresh.
const LIVE = {all: false, board: false};
// THE TIDE (18 Dec 2026): which way each game is flowing (toward a crest) and how hot it is; no numbers
const tideOf = id => (board().tides || []).find(x => String(x.fixture_id) === String(id));
function tideBar(t, hl, al) {
  if (!t) return "";
  const w = Math.round(Math.min(1, Math.abs(t.tide)) * 50), side = t.tide >= 0 ? "h" : "a", hot = t.heat >= 1.4 ? "hot" : t.heat <= 0.5 ? "calm" : "";
  return `<div class="tide ${hot}">${crestS(hl, " ")}<div class="tt"><i class="${side}" style="width:${w}%"></i><b></b></div>${crestS(al)}</div>`;
}
function callCard(c) {
  const top = c.options[0], l = findLeg(legKey(c.fixture_id, "ht-" + top.id)) || top, hw = how(l);
  const tag = c.open ? `OPEN · ${c.left || 1} MIN` : esc(l.score || c.ht || "") + (l.minute ? " · " + esc(l.minute) : st(l) === "in" ? "" : " FT");
  return `<div class="card call ${c.open ? "alert" : ""} ${hw ? "b-" + hw : ""}">
    <div class="callhd"><span class="tm">${vs(c.home, c.away, c.home_logo, c.away_logo)}</span><span class="pill ${c.open || st(l) === "in" ? "live" : hw ? "p-" + hw : ""}">${tag}</span></div>
    ${tideBar(tideOf(c.fixture_id), logoOf(c.home), logoOf(c.away))}<p class="why">${esc(c.read)}</p>
    <div class="callpk"><div class="w ${hw ? "c-" + hw : ""}">${esc(top.label)}</div>
      <span style="display:flex;align-items:center"><b class="x num c-in" style="font-size:20px">${odd(top.odds)}</b>${addBtn(c.fixture_id, "ht-" + top.id)}</span></div>
    </div>`;
}
function renderLive() {
  const all = HT(), open = htOpen(), playing = allPicks().filter(p => st(p) === "in");
  const can = "Notification" in window && "serviceWorker" in navigator && "PushManager" in window, on = can && Notification.permission === "granted" && store.get("bb-push") === "1";
  const LR = T?.live_record, rec = LR && LR.landed + LR.fell ? `${LR.landed} of ${LR.landed + LR.fell} calls landed this month` : "";
  const took = c => holds({fixture_id: c.fixture_id, id: "ht-" + c.options[0].id}), mineFirst = [...all.filter(took), ...all.filter(c => !took(c))];
  const say = playing.length
    ? `${n(playing.length, "match", "matches")} playing${open.length ? `, ${n(open.length, "call")} open now` : all.length ? `, ${n(all.length, "call")} today` : ""}.`
    : all.length ? `No board match is playing. ${n(all.length, "call")} today.` : "Nothing on yet.";
  let h = `<h2 class="title">Live</h2><div class="bubble solo"><span class="who">THE MACHINE</span>${say} ${all.length
    ? "Each card is one match: where it is heading, and my call. Play it. Green means it is landing as things stand."
    : playing.length ? "I'm reading every game minute by minute. When one turns, I call it and your phone hears it." : "I start reading the moment the first board match kicks off."}${rec ? `<span class="rec">${rec}</span>` : ""}</div>`;
  if (!on && can && Notification.permission !== "denied") h += `<button class="btn wide" data-notify style="margin-top:12px">TELL ME WHEN A CALL COMES</button>`;
  else if (!on && isIOS() && !standalone()) h += `<p class="note">On iPhone, add Blackbox to your Home Screen to get call alerts.</p>`;
  if (all.length) {
    const shown = LIVE.all ? mineFirst : mineFirst.slice(0, 5);
    h += `<div class="sec"><span class="k">THE CALLS</span><span class="k">${open.length ? open.length + " OPEN" : all.length + " TODAY"}</span></div>` + shown.map(callCard).join("");
    if (all.length > 5) h += `<button class="btn wide" data-lall style="margin-top:12px">${LIVE.all ? "SHOW FEWER" : `SHOW ALL ${all.length} CALLS`}</button>`;
  }
  if (open.length > 1) h += liveBuilder();
  const flow = playing.filter(p => tideOf(p.fixture_id));
  if (flow.length) h += `<div class="sec"><span class="k">THE TIDE</span><span class="k">${flow.length}</span></div>` + flow.map(p =>
    `<button class="row press tiderow" data-match="${p.fixture_id}"><div class="when"><b class="num">${esc(p.score || "0-0")}</b><small>${esc(minute(p) || "LIVE")}</small></div><div style="min-width:0;flex:1">${tideBar(tideOf(p.fixture_id), p.home_logo, p.away_logo)}<div class="teams sm">${vs(p.home, p.away, p.home_logo, p.away_logo)}</div></div></button>`).join("");
  const mine = playing.filter(holds), rest = playing.filter(p => !holds(p));
  if (mine.length) h += `<div class="sec"><span class="k">YOUR MATCHES</span><span class="k">${mine.length}</span></div>` + mine.map(row).join("");
  if (rest.length) h += `<button class="more wide" data-lboard>${LIVE.board ? "HIDE" : "SHOW"} ${mine.length ? "OTHER " : ""}BOARD MATCHES PLAYING (${rest.length})</button>` + (LIVE.board ? rest.map(row).join("") : "");
  if (FEED.length) h += `<div class="sec"><span class="k">JUST NOW</span></div><div class="feed">${FEED.slice(0, 5).map(f => `<div class="ev"><b class="${f.cls ? "c-" + f.cls : ""}">${esc(f.head)}</b><span>${esc(f.line)}</span><small>${hhmm(f.at)}</small></div>`).join("")}</div>`;
  $("#s-live").innerHTML = h;
}
function liveBuilder() {
  const o = lbuilt?.options?.at(-1);
  return `<div class="card" style="margin-top:12px"><div class="k">MAKE ONE SLIP FROM THE OPEN CALLS</div>
    <div class="chips" style="margin-top:12px">${[1.5, 2, 3, 5].map(v => `<button data-lbuild="${v}" class="${lbuilt && parseFloat(lwant) === v ? "on" : ""}">${odd(v)}</button>`).join("")}</div>
    ${lbuilt?.say ? `<div class="bubble"><span class="who">THE MACHINE</span>${esc(lbuilt.say)}</div>` : ""}
    ${o ? o.legs.map(c => `<div class="leg"><div><div class="what">${esc(c.o.label)}</div><div class="who">${vs(c.c.home, c.c.away, c.c.home_logo, c.c.away_logo)} · ${esc(c.c.at)}</div></div>
      <div class="r"><b>${odd(c.odds)}</b></div></div>`).join("") + `<div class="total"><span class="k">${n(o.legs.length, "PICK")}</span><span class="o num" style="font-size:28px">${odd(o.tot)}</span></div>
      <div class="acts"><button class="btn go" data-lbuild="lock">LOCK IT</button></div>` : ""}</div>`;
}

async function pushOn() {
  try {
    if (await Notification.requestPermission() !== "granted") return renderLive();
    const reg = await navigator.serviceWorker.ready, {key} = await (await fetch("api/push")).json();
    const raw = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
    const sub = (await reg.pushManager.getSubscription()) || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: raw});
    const r = await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId())})});
    if ((await r.json()).ok) { store.set("bb-push", "1"); track("push_on"); toast("Alerts are on"); }
  } catch {}
  renderLive();
}
async function repush() {
  try {
    const day = new Date().toISOString().slice(0, 10);
    if (store.get("bb-push") !== "1" || store.get("bb-repush") === day || Notification.permission !== "granted") return;
    const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription(); if (!sub) return store.set("bb-push", "0");
    const r = await fetch("api/push", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({endpoint: sub.endpoint, id: String(devId())})});
    if ((await r.json()).ok) store.set("bb-repush", day);
  } catch {}
}
function alertNew() {
  const key = "bb-ht-" + boardDate(), had = new Set(JSON.parse(store.get(key) || "null") || []), first = store.get(key) === null;
  const id = c => c.fixture_id + "@" + c.at, fresh = htOpen().filter(c => !had.has(id(c)));
  if (!fresh.length) return;
  fresh.forEach(c => had.add(id(c))); store.set(key, JSON.stringify([...had]));
  if (first && !alertNew.seen) { alertNew.seen = true; return; }
  try { navigator.vibrate?.([30, 60, 30]); } catch {}
  if (!("Notification" in window) || Notification.permission !== "granted" || store.get("bb-push") === "1") return;
  for (const c of fresh.slice(0, 3)) {
    const body = `${c.options[0].label} · ${odd(c.options[0].odds)}. Play it. ${c.read}`, title = `${c.at === "HT" ? "Half time" : c.at}: ${c.home} ${c.ht} ${c.away}`;
    navigator.serviceWorker?.ready.then(r => r.showNotification(title, {body, tag: "ht-" + c.fixture_id + "-" + c.at, icon: "icons/icon-192.png", data: {url: "#live"}})).catch(() => {});
  }
}

// ------------------------------------------------------------ SLIP: ask THE MACHINE for one, in plain words
const pulseOf = k => T?.pulse?.legs?.[k] || 0;
function lockedCard(x, i) {
  const legs = x.legs.map(nowLeg), g = group(legs, null);
  return `<div class="ticket ${g.cls && g.cls !== "in" ? "b-" + g.cls : ""}"><div class="hd"><div><div class="k">SLIP ${i + 1} · LOCKED ${hhmm(x.at)}</div><div class="o num">${odd(tot(legs))}</div></div>${pillG(g)}</div>
    <div class="segs">${legs.map(l => `<i class="${how(l) || (st(l) === "in" ? "in" : "")}"></i>`).join("")}</div>
    ${legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)}</div></div>
      <div class="r"><b>${odd(l.odds)}</b><small>${when(l)}</small></div></div>`).join("")}
    <div class="acts"><button class="btn" data-lshare="${x.id}">${SHARE_WORD} THIS SLIP</button></div></div>`;
}
function armed(btn) {
  if (btn.dataset.arm === "1") return true;
  btn.dataset.arm = "1"; const was = btn.textContent; btn.textContent = "TAP AGAIN TO LOCK";
  setTimeout(() => { if (btn.isConnected) { btn.dataset.arm = ""; btn.textContent = was; } }, 3000);
  return false;
}
function reply() {
  if (!built) return `<div class="bubble"><span class="who">THE MACHINE</span>${esc(NAME() ? NAME() + ", say" : "Say")} how many fixtures and what it should pay. One slip from the matches left today, every pick at a real bookmaker price of 1.30 or more.</div>`;
  const o = built.options?.[0], hot = o ? o.legs.filter(c => pulseOf(c.key) > 0).length : 0;
  const bits = [built.say, o ? `${n(o.legs.length, "fixture")} at ${odd(o.tot)}, the likeliest slip that pays that.` : "", hot ? `${n(hot, "pick")} on it ${hot === 1 ? "is" : "are"} on other people's slips today.` : ""].filter(Boolean);
  return `<div class="bubble"><span class="who">THE MACHINE</span>${bits.map(esc).join(" ")}</div>`;
}
// "10 fixtures, 100 odds": how many fixtures (or ANY) and the total odds; the last ask on this phone comes back
const ASKS = [[10, 100], [3, 10], [5, 1.5], [0, 5], [2, 3]];
function buildBox() {
  const o = built?.options?.[0];
  return `<div class="card asker"><div class="k">ASK FOR A SLIP</div>
    <div class="q">How many fixtures, and what should it pay?</div>
    <div class="inrow"><div class="stepper" style="flex:0 0 150px"><button data-fxn="-1" aria-label="Fewer fixtures">−</button><input id="fxn" inputmode="numeric" value="${wantN || "ANY"}" aria-label="Fixtures" readonly><button data-fxn="1" aria-label="More fixtures">+</button></div>
      <input class="field" id="tgt" inputmode="decimal" placeholder="odds" value="${esc(wanted)}" aria-label="Total odds"><button class="btn go" data-build="go">BUILD</button></div>
    <div class="chips">${ASKS.map(([k, v]) => `<button data-build="${k}|${v}" class="${built && wantN === k && parseFloat(wanted) === v ? "on" : ""}">${k ? k + " FIXTURES · " : ""}${odd(v)} ODDS</button>`).join("")}</div>
    ${reply()}
    ${o ? o.legs.map(c => `<div class="leg"><div><div class="what">${esc(said(c.leg))}</div>${bkTag(c.leg)}<div class="who">${vs(c.leg.home, c.leg.away, c.leg.home_logo, c.leg.away_logo)} · ${hhmm(c.leg.kickoff)}${pulseOf(c.key) ? ` · on ${n(pulseOf(c.key), "slip")}` : ""}</div></div>
      <div class="r"><b>${odd(c.odds)}</b></div></div>`).join("")
      + `<div class="total"><span class="k">${n(o.legs.length, "PICK")}</span><span class="o num" style="font-size:30px">${odd(o.tot)}</span></div>
      <div class="acts"><button class="btn" data-build="use">EDIT</button><button class="btn go" data-build="lock">LOCK IT</button></div>` : ""}</div>`;
}
function runBuild(v) {
  const ask = readAsk(v);                        // "3 fixtures 10 odds" typed in the odds box works too
  if (ask.n) wantN = ask.n;
  wanted = Number.isFinite(ask.target) ? String(ask.target) : String(v).trim(); store.set("bb-target", wanted); store.set("bb-n", wantN);
  built = slipFor(parseFloat(wanted), allPicks(), Date.now(), wantN); track("slip_build", `${wantN}|${wanted}`); renderSlip();
}
function renderSlip() {
  keepResults();
  const legs = slip().map(k => [k, findLeg(k)]).filter(x => x[1]), L = todayLocks(), past = locks().length - L.length;
  let h = `<button class="back" data-back>‹ BACK</button><h2 class="title">My slip</h2>`;
  if (legs.length) {
    const ls = legs.map(x => x[1]), g = group(ls, null);
    h += `<div class="ticket"><div class="hd"><div><div class="k">IN PROGRESS · ${n(legs.length, "PICK")}</div><div class="o num">${odd(tot(ls))}</div></div>${pillG(g)}</div>
      ${legs.map(([k, l]) => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)} · ${when(l)}</div></div>
        <div class="r" style="flex-direction:row;align-items:center;gap:8px"><span style="display:flex;flex-direction:column;align-items:flex-end;gap:4px"><b>${odd(l.odds)}</b></span><button class="add in" data-add="${esc(k)}" aria-label="Remove ${esc(said(l))}">×</button></div></div>`).join("")}
      <div class="acts"><button class="btn" data-slip="clear">CLEAR</button><button class="btn" data-slip="share">${SHARE_WORD}</button><button class="btn go" data-slip="lock">LOCK IT</button></div></div>`;
  }
  h += buildBox();
  if (L.length) h += `<div class="sec"><span class="k">LOCKED TODAY</span><span class="k">${L.length}</span></div>` + L.map(lockedCard).join("");
  if (!legs.length && !L.length) h += `<p class="note">Or tap + on any pick to start a slip by hand.</p>`;
  if (T?.pulse?.slips) h += `<p class="note">${n(T.pulse.slips, "slip")} locked across Blackbox today.</p>`;
  h += `<button class="btn wide" data-go="history" style="margin-top:16px">MY HISTORY${past ? ` · ${n(past, "SLIP")}` : ""}</button>`;
  $("#s-slip").innerHTML = h;
  slipBadge(legs, L);
}
// the slip rides above the tabs once it holds a pick (or a slip is locked today)
function slipBadge(legs, L) {
  const c = $("#slipchip"), k = legs.length || L.length;
  c.classList.toggle("on", !!k); $("#slipn").textContent = legs.length ? odd(tot(legs.map(x => x[1]))) : k ? n(L.length, "LOCKED") : "";
}
// a locked slip goes to the database too (anonymous): a short code to share, and the day's pulse
async function remember(keys, locked) {
  try {
    const legs = keys.map(findLeg).filter(Boolean);
    const r = await fetch("api/slip", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id: String(devId()), day: boardDate(), keys, locked, total: tot(legs)})}).then(x => x.json());
    return r?.code || null;
  } catch { return null; }
}
function lockNow(entries, how_) {
  lockSlip(entries); track("slip_lock", how_);
  const x = locks().at(-1); toast("Locked. It's followed live from now.");
  remember(x.legs.map(l => l.key), true).then(code => { if (!code) return; const a = locks(); const y = a.find(z => z.id === x.id); if (y) { y.code = code; saveLocks(a); } });
}
async function shareKeys(text, keys, date, code) {
  code = code || (date === boardDate() ? await remember(keys, false) : null);
  share(text, code ? SITE() + "#c=" + code : slipLink(keys, date));
}
function renderHistory() {
  const past = locks().filter(x => x.date !== boardDate()).sort((a, b) => b.at - a.at);
  const done = past.filter(x => x.legs.every(l => l.result)), won = done.filter(x => group(x.legs, null).cls === "win").length, lost = done.filter(x => group(x.legs, null).cls === "lose").length;
  let h = `<button class="back" data-back>‹ BACK</button><h2 class="title">My history</h2>`;
  if (!past.length) { $("#s-history").innerHTML = h + `<p class="empty">Slips you lock show up here the day after.</p>`; return; }
  h += `<div class="facts" style="grid-template-columns:1fr 1fr 1fr"><div class="fact"><span class="k">SLIPS</span><b>${past.length}</b></div><div class="fact"><span class="k">LANDED</span><b class="c-win">${won}</b></div><div class="fact"><span class="k">FELL</span><b class="c-lose">${lost}</b></div></div>`;
  for (const d of [...new Set(past.map(x => x.date))]) {
    h += `<div class="sec"><span class="k">${esc(fmt(d + "T12:00:00Z", {weekday: "short", day: "numeric", month: "short"}).toUpperCase())}</span></div>` +
      past.filter(x => x.date === d).map(x => { const g = group(x.legs, null), open = x.legs.some(l => !l.result);
        return `<details class="ticket ${!open && g.cls ? "b-" + g.cls : ""}"><summary style="display:flex;justify-content:space-between;align-items:center"><span class="k">${n(x.legs.length, "PICK")} · ${hhmm(x.at)}</span>
          <span style="display:flex;gap:10px;align-items:center"><b class="num">${odd(tot(x.legs))}</b><span class="pill ${!open && g.cls ? "p-" + g.cls : ""}">${open ? "NO RESULT YET" : g.word}</span></span></summary>
          ${x.legs.map(l => `<div class="leg"><div><div class="what ${l.result ? "c-" + (l.result === "push" ? "void" : l.result) : ""}">${esc(said(l))}</div><div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)}${l.score ? " · " + esc(l.score) : ""}</div></div>
            <div class="r"><b>${odd(l.odds)}</b><small>${l.result ? WORD[l.result === "push" ? "void" : l.result] : ""}</small></div></div>`).join("")}</details>`; }).join("");
  }
  $("#s-history").innerHTML = h + `<p class="note">Kept on this phone only, for 60 days.</p>`;
}

// ------------------------------------------------------------ YOU
const HOW = [
  ["THE BOARD", "Every night THE MACHINE tells each match's story from 30 seasons of memory (clubs, cups, nations, players and managers), plays it out minute by minute thousands of times over every market, and calls only what the story says and the price hasn't seen. No favourites. One answer and one scoreline a match."],
  ["THE PICK", "One pick, one price: a real bookmaker's price, 1.30 or more. Nigerian books first (SportyBet, then BetKing), then the European ones ESPN carries. Only when no bookmaker prices it does THE MACHINE show its own price, and it says so."],
  ["LEARNING", "Each morning it puts every story next to what happened and moves the weight of each signal for that kind of match. Nothing is graded; it just reads better."],
  ["TICKETS", "<b>THE ONE</b> is the single pick it trusts most. <b>THE NUMBER</b> is a ready-made ticket between 6 and 10."],
  ["LIVE", "While matches are played it reads where each one is heading: shots, pressure, corners, cards, the score and the clock. When it sees the game turning, it calls it and your phone gets an alert, any minute."],
  ["SLIPS", "Say how many fixtures and what it should pay: \"10 fixtures 100 odds\", \"3 fixtures 10 odds\". It builds the likeliest slip that pays that, or says plainly why it can't."],
  ["PLAN", "Type what you have, your target and the odds per step. THE MACHINE builds the route, says how many days it takes, and shows today's step."],
  ["FINCH", "Ask it a match's odds, or for a slip. It builds only from prices its statistics show are wrong by more than they cost, sizes them carefully, and keeps its record in the open."],
  ["PRIVACY", "No account, no sign-up. Your name, slips and history stay on this phone. Blackbox counts visits with a random number, never who you are."]];
// ------------------------------------------------------------ light or dark (17 Dec 2026): system by default
const theme = () => ["light", "dark"].includes(store.get("bb-theme")) ? store.get("bb-theme") : "system";
const sysLight = window.matchMedia ? matchMedia("(prefers-color-scheme: light)") : null;
function applyTheme() {
  const t = theme(), light = t === "light" || (t === "system" && !!sysLight?.matches);
  document.documentElement.dataset.theme = light ? "light" : "dark";
  $('meta[name="theme-color"]').content = light ? "#f3f3f0" : "#000000";
}
function setTheme(t) { store.set("bb-theme", t); applyTheme(); track("theme", t); if (screen === "me") renderMe(); }
sysLight?.addEventListener?.("change", () => theme() === "system" && applyTheme());
// THE MIND and the people using Blackbox (17 Dec 2026, Michael: back in the app). Counts only, from /api/mind.
let MIND = null, mindAt = 0;
async function loadMind() {
  if (Date.now() - mindAt < 60e3) return; mindAt = Date.now();
  const m = await get("api/mind"); if (m?.agents) { MIND = m; if (screen === "me") renderMe(); }
}
const DOT = {ok: "c-win", watch: "c-in", fault: "c-lose"};
function mindHtml() {
  if (!MIND) return `<div class="sec"><span class="k">THE MIND</span></div><div class="sk"></div>`;
  const P = MIND.people, R = P?.live_record;
  let h = "";
  if (P) h += `<div class="sec"><span class="k">PEOPLE USING BLACKBOX</span></div>
    <div><div class="stats">${[["today", P.today], ["this week", P.week], ["this month", P.month], ["phones ever", P.all],
      ["with the app", P.installed], ["alerts on", P.alerts_on], ["slips locked today", P.slips_today], ["slips this week", P.slips_week]]
      .map(([t, v]) => `<div><b class="num">${Number(v) || 0}</b><span>${t}</span></div>`).join("")}</div>
      ${R && R.landed + R.fell ? `<p class="dim" style="font-size:13px;margin:12px 0 0">LIVE calls this month: ${R.landed} landed, ${R.fell} fell.</p>` : ""}</div>`;
  const C = MIND.crew || {}, ago = t => { const m = Math.round((Date.now() - t) / 60e3); return m < 1 ? "now" : m < 60 ? m + "m" : Math.round(m / 60) + "h"; };
  h += `<div class="sec"><span class="k">THE MIND · ALWAYS ON</span><span class="k">${MIND.lexicon ? `${(MIND.lexicon.words || 0) + (MIND.lexicon.team || 0) + (MIND.lexicon.league || 0)} WORDS KNOWN` : ""}</span></div>
    <div class="crew">${MIND.agents.map(a => { const c = C[a.key] || {}, mem = c.memory || [];
      return `<div class="agent">
        <div class="row1"><b>${esc(a.name)}</b><span class="dotk ${DOT[a.state] || ""}"></span></div>
        <div class="dim" style="font-size:12px">${esc(a.role)}</div>
        ${mem.slice(0, 2).map(m => `<p class="mem"><span class="k">${ago(m.at)}</span> ${esc(m.text)}</p>`).join("") || (a.now ? `<p class="mem">${esc(a.now)}</p>` : "")}
      </div>`; }).join("")}</div>`;
  return h;
}
// ------------------------------------------------------------ CORE: every phone is an admin (18 Dec 2026)
// The Machine, open: how it teaches itself (app/brain.json, written each night by machine/showcase.py), what it
// did tonight, the five agents and the people using it (/api/mind, counts only), and this phone's own controls.
// SKINS (21 Dec 2026, Admin: "inspired by film and TV technology"): each phone starts on its own, CORE changes it
const SKINS = {machine: ["MACHINE", "Black and yellow, the Machine's own eye", "#ffd400"], grid: ["GRID", "Cyan light on the dark of the grid", "#2ee6ff"],
  mother: ["MOTHER", "Green phosphor, an old ship's computer", "#7dff9a"], jarvis: ["JARVIS", "Blue glass and amber, a suit's heads-up display", "#ff9d2e"]};
const skin = () => document.documentElement.dataset.skin in SKINS ? document.documentElement.dataset.skin : "machine";
function setSkin(k) { if (!(k in SKINS)) return; store.set("bb-skin", k); document.documentElement.dataset.skin = k; track("skin", k); render(); }
function renderMe() {
  loadMind();
  const pushOnNow = store.get("bb-push") === "1" && "Notification" in window && Notification.permission === "granted";
  $("#s-me").innerHTML = `<h2 class="title">Core</h2><p class="sub">Every phone is an admin. This is the Machine, open.</p>
    ${mindHtml()}
    <div class="sec"><span class="k">YOUR BOX</span></div>
    <div class="menu">
      <button class="item" data-name><span>Your name</span><span>${esc(NAME() || "SET")}</span></button>
      <button class="item" ${pushOnNow ? "" : "data-notify"}><span>Live call alerts</span><span>${pushOnNow ? "ON" : "TURN ON"}</span></button>
      <button class="item" data-go="slip"><span>My slip</span><span>›</span></button>
      <button class="item" data-go="history"><span>My history</span><span>${n(locks().filter(x => x.date !== boardDate()).length, "SLIP")}</span></button>
      ${!NATIVE && !standalone() && (isAndroid() || isIOS()) ? `<button class="item" data-inst="${isAndroid() ? "apk" : "ios"}"><span>${isAndroid() ? "Get the app" : "Add to Home Screen"}</span><span>›</span></button>` : ""}
      <button class="item" data-copylink><span>Share Blackbox</span><span>›</span></button></div>
    <div class="sec"><span class="k">LOOK</span></div>
    <div class="skins">${Object.entries(SKINS).map(([k, [nm, say, c]]) => `<button data-skinset="${k}" class="${skin() === k ? "on" : ""}"><b><i style="background:${c}"></i>${nm}</b><span>${say}</span></button>`).join("")}</div>
    <div class="seg" style="margin-top:8px">${[["system", "SYSTEM"], ["light", "LIGHT"], ["dark", "DARK"]].map(([k, t]) => `<button data-theme-set="${k}" class="${theme() === k ? "on" : ""}">${t}</button>`).join("")}</div>
    <div class="sec"><span class="k">HOW IT WORKS</span></div>
    <div class="about">${HOW.map(([t, p]) => `<h3>${t}</h3><p>${p}</p>`).join("")}</div>
    <div class="care">Bet only what you can lose. Picks are reads, never promises. Football always has surprises.</div>`;
}

// ------------------------------------------------------------ sheets: tickets, friends' slips, install steps
function openSheet(html) {
  closeSheet(true);
  const el = document.createElement("div"); el.className = "sheet"; el.id = "sheet";
  el.innerHTML = `<div class="body" role="dialog" aria-modal="true"><div class="grab"></div>${html}</div>`;
  document.body.appendChild(el); document.body.style.overflow = "hidden";
  requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("on")));
  history.pushState({screen, sheet: 1}, "");
}
function closeSheet(quick) {
  const el = $("#sheet"); if (!el) return;
  document.body.style.overflow = "";
  if (quick) return el.remove();
  el.classList.remove("on"); setTimeout(() => el.remove(), 260);
}
const shead = t => `<div class="shead"><span class="k">${t}</span><button class="close" data-close aria-label="Close">×</button></div>`;
function ticketView(k) {
  const t = today()[k], meta = T?.tickets?.[k] || {name: k};
  if (!t?.legs?.length) return shead(esc(meta.name)) + `<p class="empty">${esc(t?.note || "Not enough matches for this ticket today.")}</p>`;
  const g = group(t.legs, t.result);
  return shead(esc(meta.name)) + `<div class="hd" style="display:flex;justify-content:space-between;align-items:flex-start"><div><div class="o num" style="font:750 40px/1 var(--sans)">${odd(t.odds)}</div><div class="say" style="margin-top:8px">${esc(meta.line || "")}</div></div>${pillG(g)}</div>
    <div class="segs">${t.legs.map(l => `<i class="${how(l) || (st(l) === "in" ? "in" : "")}"></i>`).join("")}</div>
    ${t.legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)}</div></div>
      <div class="r"><b>${odd(l.odds)}</b><small>${when(l)}</small></div></div>`).join("")}
    <div class="acts">${navigator.share ? `<button class="btn" data-tcopy="${k}">COPY</button>` : ""}<button class="btn go" data-tshare="${k}">${SHARE_WORD}</button></div>`;
}
function friendView() {
  const legs = friend.keys.map(findLeg).filter(Boolean), gone = friend.keys.length - legs.length;
  let h = shead("A SLIP SENT TO YOU");
  if (!legs.length) return h + `<p class="empty">${friend.date && friend.date !== boardDate() ? `This slip was for ${esc(fmt(friend.date + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}))}, and its matches aren't on today's board.` : "This slip's picks aren't on today's board any more."}</p>`;
  const g = group(legs, null);
  h += `<div class="total"><div class="o num">${odd(tot(legs))}</div>${pillG(g)}</div>` + legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}
      <div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)} · ${when(l)}</div></div><div class="r"><b>${odd(l.odds)}</b></div></div>`).join("");
  if (gone) h += `<p class="note">${n(gone, "pick")} from it ${gone === 1 ? "isn't" : "aren't"} on today's board any more.</p>`;
  return h + `<div class="acts"><button class="btn" data-friend="add">ADD TO MY SLIP</button><button class="btn go" data-friend="lock">LOCK IT</button></div>`;
}
const isIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const isAndroid = () => /android/i.test(navigator.userAgent);
const standalone = () => !!(navigator.standalone || window.matchMedia?.("(display-mode: standalone)").matches);
function installCard() {
  if (NATIVE || standalone() || Date.now() - Number(store.get("bb-inst-no") || 0) < 7 * 864e5 || !(isAndroid() || isIOS())) return "";
  return `<div class="card" style="margin-bottom:14px"><b>${isAndroid() ? "Get the Blackbox app" : "Put Blackbox on your Home Screen"}</b>
    <p class="dim" style="font-size:13.5px;margin-top:4px">Opens in a tap, and tells you when a live call comes.</p>
    <div class="acts"><button class="btn" data-inst="no">NOT NOW</button>${isAndroid() ? `<a class="btn go" href="get-app" data-inst="apk">DOWNLOAD</a>` : `<button class="btn go" data-inst="ios">SHOW ME HOW</button>`}</div></div>`;
}
const iosSteps = () => shead("ON IPHONE") + `<div class="about"><ol><li>Open this page in <b>Safari</b>.</li><li>Tap <b>Share</b>, the square with an arrow.</li>
  <li>Tap <b>Add to Home Screen</b>, then <b>Add</b>.</li><li>Open Blackbox from your Home Screen and turn on <b>Live call alerts</b>.</li></ol></div>`;

// ------------------------------------------------------------ drawing and moving
function render() {
  const live = allPicks().some(p => st(p) === "in"), open = htOpen().length, dot = $("#livedot");
  dot.classList.toggle("on", live || open > 0); dot.querySelector("span").textContent = open ? `${open} CALL${open > 1 ? "S" : ""}` : "LIVE";
  const lb = $("#tabs [data-go=live]"); lb.querySelector(".badge")?.remove();
  if (open) lb.insertAdjacentHTML("beforeend", `<span class="badge">${open}</span>`);
  keepResults(); planTick(); planBuild();
  if (screen === "today") renderToday();
  if (screen === "picks") renderPicks();
  if (screen === "live") renderLive();
  if (screen === "plan" && !($("#s-plan").contains(document.activeElement) && document.activeElement.tagName === "INPUT")) renderPlan();
  if (!$("#s-slip").contains(document.activeElement) || document.activeElement.tagName !== "INPUT") renderSlip();
  if (screen === "history") renderHistory();
  if (screen === "me") renderMe();
  if (screen === "finch" && document.activeElement?.id !== "fask") renderFinch();
  if (screen === "match") { const y = window.scrollY; renderMatch(); window.scrollTo(0, y); }
}
// moving between screens: a view transition (direction-aware) where the phone has one, a quiet rise where it
// doesn't; the contents arrive in order once, not on every refresh
const TABS = ["today", "picks", "live", "plan", "finch", "me"];
const tabOf = t => t === "history" || t === "slip" ? "plan" : t === "match" ? "picks" : t;
function lit(t) {
  const i = TABS.indexOf(tabOf(t)), l = $("#tabs .lit"); if (!l) return;
  l.style.opacity = i < 0 ? 0 : 1; if (i >= 0) l.style.transform = `translateX(${i * 100}%)`;
}
function go(t, back) {
  if (t === screen && t !== "match") { window.scrollTo({top: 0, behavior: "smooth"}); return; }
  if (!back) history.pushState({screen: t, openId, fxOpen}, "");
  const fwd = !back && TABS.indexOf(tabOf(t)) >= TABS.indexOf(tabOf(screen));
  document.documentElement.dataset.dir = fwd ? "fwd" : "back";
  const swap = () => {
    screen = t; track("tab", t);
    $$(".screen").forEach(x => { x.classList.toggle("on", x.id === "s-" + t); x.classList.toggle("enter", false); });
    $$("#tabs [data-go]").forEach(x => x.classList.toggle("on", x.dataset.go === tabOf(t)));
    lit(t); document.body.dataset.screen = t;
    if (t === "history") settlePast();
    render();
    window.scrollTo(0, 0);
    const el = $("#s-" + t); el.classList.add("enter"); setTimeout(() => el.classList.toggle("enter", false), 800);
  };
  if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches && !document.hidden) document.startViewTransition(swap);
  else swap();
}
function openMatch(fid) { openId = fid; fxOpen = null; track("match", String(fid)); go("match"); }
function openFx(id) { openId = null; fxOpen = id; track("fixture", String(id)); go("match"); }
window.addEventListener("popstate", e => {
  if ($("#sheet")) { closeSheet(); if (e.state?.sheet) return; }
  const s = e.state || {screen: "today"};
  openId = s.openId ?? openId; fxOpen = s.fxOpen ?? fxOpen;
  go(s.screen || "today", true);
});

function clip(text) {
  const old = () => { try { const a = document.createElement("textarea"); a.value = text; a.setAttribute("readonly", ""); a.style.cssText = "position:fixed;opacity:0";
    document.body.appendChild(a); a.select(); const ok = document.execCommand("copy"); a.remove(); return ok; } catch { return false; } };
  try {
    if (NATIVE?.copy) { NATIVE.copy(text); return Promise.resolve(true); }
    if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text).then(() => true, () => old());
  } catch {}
  return Promise.resolve(old());
}
const copy = text => clip(text).then(ok => toast(ok ? "Copied" : "Couldn't copy. Try again."));
function toast(msg) {
  let el = $("#toast"); if (!el) { el = document.createElement("div"); el.id = "toast"; el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
  el.textContent = msg; el.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("on"), 1800);
}
function share(text, url = SITE()) {
  track("share");
  if (navigator.share) { navigator.share({title: "BLACKBOX", text, url}).catch(() => {}); return; }
  copy(text + "\n" + url);
}
const ticketText = k => { const t = today()[k]; return `${T.tickets[k].name} ${odd(t.odds)}\n` + t.legs.map(copyLine).join("\n"); };

document.addEventListener("click", e => {
  const t = e.target, on = s => t.closest(s);
  let el;
  if ((el = on("[data-add]"))) { buzz(); const s = slip(), k = el.dataset.add, i = s.indexOf(k); i >= 0 ? s.splice(i, 1) : (s.push(k), track("slip_add")); saveSlip(s); render(); return; }
  if (on("[data-close]") || t.id === "sheet") { history.state?.sheet ? history.back() : closeSheet(); return; }
  if ((el = on("[data-match]"))) { buzz(); openMatch(el.dataset.match); return; }
  if ((el = on("[data-fx]"))) { buzz(); const f = fxAll().find(x => x.id === el.dataset.fx); f && fxBoard(f) ? openMatch(fxBoard(f).fixture_id) : openFx(el.dataset.fx); return; }
  if ((el = on("[data-ticket]"))) { buzz(); track("tab", "ticket_" + el.dataset.ticket); openSheet(ticketView(el.dataset.ticket)); return; }
  if ((el = on("[data-tcopy]"))) { copy(ticketText(el.dataset.tcopy)); return; }
  if ((el = on("[data-tshare]"))) { const k = el.dataset.tshare; share(ticketText(k), slipLink(today()[k].legs.map(l => legKey(l.fixture_id, l.id)))); return; }
  if (on("[data-back]")) { buzz(); history.length > 1 ? history.back() : go("today"); return; }
  if ((el = on("[data-go]"))) { buzz(); go(el.dataset.go); return; }
  if (on("[data-name]")) { askName(); return; }
  if ((el = on("[data-side]"))) { buzz(); side = el.dataset.side; renderPicks(); return; }
  if ((el = on("[data-f]"))) { buzz(); filter = el.dataset.f; renderPicks(); return; }
  if (on("[data-notify]")) { buzz(); pushOn(); return; }
  if (on("[data-lall]")) { buzz(); LIVE.all = !LIVE.all; renderLive(); return; }
  if (on("[data-lboard]")) { buzz(); LIVE.board = !LIVE.board; renderLive(); return; }
  if (on("[data-copylink]")) { share("BLACKBOX: tonight's football, read by THE MACHINE."); return; }
  if ((el = on("[data-lbuild]"))) { buzz(); const a = el.dataset.lbuild;
    if (a === "lock") { const o = lbuilt?.options?.at(-1); if (o && armed(el)) { lockNow(o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]), "live"); lbuilt = null; go("slip"); } }
    else { lwant = String(a).trim(); store.set("bb-ltarget", lwant); lbuilt = liveSlip(parseFloat(lwant)); renderLive(); }
    return; }
  if ((el = on("[data-build]"))) { buzz(); const a = el.dataset.build;
    if (a === "go") runBuild($("#tgt")?.value || "");
    else if (a === "use") { const o = built?.options?.[0]; if (o) { saveSlip(o.legs.map(c => c.key)); built = null; render(); window.scrollTo(0, 0); } }
    else if (a === "lock") { const o = built?.options?.[0]; if (o && armed(el)) { lockNow(o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]), "built"); built = null; render(); window.scrollTo(0, 0); } }
    else { const [k, v] = a.split("|"); if (v) { wantN = Number(k); runBuild(v); } else runBuild(a); }
    return; }
  if ((el = on("[data-slip]"))) { buzz(); const a = el.dataset.slip;
    if (a === "clear") { saveSlip([]); render(); }
    else if (a === "lock") { if (armed(el)) { lockNow(slip().map(k => [k, findLeg(k)]).filter(x => x[1]), "hand"); saveSlip([]); render(); window.scrollTo(0, 0); } }
    else { const legs = slip().map(findLeg).filter(Boolean); shareKeys(`MY SLIP ${odd(tot(legs))}\n` + legs.map(copyLine).join("\n"), slip(), boardDate()); }
    return; }
  if ((el = on("[data-lshare]"))) { const x = locks().find(y => y.id === el.dataset.lshare); if (x) shareKeys(slipText(x.legs), x.legs.map(l => l.key), x.date, x.code); return; }
  if ((el = on("[data-theme-set]"))) { buzz(); setTheme(el.dataset.themeSet); return; }
  if ((el = on("[data-theme-flip]"))) { buzz(); setTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light"); return; }
  if ((el = on("[data-plan]"))) { buzz(); planAct(el.dataset.plan, el); return; }
  if ((el = on("[data-finch]"))) { buzz(); finchAct(el.dataset.finch); return; }
  if ((el = on("[data-fq]"))) { buzz(); finchAct("go", el.dataset.fq); return; }
  if ((el = on("[data-skinset]"))) { buzz(); setSkin(el.dataset.skinset); return; }
  if ((el = on("[data-fxn]"))) { buzz(); wantN = Math.min(20, Math.max(0, wantN + Number(el.dataset.fxn))); store.set("bb-n", wantN); $("#fxn").value = wantN || "ANY"; return; }
  if ((el = on("[data-day]"))) { buzz(); loadDay(el.dataset.day); return; }
  if ((el = on("[data-inst]"))) { buzz(); const a = el.dataset.inst; track("install", a);
    if (a === "no") { store.set("bb-inst-no", Date.now()); renderToday(); }
    else if (a === "ios") openSheet(iosSteps());
    else if (a === "apk" && el.tagName !== "A") location.href = "get-app";
    return; }
  if ((el = on("[data-friend]"))) { buzz(); const a = el.dataset.friend, ks = (friend?.keys || []).filter(k => findLeg(k));
    if (a === "add") { saveSlip([...new Set([...slip(), ...ks])]); friend = null; closeSheet(); go("slip"); }
    else if (a === "lock" && armed(el)) { lockNow(ks.map(k => [k, findLeg(k)]), "friend"); friend = null; closeSheet(); go("slip"); }
    return; }
});
document.addEventListener("input", e => planType(e.target));
document.addEventListener("change", e => { if (e.target.id === "dpick" && e.target.value) loadDay(e.target.value); });
document.addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.id === "tgt") runBuild(e.target.value);
  if (e.key === "Enter" && e.target.id === "fask") finchAct("go");
});

// touch: a ripple where the finger lands; pull down at the top to refresh; swipe sideways between the tabs
document.addEventListener("pointerdown", e => {
  const b = e.target.closest(".btn,.row,.tile,.card.press"); if (!b || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const r = b.getBoundingClientRect(), d = Math.max(r.width, r.height) * 2, i = document.createElement("span");
  i.className = "rip"; i.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`;
  if (getComputedStyle(b).position === "static") b.style.position = "relative";
  b.style.overflow = "hidden"; b.appendChild(i); setTimeout(() => i.remove(), 550);
}, {passive: true});
let tx = null;
document.addEventListener("touchstart", e => { const p = e.touches[0];
  tx = {x: p.clientX, y: p.clientY, top: window.scrollY <= 0, free: !e.target.closest(".chips,.seg,input,#sheet,#hi,.tabs,.radar,.loop,.pace,.stepper")}; }, {passive: true});
document.addEventListener("touchmove", e => {
  if (!tx || NATIVE) return;   // the Android app has its own pull-to-refresh
  const p = e.touches[0], dy = p.clientY - tx.y;
  if (tx.top && tx.free && dy > 0 && Math.abs(p.clientX - tx.x) < 40) {
    let r = $("#ptr"); if (!r) { r = document.createElement("div"); r.id = "ptr"; document.body.appendChild(r); }
    const k = Math.min(dy, 120); r.style.opacity = Math.min(1, k / 90); r.style.transform = `translate(-50%,${k * .45}px) rotate(${k * 3}deg)`; tx.pull = dy;
  }
}, {passive: true});
document.addEventListener("touchend", e => {
  if (!tx) return;
  const p = e.changedTouches[0], dx = p.clientX - tx.x, dy = p.clientY - tx.y, was = tx; tx = null;
  const r = $("#ptr");
  if (r) { if (was.pull > 90) { r.classList.add("spin"); buzz(); fxAt = 0; Promise.all([load(), loadFx()]).finally(() => { r.remove(); toast("Up to date"); }); } else r.remove(); return; }
  if (was.free && Math.abs(dx) > 80 && Math.abs(dy) < 50 && ORDER.includes(screen)) {
    const i = ORDER.indexOf(screen) + (dx < 0 ? 1 : -1); if (i >= 0 && i < ORDER.length) { buzz(); go(ORDER[i]); }
  }
}, {passive: true});

// ------------------------------------------------------------ start
window.show = t => go({picks: "picks", live: "live", tickets: "today", plan: "plan", finch: "finch", slip: "slip", history: "history", about: "me", me: "me", core: "me"}[t] || "today");
history.replaceState({screen: "today"}, "");
if (location.hash.startsWith("#s=")) { friend = readSlipLink(location.hash); history.replaceState({screen: "today"}, "", SITE()); }
else if (/^#c=[A-Za-z0-9]{4,12}$/.test(location.hash)) {
  const c = location.hash.slice(3); history.replaceState({screen: "today"}, "", SITE());
  get("api/slip?c=" + c).then(r => { if (!r?.keys?.length) return toast("That slip link has expired."); friend = {keys: r.keys, date: r.day}; if (T) { friend.shown = true; openSheet(friendView()); } });
}
else if (location.hash.length > 1) show(location.hash.slice(1));
const clock = () => { $("#clock").textContent = fmt(Date.now(), {hour: "2-digit", minute: "2-digit"}); countdown(); };
clock(); setInterval(clock, 1e3);
render(); lit("today"); if (!NAME()) askName();
track("open", NATIVE ? "app" : standalone() ? "home" : "web");
let lastLoad = Date.now();
load(); repush();
setTimeout(() => Mem.ready(), 4000);       // THE MEMORY: downloaded once to this phone, then only what changed
setInterval(() => { const live = allPicks().some(p => st(p) === "in");
  if (!document.hidden && Date.now() - lastLoad >= (live ? 20e3 : 60e3)) { lastLoad = Date.now(); load(); } }, 5e3);
document.addEventListener("visibilitychange", () => { if (!document.hidden) { lastLoad = Date.now(); load(); } });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
navigator.serviceWorker?.addEventListener?.("message", e => { if (e.data?.show) show(e.data.show); });
