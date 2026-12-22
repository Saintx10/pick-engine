// MATCHES: one page. Pick a day along the top; today can be narrowed to picks, live, still to play or finished.
'use strict';
const MV = {filter: "all"};
const DAYS = {list: null, day: null, b: null};          // day null is today
const keepF = s => MV.filter === "all" || (MV.filter === "live" && s === "in") || (MV.filter === "next" && s === "") || (MV.filter === "done" && ["win", "lose", "void", "post"].includes(s));
ACT.filter = v => { MV.filter = v; render(); };
ACT.day = v => { if (!v || v === T?.today) { DAYS.day = null; DAYS.b = null; render(); } else loadDay(v); };

function fxCap(f) {
  const p = fxBoard(f), live = f.state === "in"; if (p) return pickCap(p);
  return matchCard({home: f.home.name, away: f.away.name, hl: f.home.logo, al: f.away.logo, score: fxScore(f), live, over: f.state === "post",
    at: live ? f.clock || "Live" : f.state === "post" ? "FT" : hhmm(f.kickoff)}, `data-fx="${esc(f.id)}"`);
}
async function dayList() { if (!DAYS.list) { DAYS.list = await get("boards/index.json") || []; render(); } return DAYS.list; }
async function loadDay(d) {
  const L = await dayList();
  if (d === "past") d = L.find(x => !x.preview && x.date !== T?.today)?.date; if (!d) return;
  DAYS.day = d; DAYS.b = null; render();
  const b = await get(`boards/${d}.json`);
  if (d === DAYS.day) { DAYS.b = b || {fixtures: []}; render(); }        // a slower answer for a day no longer shown is dropped
}
function dayCap(p) {
  const r = p.result === "push" ? "void" : p.result || null, sc = p.final_score || "";
  return matchCard({home: p.home, away: p.away, hl: p.home_logo, al: p.away_logo, score: sc, over: !!sc, at: sc ? "FT" : hhmm(p.kickoff)},
    `data-match="d:${esc(p.fixture_id)}"`, "", {...p, result: r, state: "", standing: ""}, false);
}
function dayStrip() {
  const L = DAYS.list || [], now = T?.today, one = (d, a, b) => `<button data-act="day:${d}" class="${(DAYS.day || now) === d ? "on" : ""}">${a}<b>${b}</b></button>`, num = d => fmt(d + "T12:00:00Z", {day: "numeric"});
  return `<div class="strip">${now ? one(now, "Today", num(now)) : ""}${L.filter(x => x.date !== now).slice(0, 21).map(x => one(x.date, x.preview ? "Tomorrow" : fmt(x.date + "T12:00:00Z", {weekday: "short"}), num(x.date))).join("")}</div>`;
}
function otherDay() {
  const d = DAYS.day, L = DAYS.list || [], i = L.find(x => x.date === d) || {}, head = sec(fmt(d + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}), i.preview ? "" : i.picks ? `${i.landed} landed, ${i.fell} fell` : "");
  if (!DAYS.b) return head + scan(3);
  const ps = [...(DAYS.b.fixtures || []), ...(DAYS.b.irrelevant || [])];
  return head + (i.preview ? `<p class="note">An early look, on the prices out now. Tonight's run reads it again with the team news.</p>` : "")
    + (ps.length ? `<div class="list">${ps.map(dayCap).join("")}</div>` : `<p class="empty">No picks that day.</p>`)
    + `<label class="t" for="anyday" style="margin-top:26px">Go to another day</label><input class="field" id="anyday" type="date" data-change="day" value="${esc(d)}" min="${esc(L.at(-1)?.date || "")}" max="${esc(L[0]?.date || "")}">`;
}
// live first, then the next to kick off, then what is finished
const byState = ps => { const k = p => st(p) === "in" || p.state === "in" ? 0 : st(p) === "" ? 1 : 2; return [...ps].sort((a, b) => k(a) - k(b) || new Date(a.kickoff) - new Date(b.kickoff)); };
VIEWS.matches = {render(el) {
  dayList();
  let h = `<h1>Matches</h1>${dayStrip()}`;
  if (DAYS.day) { el.innerHTML = h + otherDay(); return; }
  if (!T) { el.innerHTML = h + waiting(4); return; }
  h += `<div class="chips" style="margin-top:10px">${[["all", "All"], ["picks", "Picks"], ["live", "Live"], ["next", "To play"], ["done", "Finished"]].map(([k, t]) => `<button data-act="filter:${k}" class="${MV.filter === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  const B = board();
  if (MV.filter === "picks") {
    h += (B.relevant.length ? sec("Picks", n(B.relevant.length, "pick")) + picksList(byState(B.relevant)) : `<p class="empty" style="margin-top:16px">No full calls today.${B.irrelevant.length ? " The leans are below." : ""}</p>`)
      + (B.irrelevant.length ? sec("Leans", n(B.irrelevant.length, "lean")) + `<p class="note" style="margin-top:-4px">The Machine's closest reads, short of a full call.</p>` + picksList(byState(B.irrelevant)) : "");
  } else {
    // every league ESPN carries today; picks it doesn't list go in a group of their own, first
    const seenIds = new Set(fxAll().map(f => f.id)), alone = allPicks().filter(p => !seenIds.has(String(p.fixture_id)) && keepF(st(p)));
    const ls = (FX?.leagues || []).map(l => ({...l, list: l.fixtures.filter(f => { const p = fxBoard(f); return keepF(p ? st(p) : f.state === "pre" ? "" : f.state); })})).filter(l => l.list.length);
    if (alone.length) h += sec("Picks", n(alone.length, "pick")) + picksList(byState(alone));
    h += ls.map((l, i) => `<details ${i < 6 ? "open" : ""}><summary class="sec">${league(l.name, l.slug)}<span class="t">${l.list.length}</span></summary><div class="list">${l.list.map(fxCap).join("")}</div></details>`).join("");
    if (!FX) h += `<div style="margin-top:16px">${scan(3)}</div>`;
    else if (!ls.length && !alone.length) h += `<p class="empty" style="margin-top:16px">${FX.down ? "The match list didn't load. It tries again in a minute." : MV.filter === "live" ? "Nothing is being played right now." : "No matches here."}</p>`;
  }
  el.innerHTML = h;
}};
