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
  const p = fxBoard(f), live = f.state === "in"; if (p) return pickCap(p);
  return matchCard({home: f.home.name, away: f.away.name, hl: f.home.logo, al: f.away.logo, score: fxScore(f), live, over: f.state === "post",
    at: live ? f.clock || "Live" : f.state === "post" ? "FT" : hhmm(f.kickoff)}, `data-fx="${esc(f.id)}"`, live ? "live" : "");
}
async function loadDay(d) {
  DAYS.list = DAYS.list || await get("boards/index.json") || [];
  DAYS.day = d || DAYS.day || DAYS.list.find(x => !x.preview)?.date || T?.today; DAYS.b = null; render();
  const day = DAYS.day, b = await get(`boards/${day}.json`);
  if (day === DAYS.day) { DAYS.b = b || {fixtures: []}; render(); }        // a slower answer for a day no longer shown is dropped
}
function dayCap(p) {
  const r = p.result === "push" ? "void" : p.result || null, sc = p.final_score || "";
  return matchCard({home: p.home, away: p.away, hl: p.home_logo, al: p.away_logo, score: sc, over: !!sc, at: sc ? "FT" : hhmm(p.kickoff)},
    `data-match="d:${esc(p.fixture_id)}"`, "", pickStrip({...p, result: r, state: "", standing: ""}, false));
}
function daysHtml() {
  if (!DAYS.list) { loadDay(); return scan(4); }
  const L = DAYS.list, d = DAYS.day, i = L.find(x => x.date === d) || {};
  const label = x => x.preview ? "Early look" : x.date === T?.today ? "Today" : fmt(x.date + "T12:00:00Z", {weekday: "short", day: "numeric"});
  let h = `<div class="chips">${L.slice(0, 21).map(x => `<button data-act="day:${x.date}" class="${x.date === d ? "on" : ""}">${esc(label(x))}</button>`).join("")}</div>
    <input class="field" type="date" data-change="day" value="${esc(d || "")}" min="${esc(L.at(-1)?.date || "")}" max="${esc(L[0]?.date || "")}" aria-label="Pick a day" style="margin-top:8px;font-size:16px">`;
  if (!DAYS.b) return h + scan(3);
  const ps = [...(DAYS.b.fixtures || []), ...(DAYS.b.irrelevant || [])];
  h += sec(d ? fmt(d + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}) : "Days", i.preview ? "early look" : i.picks ? `${i.landed} landed, ${i.fell} fell` : "");
  if (i.preview) h += `<p class="note">Read on the prices out now. Tonight's run reads it again with the team news.</p>`;
  return h + (ps.length ? `<div class="list">${ps.map(dayCap).join("")}</div>` : `<p class="empty">No picks that day.</p>`);
}
VIEWS.matches = {render(el) {
  const B = board();
  let h = `<h1>Matches</h1><div class="seg">${[["board", "Board"], ["all", "Every match"], ["days", "Days"]].map(([k, t]) => `<button data-act="side:${k}" class="${MV.side === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  if (MV.side === "days") { el.innerHTML = h + daysHtml(); return; }
  h += `<div class="chips">${[["all", "All"], ["live", "Live"], ["next", "To play"], ["done", "Done"]].map(([k, t]) => `<button data-act="filter:${k}" class="${MV.filter === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  if (MV.side === "all") {
    if (!FX) { el.innerHTML = h + scan(5); return; }
    const ls = FX.leagues.map(l => ({...l, list: l.fixtures.filter(f => keepF(f.state === "pre" ? "" : f.state))})).filter(l => l.list.length);
    h += ls.length ? ls.map((l, i) => `<details ${i < 4 ? "open" : ""}><summary class="sec" style="cursor:pointer;list-style:none">${league(l.name, l.slug)}<span class="t">${l.list.length}</span></summary><div class="list">${l.list.map(fxCap).join("")}</div></details>`).join("")
      : `<p class="empty">${FX.down ? "The match list couldn't load. It tries again in a minute." : "No matches here right now."}</p>`;
  } else {
    if (!T) { el.innerHTML = h + waiting(4); return; }
    const calls = B.relevant.filter(p => keepF(st(p))), leans = B.irrelevant.filter(p => keepF(st(p)));
    h += calls.length ? picksList(calls) : `<p class="empty">${MV.filter !== "all" ? "No calls match this filter." : "No full calls today."}${leans.length ? " The leans are below." : ""}</p>`;
    if (leans.length) h += sec("Leans", leans.length) + picksList(leans);
  }
  el.innerHTML = h;
}};
