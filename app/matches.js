// MATCHES: every match the Machine read, today and on the days it keeps, by day and by league. Nothing it didn't read is here.
'use strict';
const MA = {day: null, league: "", idx: null, b: null};
async function openDay(d) {
  MA.day = d; MA.league = ""; MA.b = null; render();
  if (d !== boardDate()) { const b = await boardOf(d); if (MA.day === d) { MA.b = PAST.b = b || {}; render(); } }
}
ACT.mday = openDay;
ACT.mleague = v => { MA.league = MA.league === v ? "" : v; render(); };
VIEWS.matches = {
  open() { if (!MA.idx) get("boards/index.json").then(x => { MA.idx = x || []; render(true); }); },
  render() {
    MA.day ??= boardDate();
    if (!MA.idx) this.open();
    const now = MA.day === boardDate(), b = now ? board() : MA.b, days = [...new Set([boardDate(), ...(MA.idx || []).map(x => x.date)])].filter(Boolean).sort().reverse().slice(0, 21);
    const all = b ? [...(b.relevant || b.fixtures || []), ...(b.irrelevant || []), ...(b.none || [])] : [], leagues = [...new Set(byKick(all).map(p => p.competition))];
    const ps = all.filter(p => !MA.league || p.competition === MA.league), i = (MA.idx || []).find(x => x.date === MA.day);
    const d = x => new Date(x + "T12:00:00Z"), name = x => x === boardDate() ? "Today" : fmt(d(x), {weekday: "short"});
    return `<h1>Matches</h1><div class="pills days">${days.map(x => `<button data-act="mday:${x}" class="${x === MA.day ? "on" : ""}"><small>${name(x)}</small>${fmt(d(x), {day: "numeric", month: "short"})}</button>`).join("")}</div>
      ${leagues.length > 1 ? `<div class="pills">${leagues.map(l => `<button data-act="mleague:${esc(l)}" class="${l === MA.league ? "on" : ""}">${esc(l)}</button>`).join("")}</div>` : ""}
      ${!b ? `<div class="scan s"></div><div class="scan s"></div>` : ps.length ? `<p class="lead" style="margin:4px 2px 0">${many(ps.length, "match", "matches")}${!now && i && i.landed + i.fell ? `. ${i.landed} of ${i.landed + i.fell} calls landed` : ""}${b.preview ? ". An early look; the night's run decides" : ""}</p>${threadOf(ps, now ? "" : "d:")}`
        : `<div class="empty"><b>Nothing on this day</b>No matches in our leagues.</div>`}`;
  }};
