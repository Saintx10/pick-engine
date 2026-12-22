// TODAY: the match that matters now (yours playing, the next kickoff), Kemi's line, an open live call, the plan, how
// the day is going, the picks (or, on a day with no calls, the leans), the tickets, and what else is on.
'use strict';
const nextOf = a => a.filter(x => x.kickoff && new Date(x.kickoff) > Date.now()).sort((x, y) => new Date(x.kickoff) - new Date(y.kickoff))[0];
function clockTo(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now()), h = Math.floor(ms / 36e5), m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
  return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}
setInterval(() => { const el = $("#cd"); if (el) el.textContent = clockTo(el.dataset.at); }, 1000);
const countdown = iso => `<b id="cd" data-at="${esc(iso)}">${clockTo(iso)}</b><span>Kicks off ${hhmm(iso)}</span>`;
// the match on top: one of yours playing, any pick playing, the next pick, then the next match anywhere
function heroPick() {
  const ps = allPicks(), playing = ps.filter(p => st(p) === "in" || p.state === "in");
  return playing.find(holds) || playing[0] || nextOf(board().relevant) || nextOf(ps) || null;
}
function heroHtml(p) {
  if (p) { const live = st(p) === "in" || p.state === "in";
    return `<article class="hero ${live ? "live" : ""}" data-match="${esc(p.fixture_id)}">${banner(p.home, p.away, p.home_logo, p.away_logo,
      live ? `<b>${esc(p.score || "0-0")}</b>` : countdown(p.kickoff), live ? `<span class="sig">${esc(minute(p) || "Live")}</span>` : "")}${pickStrip(p)}</article>`; }
  const all = fxAll(), f = all.find(x => x.state === "in") || nextOf(all.filter(x => x.state === "pre"));
  return f ? `<article class="hero" data-fx="${esc(f.id)}">${banner(f.home.name, f.away.name, f.home.logo, f.away.logo,
    f.state === "in" ? `<b>${esc(fxScore(f))}</b>` : countdown(f.kickoff), f.state === "in" ? `<span class="sig">${esc(f.clock || "Live")}</span>` : "")}</article>` : "";
}
// how the day is going: one block a pick, and the same in words
function dayBar(rel) {
  const k = p => st(p) === "in" ? "in" : how(p), c = x => rel.filter(p => k(p) === x).length, left = rel.filter(p => st(p) === "").length;
  const say = [[c("win"), "landed"], [c("lose"), "fell"], [c("in"), "playing"], [left, "to play"]].filter(([v]) => v).map(([v, w]) => `${v} ${w}`).join(", ");
  return `<div class="day" aria-hidden="true">${[...rel].sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff)).map(p => `<i class="${k(p)}"></i>`).join("")}</div><p class="t" style="margin-bottom:12px">${say}</p>`;
}

function ticketCap(k) {
  const t = today()[k], g = group(t.legs, t.result);
  return `<button class="tk" data-act="ticket:${k}"><span class="body1"><b>${esc(title(T.tickets?.[k]?.name || k))}</b>
    <span class="row" style="flex-wrap:wrap;gap:6px">${t.legs.map(l => pair(l.home, l.away, l.home_logo, l.away_logo)).join("")}</span></span>
    <span class="stub"><span class="odds">${odd(t.odds)}</span>${pillG(g)}</span></button>`;
}
ACT.ticket = k => openSheet("ticket", k);
ACT.toplan = () => { store.set("bb-build", "plan"); go("build"); };
function installCap() {
  if (NATIVE || standalone() || Date.now() - Number(store.get("bb-inst-no") || 0) < 7 * 864e5 || !(isAndroid() || isIOS())) return "";
  return `<div class="panel row" style="margin-bottom:14px;flex-wrap:wrap"><span style="flex:1 0 100%"><b>${isAndroid() ? "Get the app" : "Add to Home Screen"}</b><br><span class="dim" style="font-size:15px">Get an alert when a live call comes.</span></span>
    <button class="btn" data-act="inst:no" style="">Later</button>${isAndroid() ? `<a class="btn go" href="get-app" style="text-decoration:none" data-act="inst:apk">Get it</a>` : `<button class="btn go" data-act="inst:ios">Show me how</button>`}</div>`;
}
ACT.inst = a => { track("install", a); if (a === "no") { store.set("bb-inst-no", Date.now()); render(); } else if (a === "ios") openSheet("ios"); };

VIEWS.today = {render(el) {
  const B = board(), rel = B.relevant, leans = B.irrelevant, hr = Number(fmt(Date.now(), {hour: "2-digit", hour12: false})) % 24;
  const greet = hr >= 5 && hr < 12 ? "Good morning" : hr >= 12 && hr < 17 ? "Good afternoon" : hr >= 17 && hr < 22 ? "Good evening" : "Still up";
  let h = `<h1><button data-name aria-label="Change your name">${greet}${NAME() ? `, ${esc(NAME())}` : ""}</button></h1>` + installCap();
  if (!T) { el.innerHTML = h + waiting(3); return; }
  const order = a => [...a].sort((x, y) => (st(y) === "in") - (st(x) === "in") || (st(x) !== "") - (st(y) !== "") || new Date(x.kickoff) - new Date(y.kickoff));
  const top = heroPick(), rest = a => order(a.filter(p => p !== top));
  h += heroHtml(top);
  if (B.note) h += `<p class="note" style="margin:14px 2px 0">${esc(B.note.body ?? B.note)}</p>`;
  const call = htOpen()[0];
  if (call) h += `<button class="cap live" data-go="live" style="margin-top:14px">${pair(call.home, call.away, call.home_logo, call.away_logo)}
    <span class="mid"><span class="t sig">Live call at ${esc(call.at)}</span><span class="line1">${esc(call.options[0].label)}</span></span><span class="odds sig">${odd(call.options[0].odds)}</span></button>`;
  const P = plan();
  if (P?.state === "on") { const s = curStep(P);
    h += `<button class="cap" data-act="toplan" style="margin-top:14px">${ring([[Math.log(P.stake / P.start) / Math.log(P.goal / P.start), "a-sig"]], "", 48).replace("margin", "")}
      <span class="mid"><span class="t">Your plan</span><span class="line1">${money(P.stake)} <span class="dim">of ${money(P.goal)}</span></span></span><span class="t">${s?.lock ? "Step " + P.steps.length : "Next step soon"}</span></button>`; }
  if (rel.length) h += sec("Today's picks", n(rel.length, "pick")) + dayBar(rel) + picksList(rest(rel).slice(0, 6))
    + (rel.length > 7 ? `<button class="btn wide" data-go="matches" style="margin-top:12px">See all ${rel.length} picks</button>` : "");
  else if (leans.length) h += sec(rest(leans).length ? "More leans" : "Leans", n(leans.length, "lean") + " today") + `<p class="note" style="margin-top:0">No match earned a full call today. ${rest(leans).length ? "These and the match above are" : "The match above is"} the closest The Machine came.</p>` + picksList(rest(leans).slice(0, 4))
    + (leans.length > 5 ? `<button class="btn wide" data-go="matches" style="margin-top:12px">See all ${leans.length} leans</button>` : "");
  else h += sec("Today's picks") + `<p class="empty">No picks today. The next board comes after midnight.</p>`;
  if ((rel.length || leans.length) && !store.get("bb-swiped")) h += `<p class="note">Tap + or swipe a match right to add it to your slip.</p>`;
  const tk = ["anchor", "climb"].filter(k => today()[k]?.legs?.length);
  h += sec("Tickets") + (tk.length ? tk.map(ticketCap).join("") : `<p class="empty">No tickets today. There aren't enough calls to build one.</p>`);
  const other = fxAll().filter(f => !fxBoard(f) && f.state !== "post").sort((a, b) => (b.state === "in") - (a.state === "in") || new Date(a.kickoff) - new Date(b.kickoff));
  if (other.length) h += sec("Also on today", n(other.length, "match", "matches")) + `<div class="list">${other.slice(0, 4).map(fxCap).join("")}</div>`
    + (other.length > 4 ? `<button class="btn wide" data-act="tofx" style="margin-top:12px">See every match</button>` : "");
  el.innerHTML = h + `<p class="note" style="margin-top:28px">18+. Picks are reads, never promises. Bet only what you can lose.</p>`;
}};
ACT.tofx = () => { MV.side = "all"; go("matches"); };

// a ticket, opened
SHEETS.ticket = {live: true, render(el, k) {
  const t = today()[k], meta = T?.tickets?.[k] || {name: k};
  if (!t?.legs?.length) { el.innerHTML = `<h1>${esc(title(meta.name))}</h1><p class="empty">${esc(t?.note || "Not enough matches for this ticket today.")}</p>`; return; }
  const g = group(t.legs, t.result);
  el.innerHTML = `<div class="row" style="align-items:flex-start"><div><h1 style="margin:0">${esc(title(meta.name))}</h1><div class="big sig" style="margin-top:8px">${odd(t.odds)}</div></div><div style="flex:none">${pillG(g)}</div></div>
    ${meta.line ? `<p class="note">${esc(meta.line)}</p>` : ""}<div style="margin-top:16px">${t.legs.map(l => `<div class="cap ${how(l)}" style="min-height:60px">${pair(l.home, l.away, l.home_logo, l.away_logo)}
      <span class="mid"><span class="line1">${esc(said(l))}</span><span class="line2">${esc(l.home)} v ${esc(l.away)}, ${when(l)}</span></span><span class="end"><span class="odds">${odd(l.odds)}</span>${stTag(l)}</span></div>`).join("")}</div>
    <div class="row" style="margin-top:18px"><button class="btn" data-act="tcopy:${k}">Copy</button><button class="btn go" data-act="tshare:${k}">${SHARE_WORD === "SHARE" ? "Share" : "Copy link"}</button></div>`;
}};
const ticketText = k => { const t = today()[k]; return `${T.tickets[k].name} ${odd(t.odds)}\n` + t.legs.map(copyLine).join("\n"); };
ACT.tcopy = k => copy(ticketText(k));
ACT.tshare = k => share(ticketText(k), slipLink(today()[k].legs.map(l => legKey(l.fixture_id, l.id))));
SHEETS.ios = {render(el) {
  el.innerHTML = `<h1>On iPhone</h1>${["Open this page in <b>Safari</b>.", "Tap <b>Share</b>, the square with an arrow.", "Tap <b>Add to Home Screen</b>, then <b>Add</b>.", "Open Blackbox from your Home Screen and turn on alerts."]
    .map((s, i) => `<div class="cap" style="min-height:56px"><span class="cr ph">${i + 1}</span><span class="mid" style="white-space:normal">${s}</span></div>`).join("")}`;
}};
