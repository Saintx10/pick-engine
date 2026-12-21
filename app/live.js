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
  return `<div class="row" style="gap:8px;margin:12px 0 4px">${crestS(hl, h, "s")}<div style="flex:1;position:relative;height:6px;border-radius:9px;background:var(--glass2)">
    <i style="position:absolute;top:0;bottom:0;${t.tide >= 0 ? "right:50%" : "left:50%"};width:${w}%;border-radius:9px;background:var(--sig);opacity:${hot};transition:width .8s var(--ease)"></i>
    <b style="position:absolute;left:50%;top:-3px;width:2px;height:12px;background:var(--dim)"></b></div>${crestS(al, a, "s")}</div>`;
}
function callCard(c) {
  const top = c.options[0], l = findLeg(legKey(c.fixture_id, "ht-" + top.id)) || top, hw = how(l), s = st(l);
  const tag = c.open ? `<span class="st live">Open · ${c.left || 1} min</span>` : s === "in" ? `<span class="st live">${esc(l.minute || "Live")}</span>` : hw ? `<span class="st ${hw}">${WORD[hw] || word(l)}</span>` : "";
  return `<div class="panel ${c.open ? "cap live" : ""}" style="display:block;${hw && !c.open ? `border-color:var(--${hw === "void" ? "dim" : hw})` : ""}">
    <div>${tag}</div><div class="vs line1" style="margin-top:10px;white-space:normal">${crestS(c.home_logo, c.home)}${esc(c.home)} <b class="num sig" style="margin:0 4px;white-space:nowrap">${esc(l.score || c.ht || "")}</b> ${crestS(c.away_logo, c.away)}${esc(c.away)}</div>
    ${tideBar(tideOf(c.fixture_id), c.home, c.away, c.home_logo, c.away_logo)}
    <p class="dim" style="font-size:14px;margin-top:8px">${esc(c.read)}</p>
    <div class="row" style="margin-top:12px"><span class="line1" style="white-space:normal">${esc(top.label)}</span><span class="odds sig" style="flex:none">${odd(top.odds)}</span><span style="flex:none">${addBtn(c.fixture_id, "ht-" + top.id)}</span></div></div>`;
}
function liveBuilder() {
  const o = lbuilt?.options?.at(-1);
  return sec("One slip from the open calls") + `<div class="chips">${["1.5", "2", "3", "5"].map(v => `<button data-act="lbuild:${v}" class="${lbuilt && lwant === v ? "on" : ""}">${odd(v)}</button>`).join("")}</div>
    ${lbuilt?.say ? `<p class="note">${esc(lbuilt.say)}</p>` : ""}
    ${o ? o.legs.map(c => `<div class="cap" style="min-height:58px">${pair(c.c.home, c.c.away, c.c.home_logo, c.c.away_logo)}<span class="mid"><span class="line1">${esc(c.o.label)}</span><span class="line2">${esc(c.c.home)} v ${esc(c.c.away)} · ${esc(c.c.at)}</span></span><span class="odds" style="font-size:17px">${odd(c.odds)}</span></div>`).join("")
      + `<div class="row" style="margin-top:14px"><span class="big" style="font-size:34px">${odd(o.tot)}</span><button class="btn go" data-act="lbuild:lock" style="flex:none">Lock it</button></div>` : ""}`;
}
VIEWS.live = {render(el) {
  const all = HT(), open = htOpen(), playing = allPicks().filter(p => st(p) === "in"), LR = T?.live_record;
  const took = c => holds({fixture_id: c.fixture_id, id: "ht-" + c.options[0].id}), calls = [...all.filter(took), ...all.filter(c => !took(c))];
  let h = `<h1>Live</h1><div class="row" style="align-items:baseline"><span class="big sig" style="flex:none">${counter("lplay", playing.length)}</span>
    <span class="dim">${playing.length === 1 ? "match" : "matches"} playing${open.length ? ` · <b class="sig">${n(open.length, "call")} open</b>` : all.length ? ` · ${n(all.length, "call")} today` : ""}</span></div>
    ${LR && LR.landed + LR.fell ? `<p class="t" style="margin-top:10px">This month: ${LR.landed} of ${LR.landed + LR.fell} calls landed</p>` : ""}`;
  if (!pushIsOn() && pushReady() && Notification.permission !== "denied") h += `<button class="btn wide" data-notify style="margin-top:18px">Tell me when a call comes</button>`;
  else if (!pushIsOn() && isIOS() && !standalone()) h += `<p class="note">On iPhone, add Blackbox to your Home Screen to get alerts.</p>`;
  if (!T) { el.innerHTML = h + scan(3); return; }
  if (calls.length) h += sec("Calls", open.length ? open.length + " open" : all.length) + (LV.all ? calls : calls.slice(0, 5)).map(callCard).join("")
    + (calls.length > 5 ? `<button class="btn wide" data-act="lall" style="margin-top:12px">${LV.all ? "Fewer" : `All ${calls.length} calls`}</button>` : "");
  else h += `<p class="empty">${playing.length ? "Reading every game minute by minute. When one turns, it calls it." : "Nothing on yet. Reading starts at the first kickoff."}</p>`;
  if (open.length > 1) h += liveBuilder();
  const flow = playing.filter(p => tideOf(p.fixture_id));
  if (flow.length) h += sec("The tide", flow.length) + flow.map(p => `<button class="cap" data-match="${p.fixture_id}" style="display:block">
    <span class="row"><span class="line1">${esc(p.home)} <b class="num">${esc(p.score || "0-0")}</b> ${esc(p.away)}</span><span class="t sig" style="flex:none;text-align:right">${esc(minute(p) || "LIVE")}</span></span>${tideBar(tideOf(p.fixture_id), p.home, p.away, p.home_logo, p.away_logo)}</button>`).join("");
  const mine = playing.filter(holds), rest = playing.filter(p => !holds(p));
  if (mine.length) h += sec("Your matches", mine.length) + mine.map(pickCap).join("");
  if (rest.length) h += `<button class="btn wide" data-act="lrest" style="margin-top:16px">${LV.rest ? "Hide" : "Show"} ${mine.length ? "other " : ""}board matches (${rest.length})</button>` + (LV.rest ? rest.map(pickCap).join("") : "");
  if (FEED.length) h += sec("Just now") + FEED.slice(0, 5).map(f => `<div class="row" style="padding:10px 4px;border-bottom:1px solid var(--edge);font-size:14px">
    <b class="${f.cls === "live" ? "sig" : f.cls}" style="flex:none;min-width:84px">${esc(f.head)}</b><span class="dim" style="flex:3">${esc(f.line)}</span><span class="t" style="flex:none">${hhmm(f.at)}</span></div>`).join("");
  el.innerHTML = h;
}};
