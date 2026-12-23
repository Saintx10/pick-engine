// LIVE: the matches being played (the bolt leans towards the side under pressure), the calls the Machine makes in play, a
// slip from the open ones, and what just happened.
'use strict';
const LV = {want: "", slip: null};
const calls = () => board().halftime || [];
const callKey = c => legKey(c.fixture_id, "ht-" + c.options[0].id);
// of every set of open calls near the odds asked (one a match), the one closest above it with the fewest legs
function liveSlip(want) {
  const by = {}; for (const c of calls().filter(c => c.open)) by[c.fixture_id] = c;
  const cs = Object.values(by).slice(0, 10); let best = null;
  for (let m = 1; m < 1 << cs.length; m++) {
    const legs = cs.filter((_, i) => m >> i & 1), tot = legs.reduce((a, c) => a * c.options[0].odds, 1);
    if (tot >= want * .97 && (!best || tot < best.tot - 1e-9)) best = {legs, tot};
  }
  return best || {legs: [], most: cs.reduce((a, c) => a * c.options[0].odds, 1)};
}
ACT.lwant = v => { LV.want = v; LV.slip = liveSlip(Number(v)); render(); };
ACT.llock = () => { lockKeys(LV.slip.legs.map(callKey), "Live"); LV.want = ""; LV.slip = null; };
function callBox(c) {
  const o = c.options[0], k = callKey(c), l = findLeg(k) || o;
  return `<div class="row call2"><button data-m="${esc(c.fixture_id)}">${pair(c)}</button><span class="t"><b>${esc(o.label)}</b><small>${esc(shortName(c.home))} ${esc(l.score || c.ht || "")} ${esc(shortName(c.away))}</small></span>
    <span class="end"><span class="odds">${odd(o.odds)}</span>${c.open ? `<span class="tag in">${esc(c.left ? c.left + " min left" : "Open")}</span>` : tag(l)}</span>${c.open ? addBtn(k) : ""}${c.open && c.read ? `<p>${esc(c.read)}</p>` : ""}</div>`;
}
VIEWS.live = {render() {
  const on = playing(), open = calls().filter(c => c.open), past = calls().filter(c => !c.open), r = T?.live_record, mine = held(), s = LV.slip;
  const yours = p => [...mine].some(k => k.startsWith(p.fixture_id + "|")), soon = byKick(allPicks()).filter(p => st(p) === "" && new Date(p.kickoff) > Date.now()).slice(0, 4);
  return `<h1>${on.length ? many(on.length, "match", "matches") + " on" : "Live"}</h1>
    <p class="lead">${on.length ? "The bolt leans towards the side under pressure." : "Nothing is being played right now."}${r?.landed ? ` ${r.landed} of ${r.landed + r.fell} live calls landed in ${r.days} days.` : ""}</p>
    ${!alertsSet() ? `<button class="btn" data-act="alerts" style="margin-bottom:16px">Alert me when a call comes</button>` : ""}
    ${open.length ? `<div class="sec" style="margin-top:14px"><h2>Open calls</h2><span>act in time</span></div>${open.map(callBox).join("")}` : ""}
    ${open.length > 1 ? `<div class="panel gap"><b>Slip from open calls</b><div class="pills gap" style="padding-bottom:0">${["1.5", "2", "3", "5"].map(v => `<button data-act="lwant:${v}" class="${LV.want === v ? "on" : ""}">${v} odds</button>`).join("")}</div>
      ${s ? s.legs.length ? `<p class="gap">${s.legs.map(c => esc(c.options[0].label)).join(" + ")}</p><button class="btn go gap" data-act="llock">Lock at ${odd(s.tot)}</button>` : `<p class="note">The open calls reach ${odd(s.most)} at most.</p>` : ""}</div>` : ""}
    ${on.length ? `<div class="sec"><h2>Being played</h2></div>${on.slice().sort((a, b) => yours(b) - yours(a)).map(p => callCard(p)).join("")}` : soon.length ? `<div class="sec"><h2>Up next</h2></div>${threadOf(soon)}` : ""}
    ${past.length ? `<div class="sec"><h2>Calls today</h2><span>${many(past.length, "call")}</span></div>${past.slice(-12).reverse().map(callBox).join("")}` : ""}
    ${FEED.length ? `<div class="sec"><h2>Just now</h2></div>${FEED.slice(0, 8).map(f => `<div class="log"><small>${hhmm(f.at)}</small><span class="${f.kind}">${esc(f.text)}</span></div>`).join("")}` : ""}`;
}};
