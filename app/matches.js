// MATCHES: the board (calls, then leans), every match in every league ESPN carries today, and any day kept
// (tomorrow marked EARLY LOOK). Filters: all, live, to play, done.
'use strict';
const MV = {side: "board", filter: "all"};
const DAYS = {list: null, day: null, b: null};
const keepF = s => MV.filter === "all" || (MV.filter === "live" && s === "in") || (MV.filter === "next" && s === "") || (MV.filter === "done" && ["win", "lose", "void", "post"].includes(s));
ACT.side = v => { MV.side = v; render(); };
ACT.filter = v => { MV.filter = v; render(); };
ACT.day = v => loadDay(v);

function fxCap(f) {
  const p = fxBoard(f), sc = fxScore(f), live = f.state === "in";
  return `<button class="cap ${live ? "live" : p ? how(p) : ""}" data-fx="${esc(f.id)}" style="${p ? "" : "opacity:.78"}">
    ${pair(f.home.name, f.away.name, f.home.logo, f.away.logo)}
    <span class="mid"><span class="line1">${esc(f.home.name)} <span class="dim">v</span> ${esc(f.away.name)}</span><span class="line2">${p ? esc(said(p)) : "Not read today"}</span></span>
    <span class="end">${p ? `<span class="odds">${odd(p.odds)}</span>` : ""}<span class="t ${live ? "sig" : ""}">${sc || hhmm(f.kickoff)}${live ? " · " + esc(f.clock || "LIVE") : f.state === "post" ? " · FT" : ""}</span></span></button>`;
}
async function loadDay(d) {
  DAYS.list = DAYS.list || await get("boards/index.json") || [];
  DAYS.day = d || DAYS.day || DAYS.list.find(x => !x.preview)?.date || T?.today; DAYS.b = null; render();
  DAYS.b = await get(`boards/${DAYS.day}.json`) || {fixtures: []}; render();
}
function dayCap(p) {
  const r = p.result === "push" ? "void" : p.result;
  return `<button class="cap ${r || ""}" data-match="d:${esc(p.fixture_id)}">${pair(p.home, p.away, p.home_logo, p.away_logo)}
    <span class="mid"><span class="line1">${esc(p.home)} <span class="dim">v</span> ${esc(p.away)}</span><span class="line2">${esc(said(p))}</span></span>
    <span class="end"><span class="odds" style="font-size:17px">${odd(p.odds)}</span>${r ? `<span class="st ${r}">${WORD[r]}</span>` : p.final_score ? `<span class="t">${esc(p.final_score)}</span>` : ""}</span></button>`;
}
function daysHtml() {
  if (!DAYS.list) { loadDay(); return scan(4); }
  const L = DAYS.list, d = DAYS.day, i = L.find(x => x.date === d) || {};
  const label = x => x.preview ? "Early look" : x.date === T?.today ? "Today" : fmt(x.date + "T12:00:00Z", {weekday: "short", day: "numeric"});
  let h = `<div class="chips">${L.slice(0, 21).map(x => `<button data-act="day:${x.date}" class="${x.date === d ? "on" : ""}">${esc(label(x))}</button>`).join("")}</div>
    <input class="field" type="date" data-change="day" value="${esc(d || "")}" min="${esc(L.at(-1)?.date || "")}" max="${esc(L[0]?.date || "")}" aria-label="Pick a day" style="margin-top:10px;font-size:16px">`;
  if (!DAYS.b) return h + scan(3);
  const ps = [...(DAYS.b.fixtures || []), ...(DAYS.b.irrelevant || [])];
  h += sec(fmt(d + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}), i.preview ? "early look" : i.picks ? `${i.landed} landed · ${i.fell} fell` : "");
  if (i.preview) h += `<p class="note">Read on the prices out now. Tonight's run reads it again with the team news.</p>`;
  return h + (ps.length ? ps.map(dayCap).join("") : `<p class="empty">No picks that day.</p>`);
}
VIEWS.matches = {render(el) {
  const B = board();
  let h = `<h1>Matches</h1><div class="seg">${[["board", "Board"], ["all", "Every match"], ["days", "Days"]].map(([k, t]) => `<button data-act="side:${k}" class="${MV.side === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  if (MV.side === "days") { el.innerHTML = h + daysHtml(); return; }
  h += `<div class="chips">${[["all", "All"], ["live", "Live"], ["next", "To play"], ["done", "Done"]].map(([k, t]) => `<button data-act="filter:${k}" class="${MV.filter === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  if (MV.side === "all") {
    if (!FX) { el.innerHTML = h + scan(5); return; }
    const ls = FX.leagues.map(l => ({...l, list: l.fixtures.filter(f => keepF(f.state === "pre" ? "" : f.state))})).filter(l => l.list.length);
    h += ls.length ? ls.map((l, i) => `<details ${i < 4 ? "open" : ""}><summary class="sec" style="cursor:pointer;list-style:none"><span class="t">${esc(l.name)}</span><span class="t">${l.list.length}</span></summary>${l.list.map(fxCap).join("")}</details>`).join("")
      : `<p class="empty">${FX.down ? "The match list couldn't load. It tries again in a minute." : "No matches here right now."}</p>`;
  } else {
    if (!T) { el.innerHTML = h + scan(4); return; }
    const calls = B.relevant.filter(p => keepF(st(p))), leans = B.irrelevant.filter(p => keepF(st(p)));
    h += calls.length ? calls.map(pickCap).join("") : `<p class="empty">Nothing here right now.</p>`;
    if (leans.length) h += sec("Leans", leans.length) + leans.map(pickCap).join("");
  }
  el.innerHTML = h;
}};
