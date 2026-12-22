// TODAY: the dial (orbit.js), Kemi's line, then what else there is as plain lines: a live call, the plan, the tickets,
// the lists. Everything about a match is on the dial or one tap behind it.
'use strict';
const nextOf = a => a.filter(x => x.kickoff && new Date(x.kickoff) > Date.now()).sort((x, y) => new Date(x.kickoff) - new Date(y.kickoff))[0];
function clockTo(iso) {
  const ms = Math.max(0, new Date(iso) - Date.now()), h = Math.floor(ms / 36e5), m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
  return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}
setInterval(() => { const el = $("#cd"); if (el) el.textContent = clockTo(el.dataset.at); }, 1000);
// where the dial starts: one of yours playing, any pick playing, the next pick, then the next match anywhere
function firstKey() {
  const ps = allPicks(), on = ps.filter(p => st(p) === "in" || p.state === "in"), p = on.find(holds) || on[0] || nextOf(board().relevant) || nextOf(ps);
  if (p) return "p" + p.fixture_id;
  const all = fxAll(), f = all.find(x => x.state === "in") || nextOf(all.filter(x => x.state === "pre")); return f ? "f" + f.id : "";
}
const hues = (h, a) => pairHues(h, a).map(rgb);
const mins = m => { const v = parseInt(m); return v ? Math.min(1, v / 90) : /ht|half/i.test(m || "") ? .5 : .02; };
function pickItem(p) {
  const s = st(p), live = s === "in" || p.state === "in", sc = s !== "" ? p.score || p.final_score || "" : "", lean = board().irrelevant.includes(p), nm = `${p.home} v ${p.away}`;
  return {key: "p" + p.fixture_id, at: p.kickoff, open: ["match", p.fixture_id], pick: true, hue: hues(p.home, p.away), part: live ? mins(minute(p)) : 1, cls: live ? "live" : s,
    say: `${nm}, ${sc || hhmm(p.kickoff)}`, crests: pair(p.home, p.away, p.home_logo, p.away_logo),
    core: (sc || live ? `<b>${esc(sc || "0-0")}</b>` : countNow(p.kickoff)) + `<span class="vsn">${esc(p.home)}<br>${esc(p.away)}</span>` + (live ? `<small class="sig">${esc(minute(p) || "Live")}</small>` : `<small>${sc ? "Full time" : hhmm(p.kickoff)}</small>`),
    foot: `<p class="t">${lean ? "A lean, not a call" : "The pick"}</p><p class="say">${esc(said(p))}</p><div class="go2"><span class="odds">${odd(p.odds)}</span><span class="t">${p.book ? esc(p.book) : "The Machine's own price"}</span>${s !== "" ? goingTag(p) : p.id ? addBtn(p.fixture_id, p.id) : ""}</div>`};
}
function fxItem(f) {
  const live = f.state === "in", sc = fxScore(f), h = f.home.name, a = f.away.name;
  return {key: "f" + f.id, at: f.kickoff, open: ["fx", f.id], hue: hues(h, a), part: live ? mins(f.clock) : 1, cls: live ? "live" : "", say: `${h} v ${a}, ${sc || hhmm(f.kickoff)}`, crests: pair(h, a, f.home.logo, f.away.logo),
    core: (sc ? `<b>${esc(sc)}</b>` : countNow(f.kickoff)) + `<span class="vsn">${esc(h)}<br>${esc(a)}</span><small class="${live ? "sig" : ""}">${live ? esc(f.clock || "Live") : f.state === "post" ? "Full time" : hhmm(f.kickoff)}</small>`,
    foot: `<p class="t">${esc(f.league || "")}</p><p class="say dim">No pick on this one</p>`};
}
const countNow = iso => new Date(iso) - Date.now() < 864e5 ? `<b id="cd" data-at="${esc(iso)}">${clockTo(iso)}</b>` : `<b>${hhmm(iso)}</b>`;
function dayItems() {
  const ps = allPicks().map(pickItem), fs = fxAll().filter(f => !fxBoard(f));
  return [...ps, ...(ps.length + fs.length <= 30 ? fs.map(fxItem) : [])].sort((a, b) => new Date(a.at) - new Date(b.at));
}
// how the day is going, in words
function tally(rel) {
  const k = p => st(p) === "in" ? "in" : how(p), c = x => rel.filter(p => k(p) === x).length, left = rel.filter(p => st(p) === "").length;
  return [[c("win"), "landed"], [c("lose"), "fell"], [c("in"), "playing"], [left, "to play"]].filter(([v]) => v).map(([v, w]) => `${v} ${w}`).join(", ");
}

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
  const hi = `<h1 class="hi"><button data-name aria-label="Change your name">${greet}${NAME() ? `, ${esc(NAME())}` : ""}</button></h1>`, slot = `<div id="dial"></div>`;
  if (!T && DOWN) { el.innerHTML = hi + waiting(0); return; }
  const items = T ? dayItems() : [];
  let h = "";
  if (T) {
    const say = tally(allPicks()), call = htOpen()[0], P = plan(), tk = ["anchor", "climb"].filter(k => today()[k]?.legs?.length), all = fxAll().length;
    if (!items.length) h += `<p class="empty" style="text-align:center;margin:0 auto">${FX ? "No matches today. The next board comes after midnight." : "Reading today's matches."}</p>`;
    if (B.note) h += `<p class="note" style="text-align:center;margin:18px auto 0">${esc(B.note.body ?? B.note)}</p>`;
    h += `<div style="margin-top:26px;border-top:1px solid var(--edge)">`;
    if (call) h += `<button class="cap" data-go="live"><span class="mid"><span class="t sig">Live call at ${esc(call.at)}</span><span class="line1">${esc(call.options[0].label)}</span><span class="line2">${esc(call.home)} v ${esc(call.away)}</span></span><span class="odds sig">${odd(call.options[0].odds)}</span></button>`;
    if (P?.state === "on") { const s = curStep(P); h += `<button class="cap" data-act="toplan"><span class="mid"><span class="line1">Your plan</span><span class="line2">${s?.lock ? "Step " + P.steps.length : "Next step soon"}</span></span><span class="odds">${money(P.stake)}</span></button>`; }
    h += tk.map(ticketCap).join("");
    h += `<button class="cap" data-act="${B.relevant.length + B.irrelevant.length ? "toboard" : "tofx"}"><span class="mid"><span class="line1">${B.relevant.length ? n(B.relevant.length, "pick") : B.irrelevant.length ? n(B.irrelevant.length, "lean") + ", no full call" : "No picks today"}</span>${say ? `<span class="line2">${say}</span>` : ""}</span><span class="t">See list</span></button>`;
    if (all) h += `<button class="cap" data-act="tofx"><span class="mid"><span class="line1">${n(all, "match", "matches")} today</span></span><span class="t">See all</span></button>`;
    h += `</div>` + installCap() + `<p class="note" style="margin-top:26px;font-size:14px">18+. Picks are reads, never promises. Bet only what you can lose.</p>`;
  }
  el.innerHTML = hi + slot + h;
  $("#dial").replaceWith(Orbit.el, Orbit.foot); Orbit.set(items, firstKey());
  if (T && FX && !items.length) Orbit.el.remove();
}};
ACT.tofx = () => { MV.side = "all"; go("matches"); };
ACT.toboard = () => { MV.side = "board"; go("matches"); };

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
