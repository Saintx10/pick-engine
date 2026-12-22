// LIVE: one line on where things stand, alerts, the calls (one card per match, yours first), a slip from the open
// calls, the tide of every match playing, your matches, the rest, and what just happened.
'use strict';
const LV = {all: false, rest: false};
ACT.lall = () => { LV.all = !LV.all; render(); };
ACT.lrest = () => { LV.rest = !LV.rest; render(); };
ACT.lbuild = v => {
  if (v === "lock") { const o = lbuilt?.options?.at(-1); const b = $("[data-act='lbuild:lock']");
    if (o && armed(b)) { lockNow(o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]), "live"); lbuilt = null; store.set("bb-build", "slip"); go("build"); } return; }
  lwant = v; store.set("bb-ltarget", v); lbuilt = liveSlip(parseFloat(v)); render();
};
const tideOf = id => (board().tides || []).find(x => String(x.fixture_id) === String(id));
// which way a game flows (toward a crest) and how hot it is; no numbers
function tideBar(t, h, a, hl, al) {
  if (!t) return "";
  const w = Math.round(Math.min(1, Math.abs(t.tide)) * 50), hot = t.heat >= 1.4 ? 1 : t.heat <= 0.5 ? .35 : .7;
  return `<div class="row" style="gap:8px;margin:12px 0 4px">${crestS(hl, h, "s")}<div style="flex:1;position:relative;height:10px;border-radius:3px;background:var(--glass2);${kit(h, a)}">
    <i style="position:absolute;top:0;bottom:0;${t.tide >= 0 ? "right:50%" : "left:50%"};width:${w}%;border-radius:3px;background:var(--${t.tide >= 0 ? "h" : "a"});opacity:${hot};box-shadow:0 0 0 1px var(--dim);transition:width .8s var(--ease)"></i>
    <b style="position:absolute;left:50%;top:-3px;width:2px;height:16px;background:var(--dim)"></b></div>${crestS(al, a, "s")}</div>`;
}
function callCard(c) {
  const top = c.options[0], l = findLeg(legKey(c.fixture_id, "ht-" + top.id)) || top, hw = how(l), s = st(l);
  const tag = c.open ? `<span class="st live">Open, ${n(c.left || 1, "minute")} left</span>` : s === "in" ? `<span class="st live">${esc(l.minute || "Live")}</span>` : hw ? `<span class="st ${hw}">${nice(st(l) === "in" ? word(l) : WORD[hw] || word(l))}</span>` : "";
  return `<div class="panel" style="${c.open ? "border-color:var(--sig)" : hw ? `border-color:var(--${hw === "void" ? "dim" : hw})` : ""}">
    <div>${tag}</div><div style="display:grid;gap:8px;margin:12px 0 14px">${[[c.home, c.home_logo, 0], [c.away, c.away_logo, 1]].map(([nm, lg, i]) => `<span class="tm">${crestS(lg, nm)}<span>${esc(nm)}</span><b>${esc(String(l.score || c.ht || "").split("-")[i] ?? "")}</b></span>`).join("")}</div>
    ${tideBar(tideOf(c.fixture_id), c.home, c.away, c.home_logo, c.away_logo)}
    <p class="dim" style="font-size:15px;margin-top:8px">${esc(c.read)}</p>
    <div class="row" style="margin-top:12px"><span class="line1" style="white-space:normal">${esc(top.label)}</span><span class="odds sig" style="flex:none">${odd(top.odds)}</span><span style="flex:none">${addBtn(c.fixture_id, "ht-" + top.id)}</span></div></div>`;
}
function liveBuilder() {
  const o = lbuilt?.options?.at(-1);
  return sec("Slip from open calls") + `<div class="chips">${["1.5", "2", "3", "5"].map(v => `<button data-act="lbuild:${v}" class="${lbuilt && lwant === v ? "on" : ""}">${odd(v)}</button>`).join("")}</div>
    ${lbuilt?.say ? `<p class="note">${esc(lbuilt.say)}</p>` : ""}
    ${o ? o.legs.map(c => `<div class="cap" style="min-height:58px">${pair(c.c.home, c.c.away, c.c.home_logo, c.c.away_logo)}<span class="mid"><span class="line1">${esc(c.o.label)}</span><span class="line2">${esc(c.c.home)} v ${esc(c.c.away)}, ${esc(c.c.at)}</span></span><span class="odds">${odd(c.odds)}</span></div>`).join("")
      + `<div class="row" style="margin-top:14px"><span class="big" style="font-size:34px">${odd(o.tot)}</span><button class="btn go" data-act="lbuild:lock" style="flex:none">Lock slip</button></div>` : ""}`;
}
VIEWS.live = {render(el) {
  const all = HT(), open = htOpen(), playing = allPicks().filter(p => st(p) === "in"), LR = T?.live_record;
  const took = c => holds({fixture_id: c.fixture_id, id: "ht-" + c.options[0].id}), calls = [...all.filter(took), ...all.filter(c => !took(c))];
  let h = `<h1>Live</h1><div class="row" style="gap:12px"><span class="big sig" style="flex:none">${counter("lplay", playing.length)}</span>
    <span>${playing.length === 1 ? "pick" : "picks"} playing now${open.length ? `, <b class="sig">${n(open.length, "call")} open</b>` : all.length ? `, ${n(all.length, "call")} today` : ""}</span></div>
    ${LR && LR.landed + LR.fell ? `<p class="t" style="margin-top:10px">${LR.landed} of ${LR.landed + LR.fell} live calls landed this month</p>` : ""}`;
  if (!pushIsOn() && pushReady() && Notification.permission !== "denied") h += `<button class="btn wide" data-notify style="margin-top:16px">Alert me when a call comes</button>`;
  else if (!pushIsOn() && isIOS() && !standalone()) h += `<p class="note">On iPhone, add Blackbox to your Home Screen to get alerts.</p>`;
  if (!T) { el.innerHTML = h + waiting(3); return; }
  if (calls.length) h += sec("Calls", open.length ? open.length + " open" : all.length) + (LV.all ? calls : calls.slice(0, 5)).map(callCard).join("")
    + (calls.length > 5 ? `<button class="btn wide" data-act="lall" style="margin-top:12px">${LV.all ? "Fewer" : `All ${calls.length} calls`}</button>` : "");
  else h += `<p class="empty" style="margin-top:20px">${playing.length ? "Reading every game minute by minute. When one turns, it calls it." : "Live calls start once a match on the board kicks off."}</p>`;
  if (open.length > 1) h += liveBuilder();
  const soon = allPicks().filter(p => st(p) === "" && new Date(p.kickoff) > Date.now()).sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff));
  if (!playing.length && soon.length) h += sec("Up next") + picksList(soon.slice(0, 4));
  const flow = playing.filter(p => tideOf(p.fixture_id));
  if (flow.length) h += sec("Who's on top", "") + flow.map(p => `<button class="cap" data-match="${p.fixture_id}" style="display:block">
    <span class="row"><span class="line1">${esc(p.home)} <b class="num">${esc(p.score || "0-0")}</b> ${esc(p.away)}</span><span class="t sig" style="flex:none;text-align:right">${esc(minute(p) || "Live")}</span></span>${tideBar(tideOf(p.fixture_id), p.home, p.away, p.home_logo, p.away_logo)}</button>`).join("");
  const mine = playing.filter(holds), rest = playing.filter(p => !holds(p));
  if (mine.length) h += sec("Your matches", mine.length) + picksList(mine);
  if (rest.length) h += `<button class="btn wide" data-act="lrest" style="margin-top:16px">${LV.rest ? "Hide" : "Show"} ${mine.length ? "other " : ""}matches playing (${rest.length})</button>` + (LV.rest ? `<div style="margin-top:12px">${picksList(rest)}</div>` : "");
  if (FEED.length) h += sec("Just now") + FEED.slice(0, 5).map(f => `<div class="row" style="padding:10px 4px;border-bottom:1px solid var(--edge);font-size:14px">
    <b class="${f.cls === "live" ? "sig" : f.cls}" style="flex:none;min-width:84px">${esc(nice(f.head))}</b><span class="dim" style="flex:3">${esc(f.line)}</span><span class="t" style="flex:none">${hhmm(f.at)}</span></div>`).join("");
  el.innerHTML = h;
}};
