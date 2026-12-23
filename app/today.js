// TODAY: the night's list. Each match a numbered case file: the house banner, the two crests, the Machine's answer
// (a sealed CALL, or a LEAN under watch), its price and where it stands. Then the two tickets.
'use strict';
const day = () => (T?.days || []).find(d => d.date === T.today) || {};
const order = a => a.slice().sort((x, y) => (st(y) === "in") - (st(x) === "in") || new Date(x.kickoff) - new Date(y.kickoff));
// one case file; n is its number on the list
function caseCard(p, n, o = {}) {
  const s = st(p), sc = scoreNow(p), lean = o.lean ?? (board().irrelevant || []).includes(p), slug = p.slug || p.live?.slug;
  const mid = sc ? `<div class="mid ${s === "in" ? "live" : ""}">${esc(sc)}<small>${s === "in" ? esc(minute(p) || "LIVE") : "FT"}</small></div>`
                 : `<div class="mid">${hhmm(p.kickoff)}<small>${o.date ? dayName(p.kickoff).toUpperCase() : "KICKOFF"}</small></div>`;
  return `<button class="case ${s === "win" || s === "lose" ? s : ""} ${o.watched ? "br" : ""}" data-m="${esc((o.prefix || "") + p.fixture_id)}" style="--house:${house(slug)}">
    <div class="meta"><span>${n != null ? `<b>No. ${String(n).padStart(2, "0")}</b> · ` : ""}${esc(p.competition || "")}</span><span>${tag(p) || (lean ? "UNDER WATCH" : "")}</span></div>
    <div class="vs"><div class="side">${crest(p.home, p.home_logo)}<span>${esc(p.home)}</span></div>${mid}<div class="side a">${crest(p.away, p.away_logo)}<span>${esc(p.away)}</span></div></div>
    ${p.id ? `<div class="verdict"><span class="seal ${lean ? "lean" : ""}">${lean ? "LEAN" : "CALL"}</span><span class="what">${esc(said(p))}<small>${esc(p.book ? "at " + p.book : "the Machine's own price")}</small></span><span class="odds">${odd(p.odds)}</span></div>` : ""}
  </button>`;
}
function nextUp() {
  const live = allPicks().filter(p => st(p) === "in");
  if (live.length) return `${live.length} on the list ${live.length === 1 ? "is" : "are"} being played now.`;
  const n = allPicks().filter(p => p.kickoff && new Date(p.kickoff) > Date.now()).sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff))[0];
  return n ? `Next file opens <b class="num" id="cd" data-at="${esc(n.kickoff)}">${clockTo(n.kickoff)}</b> · ${esc(n.home)} v ${esc(n.away)}` : "Every file on today's list is closed. The next list comes after midnight, Lagos time.";
}
function clockTo(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now()), h = Math.floor(ms / 36e5), m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
  return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}
setInterval(() => { const el = $("#cd"); if (el) el.textContent = clockTo(el.dataset.at); }, 1000);
function ticketCard(k) {
  const t = day()[k]; if (!t) return "";
  const legs = t.legs || [], res = t.result || (legs.length ? overall(legs.map(l => findLeg(legKey(l.fixture_id, l.id)) || l)) : "");
  return `<button class="ticket" data-sheet="ticket" data-arg="${k}"><div class="row"><h3>${esc(t.name)}</h3>${res ? `<span class="tag ${res}">${WORD[res] || "LIVE"}</span>` : ""}</div>
    <div class="row" style="margin-top:8px"><span class="dim" style="font-size:13px">${esc(legs.length ? `${legs.length} ${legs.length === 1 ? "pick" : "picks"}` : t.note || "")}</span>${t.odds ? `<b class="odds" style="font-size:20px">${odd(t.odds)}</b>` : ""}</div></button>`;
}
VIEWS.today = {render() {
  const calls = order(board().relevant || []), leans = order(board().irrelevant || []), b = board();
  const rec = T?.live_record, landed = (b.record?.landed ?? 0), played = (b.record?.played ?? 0);
  if (!T) return `<div class="scan"></div><div class="scan"></div><div class="scan"></div>`;
  return `<div class="head"><p class="lab">The list · ${esc(b.date ? dayName(b.date + "T12:00:00Z") : "")}</p>
      <h1>${calls.length ? `${calls.length} ${calls.length === 1 ? "call" : "calls"} tonight.` : "No calls tonight."}</h1>
      <p>${leans.length ? `${leans.length} more under watch. ` : ""}${played ? `Since ${dayName(b.record.since + "T12:00:00Z")}: ${landed} of ${played} landed.` : ""}${rec?.landed != null ? ` Live, last ${rec.days} days: ${rec.landed} landed, ${rec.fell} fell.` : ""}</p></div>
    <div class="ticker"><i></i><span>${nextUp()}</span></div>
    ${calls.length ? `<div class="sec"><h2>Sealed calls</h2><span>value at the price</span></div>${calls.map((p, i) => caseCard(p, i + 1, {lean: false, watched: true})).join("")}` : ""}
    ${leans.length ? `<div class="sec"><h2>Under watch</h2><span>leans, not calls</span></div>${leans.map((p, i) => caseCard(p, calls.length + i + 1, {lean: true})).join("")}` : ""}
    ${!calls.length && !leans.length ? `<div class="empty"><b>The Machine is reading tonight's matches.</b>The list opens after midnight, Lagos time.</div>` : ""}
    ${day().climb || day().anchor ? `<div class="sec"><h2>Tickets</h2><span>built from the list</span></div>${ticketCard("climb")}${ticketCard("anchor")}` : ""}
    ${b.note?.body ? `<p class="note">${esc(b.note.body)}</p>` : ""}`;
}};
SHEETS.ticket = {live: true, title: k => day()[k]?.name || "Ticket", render(k) {
  const t = day()[k] || {}, legs = (t.legs || []).map(l => findLeg(legKey(l.fixture_id, l.id)) || l), keys = legs.map(l => legKey(l.fixture_id, l.id));
  return `<p class="lab">${esc(T?.tickets?.[k]?.line || "")}</p><h3 style="font-size:40px;font-weight:900;margin:10px 0 6px" class="odds">${t.odds ? odd(t.odds) : "--"}</h3>
    ${legs.length ? legs.map(l => `<div class="line">${crest(l.home, l.home_logo)}<div class="w"><b>${esc(said(l))}</b><small>${esc(l.home)} v ${esc(l.away)} · ${scoreNow(l) || hhmm(l.kickoff)}</small></div>${tag(l)}<b class="odds">${odd(l.odds)}</b></div>`).join("")
      : `<p class="empty">${esc(t.note || "No ticket today.")}</p>`}
    ${legs.length ? `<div class="grid2" style="margin-top:18px"><button class="btn go" data-act="tlock:${k}">Lock it</button><button class="btn" data-act="tshare:${k}">Share</button></div>` : ""}`;
}};
ACT.tlock = k => { const t = day()[k]; if (lockSlip((t.legs || []).map(l => legKey(l.fixture_id, l.id)), t.name)) { toast("Locked · it's in your slips"); buzz(); } };
ACT.tshare = k => { const t = day()[k], legs = (t.legs || []).map(l => findLeg(legKey(l.fixture_id, l.id)) || l);
  share(slipText(legs, t.name), slipLink(legs.map(l => legKey(l.fixture_id, l.id)))); };
