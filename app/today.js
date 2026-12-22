// HOME: one match on a poster with its pick, the rest as small posters, then four labelled ways on and the tickets.
'use strict';
const nextOf = a => a.filter(x => x.kickoff && new Date(x.kickoff) > Date.now()).sort((x, y) => new Date(x.kickoff) - new Date(y.kickoff))[0];
function clockTo(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now()), h = Math.floor(ms / 36e5), m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
  return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}
setInterval(() => { const el = $("#cd"); if (el) el.textContent = clockTo(el.dataset.at); }, 1000);
// home leads with one match: one of yours playing, any pick playing, the next pick, then the next match anywhere
function lead() {
  const ps = allPicks(), on = ps.filter(p => st(p) === "in" || p.state === "in"), p = on.find(holds) || on[0] || nextOf(board().relevant) || nextOf(ps);
  if (p) return {p};
  const all = fxAll(), f = all.find(x => x.state === "in") || nextOf(all.filter(x => x.state === "pre")); return f ? {f} : null;
}
function posterHtml({p, f}) {
  const live = p ? st(p) === "in" || p.state === "in" : f.state === "in", h = p ? p.home : f.home.name, a = p ? p.away : f.away.name, ko = p ? p.kickoff : f.kickoff, sc = p ? p.score : fxScore(f);
  return `<article class="poster" ${p ? `data-match="${esc(p.fixture_id)}"` : `data-fx="${esc(f.id)}"`}>${pic(h, a, p ? p.home_logo : f.home.logo, p ? p.away_logo : f.away.logo, live)}<div class="txt">
    <p class="when"><span>${esc(p ? p.competition || "" : f.league || "")}</span>${live ? `<span class="sig">Live, ${esc((p ? minute(p) : f.clock) || "now")}</span>` : `<span>${hhmm(ko)}, in <b id="cd" data-at="${esc(ko)}">${clockTo(ko)}</b></span>`}</p>
    <h2>${live && sc ? `${esc(h)} ${esc(sc)} ${esc(a)}` : `${esc(h)} v ${esc(a)}`}</h2>
    ${p ? `<div class="do"><p>${esc(said(p))}<span>${board().irrelevant.includes(p) ? "A lean, not a full call" : "The pick"}${p.book ? ", " + esc(p.book) : own(p)}</span></p>${st(p) === "" && p.id ? oddsBtn(p, "Add") : `<span class="odds">${odd(p.odds)}</span>${goingTag(p)}`}</div>` : ""}</div></article>`;
}
function miniHtml(x) {
  const p = x.p, f = x.f, live = p ? st(p) === "in" || p.state === "in" : f.state === "in", h = p ? p.home : f.home.name, a = p ? p.away : f.away.name, sc = p ? st(p) !== "" && (p.score || p.final_score) : fxScore(f);
  return `<button class="mini" ${p ? `data-match="${esc(p.fixture_id)}"` : `data-fx="${esc(f.id)}"`}>${pic(h, a, p ? p.home_logo : f.home.logo, p ? p.away_logo : f.away.logo, live)}<span class="txt"><b>${esc(h)} v ${esc(a)}</b>
    <span class="${live ? "lose" : ""}">${sc ? esc(sc) + ", " : ""}${live ? esc((p ? minute(p) : f.clock) || "live") : sc ? "full time" : hhmm(p ? p.kickoff : f.kickoff)}</span></span></button>`;
}
// how the day is going, in words
function tally(rel) {
  const k = p => st(p) === "in" ? "in" : how(p), c = x => rel.filter(p => k(p) === x).length, left = rel.filter(p => st(p) === "").length;
  return [[c("win"), "landed"], [c("lose"), "fell"], [c("in"), "playing"], [left, "to play"]].filter(([v]) => v).map(([v, w]) => `${v} ${w}`).join(", ");
}
const WAYS = [["slip", "Build a slip", "Pick your odds", '<circle cx="62" cy="0" r="44" fill="#6a5cff"/><circle cx="34" cy="18" r="12" fill="#ffd84a"/>'], ["plan", "Follow a plan", "From small to target", '<path d="M62 0v62A62 62 0 0 1 0 0Z" fill="#ff6b5e"/><path d="M62 0v30A30 30 0 0 1 32 0Z" fill="#ffd84a"/>'],
  ["history", "Your history", "Slips you locked", '<path d="M10 0h52v14H10zM26 22h36v12H26zM42 42h20v12H42z" fill="#1fb58f"/>'], ["days", "Past results", "Any day's picks", '<path d="M62 0v52L10 0Z" fill="#ffd84a"/><circle cx="50" cy="12" r="12" fill="#6a5cff"/>']];
ACT.way = k => { if (k === "days") { go("matches"); return loadDay((DAYS.list || []).find(x => !x.preview && x.date !== T?.today)?.date || "past"); } store.set("bb-build", k); if (k === "history") settlePast(); go("build"); };

function ticketCap(k) {
  const t = today()[k], g = group(t.legs, t.result);
  return `<button class="tk" data-act="ticket:${k}"><span class="body1"><b>${esc(title(T.tickets?.[k]?.name || k))}</b>
    <span style="display:flex;flex-wrap:wrap;gap:4px 12px">${t.legs.map(l => pair(l.home, l.away, l.home_logo, l.away_logo)).join("")}</span></span>
    <span class="stub">${pillG(g)}<span class="odds">${odd(t.odds)}</span></span></button>`;
}
ACT.ticket = k => openSheet("ticket", k);
ACT.toplan = () => { store.set("bb-build", "plan"); go("build"); };
function installCap() {
  if (NATIVE || standalone() || Date.now() - Number(store.get("bb-inst-no") || 0) < 7 * 864e5 || !(isAndroid() || isIOS())) return "";
  return `<div class="panel row" style="margin-top:22px;flex-wrap:wrap"><span style="flex:1 0 100%"><b>${isAndroid() ? "Get the app" : "Add to Home Screen"}</b><br><span class="dim" style="font-size:15px">Get an alert when a live call comes.</span></span>
    <button class="btn" data-act="inst:no" style="">Later</button>${isAndroid() ? `<a class="btn go" href="get-app" style="text-decoration:none" data-act="inst:apk">Get it</a>` : `<button class="btn go" data-act="inst:ios">Show me how</button>`}</div>`;
}
ACT.inst = a => { track("install", a); if (a === "no") { store.set("bb-inst-no", Date.now()); render(); } else if (a === "ios") openSheet("ios"); };

VIEWS.today = {render(el) {
  const B = board(), hr = Number(fmt(Date.now(), {hour: "2-digit", hour12: false})) % 24;
  const greet = hr >= 5 && hr < 12 ? "Good morning" : hr >= 12 && hr < 17 ? "Good afternoon" : hr >= 17 && hr < 22 ? "Good evening" : "Still up";
  let h = `<h1><button data-name aria-label="Change your name">${greet}${NAME() ? `, ${esc(NAME())}` : ""}</button></h1>`;
  if (!T) { el.innerHTML = h + waiting(3); return; }
  const top = lead(), call = htOpen()[0], P = plan(), tk = ["anchor", "climb"].filter(k => today()[k]?.legs?.length);
  h += top ? posterHtml(top) : `<p class="empty">${FX ? "No matches left today. The next board comes after midnight." : "Loading today's matches."}</p>`;
  if (B.note) h += `<p class="note">${esc(B.note.body ?? B.note)}</p>`;
  if (call) h += `<button class="cap" data-go="live" style="margin-top:12px"><span class="mid"><span class="st live">Live call at ${esc(call.at)}</span><span class="line1">${esc(call.options[0].label)}</span><span class="line2">${esc(call.home)} v ${esc(call.away)}</span></span><span class="odds">${odd(call.options[0].odds)}</span></button>`;
  if (P?.state === "on") { const s = curStep(P); h += `<button class="cap" data-act="toplan" style="margin-top:12px"><span class="mid"><span class="line1">Your plan</span><span class="line2">${s?.lock ? "Step " + P.steps.length : "Next step soon"}</span></span><span class="odds">${money(P.stake)}</span></button>`; }
  const when_ = x => new Date(x.p ? x.p.kickoff : x.f.kickoff), rank = x => { const s = x.p ? st(x.p) || (x.p.state === "in" ? "in" : "") : x.f.state === "pre" ? "" : x.f.state; return s === "in" ? 0 : s === "" ? 1 : 2; };
  const rest = [...allPicks().filter(p => p !== top?.p).map(p => ({p})), ...fxAll().filter(f => !fxBoard(f) && f.id !== top?.f?.id).map(f => ({f}))].sort((a, b) => rank(a) - rank(b) || !!b.p - !!a.p || when_(a) - when_(b));
  if (rest.length) h += sec("More matches", "See all", "tofx") + `<div class="minis">${rest.slice(0, 10).map(miniHtml).join("")}</div>`;
  const say = tally(allPicks()); if (say && allPicks().length > 2) h += `<p class="note">${n(allPicks().length, "pick")} today: ${say}.</p>`;
  h += sec("What next?") + `<div class="ways">${WAYS.map(([k, t, d, a]) => `<button data-act="way:${k}"><svg viewBox="0 0 62 62" aria-hidden="true">${a}</svg><b>${t}</b><span>${d}</span></button>`).join("")}</div>`;
  if (tk.length) h += sec("The Machine's tickets") + tk.map(ticketCap).join("");
  el.innerHTML = h + installCap() + `<p class="note" style="margin-top:26px;font-size:14px">18+. Picks are reads, never promises. Bet only what you can lose.</p>`;
}};
ACT.tofx = () => { MV.filter = "all"; DAYS.day = null; go("matches"); };

// a ticket, opened
SHEETS.ticket = {live: true, render(el, k) {
  const t = today()[k], meta = T?.tickets?.[k] || {name: k};
  if (!t?.legs?.length) { el.innerHTML = `<h1>${esc(title(meta.name))}</h1><p class="empty">${esc(t?.note || "Not enough matches for this ticket today.")}</p>`; return; }
  const g = group(t.legs, t.result);
  el.innerHTML = `<div class="row" style="align-items:flex-start"><div><h1 style="margin:0">${esc(title(meta.name))}</h1><div class="big" style="margin-top:8px">${odd(t.odds)}</div></div><div style="flex:none">${pillG(g)}</div></div>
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
