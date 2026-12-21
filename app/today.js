// TODAY: the Ring (the day: landed, fell, live; in the middle the countdown, the live count or the tally, tap to
// change), Kemi's line, an open live call, the plan, the two tickets and the day's picks.
'use strict';
const RING_MODES = ["auto", "tally"];
let ringMode = 0;
const nextKick = () => allPicks().filter(p => p.kickoff && new Date(p.kickoff) > Date.now()).sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff))[0];
function clockTo(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now()), h = Math.floor(ms / 36e5), m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
  return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}
function dayRing(rel) {
  const c = k => rel.filter(p => (k === "in" ? st(p) === "in" : how(p) === k && st(p) !== "in")).length;
  const N = rel.length || 1, win = c("win"), lose = c("lose"), live = c("in"), up = nextKick();
  let inner;
  if (RING_MODES[ringMode] === "tally" || (!live && !up))
    inner = `<div class="big">${counter("landed", win)}<span class="dim" style="font-size:22px"> / ${rel.length}</span></div><div class="t" style="margin-top:8px">landed</div>`;
  else if (live) inner = `<div class="big sig">${counter("live", live)}</div><div class="t" style="margin-top:8px">${live === 1 ? "match" : "matches"} live</div>`;
  else inner = `<div class="big num" id="cd" data-at="${esc(up.kickoff)}" style="font-size:38px">${clockTo(up.kickoff)}</div><div class="t" style="margin-top:8px">to ${esc(up.home)}</div>`;
  return `<button class="press" data-act="ringmode" style="display:block;margin:0 auto" aria-label="The day">${ring([[win / N, "a-win"], [lose / N, "a-lose"], [live / N, "a-live"]], inner)}</button>`;
}
ACT.ringmode = () => { ringMode = (ringMode + 1) % RING_MODES.length; render(); };
setInterval(() => { const el = $("#cd"); if (el) el.textContent = clockTo(el.dataset.at); }, 1000);

function ticketCap(k) {
  const t = today()[k], has = t?.legs?.length, g = has ? group(t.legs, t.result) : null;
  return `<button class="cap ${g?.cls === "in" ? "live" : g?.cls || ""}" data-act="ticket:${k}" style="flex-direction:column;align-items:flex-start;justify-content:flex-start;gap:10px">
    <span class="t">${esc(T.tickets?.[k]?.name || k)}</span><span class="odds" style="font-size:26px">${has ? odd(t.odds) : "--"}</span>
    <span class="row" style="width:100%"><span class="dim" style="font-size:13px">${has ? n(t.legs.length, "pick") : "None today"}</span>${g ? pillG(g) : ""}</span></button>`;
}
ACT.ticket = k => openSheet("ticket", k);
ACT.toplan = () => { store.set("bb-build", "plan"); go("build"); };
function installCap() {
  if (NATIVE || standalone() || Date.now() - Number(store.get("bb-inst-no") || 0) < 7 * 864e5 || !(isAndroid() || isIOS())) return "";
  return `<div class="panel row" style="margin-bottom:14px"><span style="flex:2"><b>${isAndroid() ? "Get the app" : "Add to Home Screen"}</b><br><span class="dim" style="font-size:13px">Alerts when a call comes.</span></span>
    <button class="btn" data-act="inst:no" style="flex:none;padding:0 14px">Later</button>${isAndroid() ? `<a class="btn go" href="get-app" style="flex:none;text-decoration:none" data-act="inst:apk">Get</a>` : `<button class="btn go" data-act="inst:ios" style="flex:none">How</button>`}</div>`;
}
ACT.inst = a => { track("install", a); if (a === "no") { store.set("bb-inst-no", Date.now()); render(); } else if (a === "ios") openSheet("ios"); };

VIEWS.today = {render(el) {
  const B = board(), rel = B.relevant, greet = (h => h >= 5 && h < 12 ? "Morning" : h < 17 ? "Afternoon" : h < 22 ? "Evening" : "Late night")(Number(fmt(Date.now(), {hour: "2-digit", hour12: false})) % 24);
  let h = installCap() + `<p class="t" style="margin:4px 4px 0"><button data-name>${greet}, <span style="color:var(--ink)">${esc(NAME() || "you")}</span></button></p>`;
  if (!T) { el.innerHTML = h + ring([], "") + scan(3); return; }
  h += dayRing(rel);
  if (B.note) h += `<p class="note" style="text-align:center;margin:6px 16px 0">${esc(B.note.body ?? B.note)}</p>`;
  const call = htOpen()[0];
  if (call) h += `<button class="cap live" data-go="live" style="margin-top:20px">${pair(call.home, call.away, call.home_logo, call.away_logo)}
    <span class="mid"><span class="t sig">Live call · ${esc(call.at)}</span><span class="line1" style="margin-top:4px">${esc(call.options[0].label)}</span></span><span class="odds sig">${odd(call.options[0].odds)}</span></button>`;
  const P = plan();
  if (P?.state === "on") { const s = curStep(P);
    h += `<button class="cap" data-act="toplan" style="margin-top:10px">${ring([[Math.log(P.stake / P.start) / Math.log(P.goal / P.start), "a-sig"]], "", 44)}
      <span class="mid"><span class="t">Plan</span><span class="line1" style="margin-top:4px">${money(P.stake)} <span class="dim">→ ${money(P.goal)}</span></span></span><span class="t">${s?.lock ? "step " + P.steps.length : "next step soon"}</span></button>`; }
  h += sec("Tickets") + `<div class="row eq">${["anchor", "climb"].map(ticketCap).join("")}</div>`;
  const order = [...rel].sort((a, b) => (st(b) === "in") - (st(a) === "in") || new Date(a.kickoff) - new Date(b.kickoff));
  h += sec("Picks", rel.length || "");
  h += rel.length ? order.slice(0, 6).map(pickCap).join("") + (rel.length > 6 ? `<button class="btn wide" data-go="matches" style="margin-top:12px">All ${rel.length} picks</button>` : "")
    : `<p class="empty">No calls today. Saying nothing is also a read.</p>`;
  if (rel.length && !store.get("bb-swiped")) h += `<p class="note" style="text-align:center">Swipe a pick right to add it to your slip.</p>`;
  el.innerHTML = h;
}};

// a ticket, opened
SHEETS.ticket = {live: true, render(el, k) {
  const t = today()[k], meta = T?.tickets?.[k] || {name: k};
  if (!t?.legs?.length) { el.innerHTML = `<h1>${esc(meta.name)}</h1><p class="empty">${esc(t?.note || "Not enough matches for this ticket today.")}</p>`; return; }
  const g = group(t.legs, t.result);
  el.innerHTML = `<div class="row" style="align-items:flex-start"><div><p class="t">${esc(meta.name)}</p><div class="big" style="margin-top:8px">${odd(t.odds)}</div></div><div style="flex:none">${pillG(g)}</div></div>
    ${meta.line ? `<p class="note">${esc(meta.line)}</p>` : ""}<div style="margin-top:16px">${t.legs.map(l => `<div class="cap ${how(l)}" style="min-height:60px">${pair(l.home, l.away, l.home_logo, l.away_logo)}
      <span class="mid"><span class="line1">${esc(said(l))}</span><span class="line2">${esc(l.home)} v ${esc(l.away)} · ${when(l)}</span></span><span class="end"><span class="odds" style="font-size:17px">${odd(l.odds)}</span>${stTag(l)}</span></div>`).join("")}</div>
    <div class="row" style="margin-top:18px"><button class="btn" data-act="tcopy:${k}">Copy</button><button class="btn go" data-act="tshare:${k}">${SHARE_WORD === "SHARE" ? "Share" : "Copy link"}</button></div>`;
}};
const ticketText = k => { const t = today()[k]; return `${T.tickets[k].name} ${odd(t.odds)}\n` + t.legs.map(copyLine).join("\n"); };
ACT.tcopy = k => copy(ticketText(k));
ACT.tshare = k => share(ticketText(k), slipLink(today()[k].legs.map(l => legKey(l.fixture_id, l.id))));
SHEETS.ios = {render(el) {
  el.innerHTML = `<h1>On iPhone</h1>${["Open this page in <b>Safari</b>.", "Tap <b>Share</b>, the square with an arrow.", "Tap <b>Add to Home Screen</b>, then <b>Add</b>.", "Open Blackbox from your Home Screen and turn on alerts."]
    .map((s, i) => `<div class="cap" style="min-height:56px"><span class="cr ph">${i + 1}</span><span class="mid" style="white-space:normal">${s}</span></div>`).join("")}`;
}};
