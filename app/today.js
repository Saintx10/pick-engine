// TODAY: the calls as banners, then the rest of the night on one thread by kickoff, then the two tickets.
'use strict';
const day = () => (T?.days || []).find(d => d.date === T.today) || {};
const byKick = a => a.slice().sort((x, y) => new Date(x.kickoff) - new Date(y.kickoff));
const many = (n, w, ws = w + "s") => `${n} ${n === 1 ? w : ws}`;
const tideOf = p => (board().tides || []).find(t => String(t.fixture_id) === String(p.fixture_id));
const boltAt = p => { const t = tideOf(p); return t ? Math.round(50 + Math.max(-1, Math.min(1, t.tide)) * 10) : 50; };   // towards the side under pressure
const priceAt = p => p.book ? `at ${p.book}` : "the Machine's own price";
const callCard = (p, pre = "") => `<button class="call" data-m="${esc(pre + p.fixture_id)}">${plate(p, midOf(p), {x: boltAt(p)})}
  <span class="say"><span class="w"><b>${esc(said(p))}</b><small>${esc(p.competition || "")}, ${esc(priceAt(p))}</small></span><span class="end"><span class="odds">${odd(p.odds)}</span>${tag(p)}</span></span></button>`;
// one line on the thread: the two crests, the answer, the match, the price or how it stands
const matchRow = (p, pre = "") => { const s = scoreNow(p);
  return `<button class="row" data-m="${esc(pre + p.fixture_id)}">${pair(p)}<span class="t"><b>${esc(p.id ? said(p) : "No pick")}</b><small>${esc(shortName(p.home))} ${s ? `<b class="num" style="display:inline;font-size:inherit">${esc(s)}</b>` : "v"} ${esc(shortName(p.away))}${minute(p) ? ", " + esc(minute(p)) : ""}</small></span>
    <span class="end">${p.id ? `<span class="odds">${odd(p.odds)}</span>` : ""}${tag(p)}</span></button>`; };
const threadOf = (ps, pre = "") => { const G = {};
  for (const p of byKick(ps)) (G[p.kickoff] ??= []).push(p);
  return `<div class="thread">${Object.entries(G).map(([k, g]) => `<h3 class="${g.some(p => st(p) === "in" || p.state === "in") ? "now" : g.every(p => scoreNow(p)) ? "done" : ""}">${hhmm(k)}</h3>${g.map(p => matchRow(p, pre)).join("")}`).join("")}</div>`; };

const until = iso => { const s = Math.max(0, Math.floor((new Date(iso) - Date.now()) / 1e3)), h = Math.floor(s / 3600);
  return (h ? h + ":" : "") + String(Math.floor(s / 60) % 60).padStart(h ? 2 : 1, "0") + ":" + String(s % 60).padStart(2, "0"); };
setInterval(() => { const el = $("#cd"); if (el) el.textContent = until(el.dataset.at); }, 1000);
function nextUp() {
  const live = playing(), n = byKick(allPicks()).find(p => new Date(p.kickoff) > Date.now());
  if (live.length) return `<button class="next" data-go="live"><i class="pulse red"></i><span>${many(live.length, "match", "matches")} being played now</span></button>`;
  return n ? `<button class="next" data-m="${esc(n.fixture_id)}">${pair(n)}<span style="flex:1">Next kickoff</span><b class="num" id="cd" data-at="${esc(n.kickoff)}">${until(n.kickoff)}</b></button>` : "";
}
function ticketCard(k) {
  const t = day()[k]; if (!t) return "";
  const legs = t.legs || [], res = t.result || (legs.length ? overall(legs.map(l => findLeg(legKey(l.fixture_id, l.id)) || l)) : "");
  return `<button class="panel" style="width:100%;margin:0" data-sheet="ticket" data-arg="${k}"><b>${k === "climb" ? "The Number" : "The One"}</b><div class="total" style="font-size:36px;margin:10px 0 8px">${t.odds ? odd(t.odds) : "None"}</div>
    ${res ? `<span class="tag ${res}">${WORD[res]}</span>` : `<span class="dim small">${legs.length ? many(legs.length, "pick") : "Nothing fits today"}</span>`}</button>`;
}
VIEWS.today = {render() {
  const b = board(), calls = byKick(b.relevant || []), rest = [...(b.irrelevant || []), ...(b.none || [])], r = b.record, hi = store.get("bb-name");
  const h = Number(fmt(Date.now(), {hour: "2-digit", hour12: false})), part = h < 12 ? "morning" : h < 17 ? "afternoon" : "evening";
  return `<h1>${calls.length ? many(calls.length, "call") : rest.length ? "No calls" : "Quiet day"}</h1>
    <p class="lead">${hi ? `Good ${part}, ${esc(hi)}. ` : ""}${b.date ? dayName(b.date + "T12:00:00Z") : ""}${b.matches ? `, ${many(b.matches, "match", "matches")} read` : ""}.${r?.played ? ` ${r.landed} of the last ${r.played} calls landed.` : ""}</p>
    ${nextUp()}${calls.map(p => callCard(p)).join("")}
    ${rest.length ? `<div class="sec"><h2>${calls.length ? "The rest" : "Leans"}</h2><span>the best answer, not a call</span></div>${threadOf(rest)}` : ""}
    ${!calls.length && !rest.length ? `<div class="empty"><b>No matches in our leagues today</b>The next board comes after midnight, Lagos time.</div>` : ""}
    ${day().climb || day().anchor ? `<div class="sec"><h2>Today's tickets</h2></div><div class="two">${ticketCard("anchor")}${ticketCard("climb")}</div>` : ""}`;
}};
const legRow = l => `<button class="row" ${l.fixture_id && pickOf(l.fixture_id) ? `data-m="${esc(l.fixture_id)}"` : ""}>${pair(l)}<span class="t"><b>${esc(said(l))}</b><small>${esc(shortName(l.home))} v ${esc(shortName(l.away))}, ${esc(scoreNow(l) || hhmm(l.kickoff))}${minute(l) ? " " + esc(minute(l)) : ""}</small></span><span class="end"><span class="odds">${odd(l.odds)}</span>${tag(l)}</span></button>`;
SHEETS.ticket = {live: true, title: k => k === "climb" ? "The Number" : "The One", render(k) {
  const t = day()[k] || {}, legs = (t.legs || []).map(l => findLeg(legKey(l.fixture_id, l.id)) || l);
  return `<div class="total">${t.odds ? odd(t.odds) : "None"}</div><p class="note">${esc(T?.tickets?.[k]?.line || "")}</p>
    ${legs.length ? `<div class="gap">${legs.map(legRow).join("")}</div><div class="two gap"><button class="btn go" data-act="tlock:${k}">Lock it</button><button class="btn" data-act="tshare:${k}">Share</button></div>` : `<p class="empty">${esc(t.note || "No ticket today.")}</p>`}`;
}};
const ticketKeys = k => (day()[k].legs || []).map(l => legKey(l.fixture_id, l.id));
ACT.tlock = k => lockKeys(ticketKeys(k), day()[k].name);
ACT.tshare = k => shareLegs((day()[k].legs || []).map(l => ({...l, key: legKey(l.fixture_id, l.id)})), day()[k].name);
