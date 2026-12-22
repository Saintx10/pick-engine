// BUILD: SLIP (what you're putting together, ask for one by fixtures and odds, locked today), PLAN, HISTORY.
'use strict';
let built = null, wanted = store.get("bb-target") || "", wantN = Number(store.get("bb-n")) || 0;
const btab = () => ["slip", "plan", "history"].includes(store.get("bb-build")) ? store.get("bb-build") : "slip";
ACT.btab = v => { store.set("bb-build", v); if (v === "history") settlePast(); render(); };
HOOKS.history = () => screen === "build" && btab() === "history" && render();
const ASKS = [[10, 100], [3, 10], [5, 1.5], [0, 5], [2, 3]];

// one leg as a row: crests, what, the match and its state, odds, and a way off
const legRow = (l, end = "") => `<div class="cap ${st(l) === "in" ? "live" : how(l)}" style="min-height:62px">${pair(l.home, l.away, l.home_logo, l.away_logo)}
  <span class="mid"><span class="line1">${esc(said(l))}</span><span class="line2">${esc(l.home)} v ${esc(l.away)}, ${when(l)}</span></span>
  <span class="end"><span class="odds">${odd(l.odds)}</span>${stTag(l)}</span>${end}</div>`;
const total = (legs, g) => `<div class="row" style="margin:16px 4px 12px"><span><span class="t">${n(legs.length, "pick")}</span><span class="big" style="display:block;margin-top:4px">${counter("tot" + legs.length, tot(legs), 2)}</span></span>${g ? `<span style="flex:none">${pillG(g)}</span>` : ""}</div>`;

// ------------------------------------------------------------ ask for a slip: fixtures and odds
function runBuild(v) {
  const ask = readAsk(v); if (ask.n) wantN = ask.n;
  wanted = Number.isFinite(ask.target) ? String(ask.target) : String(v).trim(); store.set("bb-target", wanted); store.set("bb-n", wantN);
  built = slipFor(parseFloat(wanted), allPicks(), Date.now(), wantN); track("slip_build", `${wantN}|${wanted}`); render();
}
ACT.fxn = d => { wantN = Math.min(20, Math.max(0, wantN + Number(d))); store.set("bb-n", wantN); const el = $("#fxn"); if (el) { el.textContent = wantN || "Any"; el.animate?.([{transform: "scale(1.25)"}, {transform: "none"}], 250); } };
ACT.ask = v => { if (v === "go") return runBuild($("#tgt")?.value || ""); const [k, t] = v.split("|"); wantN = Number(k); runBuild(t); };
ACT.askgo = v => runBuild(v);
ACT.built = (v, el) => {
  const o = built?.options?.[0]; if (!o) return;
  if (v === "use") { saveSlip(o.legs.map(c => c.key)); built = null; toast("On your slip. Change it as you like."); render(); }
  if (v === "lock" && armed(el)) { lockNow(o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]), "built"); built = null; render(); }
};
function askBox() {
  const o = built?.options?.[0];
  return `<div class="panel"><h2 class="odds">Build me a slip</h2>
    <div class="row" style="margin-top:14px;align-items:flex-start"><div><p class="t">Fixtures</p><div class="row" style="margin-top:8px;gap:4px">
        <button class="add" data-act="fxn:-1" aria-label="Fewer fixtures"><span>−</span></button><b class="big" id="fxn" aria-live="polite" style="font-size:34px;text-align:center">${wantN || "Any"}</b><button class="add" data-act="fxn:1" aria-label="More fixtures"><span>+</span></button></div></div>
      <div><p class="t">Total odds</p><input class="field" id="tgt" inputmode="decimal" placeholder="10" value="${esc(wanted)}" data-enter="askgo" aria-label="Total odds" style="margin-top:8px;text-align:center;font-size:26px"></div></div>
    <button class="btn go wide" data-act="ask:go" style="margin-top:16px">Build slip</button>
    <div class="chips" style="margin-top:12px">${ASKS.map(([k, v]) => `<button data-act="ask:${k}|${v}" class="${built && wantN === k && parseFloat(wanted) === v ? "on" : ""}">${k ? n(k, "fixture") + ", " : ""}${v} odds</button>`).join("")}</div>
    ${built?.say ? `<p class="note">${esc(built.say)}</p>` : ""}
    ${o ? `<div style="margin-top:12px">${o.legs.map(c => legRow(c.leg)).join("")}</div>${total(o.legs.map(c => c.leg))}
      <div class="row"><button class="btn" data-act="built:use">Edit slip</button><button class="btn go" data-act="built:lock">Lock slip</button></div>` : ""}</div>`;
}
// ------------------------------------------------------------ the slip in hand, and the ones locked today
ACT.slip = (v, el) => {
  if (v === "clear") { saveSlip([]); render(); }
  if (v === "lock" && armed(el)) { lockNow(slip().map(k => [k, findLeg(k)]).filter(x => x[1]), "hand"); saveSlip([]); render(); }
  if (v === "share") { const legs = slip().map(findLeg).filter(Boolean); shareKeys(slipText(legs), slip(), boardDate()); }
};
ACT.lshare = id => { const x = locks().find(y => y.id === id); if (x) shareKeys(slipText(x.legs), x.legs.map(l => l.key), x.date, x.code); };
function lockedCard(x, i) {
  const legs = x.legs.map(nowLeg), g = group(legs, null);
  return `<details class="panel" style="display:block"><summary style="list-style:none;cursor:pointer" class="row"><span><span class="t">Slip ${i + 1}, locked ${hhmm(x.at)}</span>
    <span class="odds" style="display:block;margin-top:6px;font-size:34px">${odd(tot(legs))}</span></span><span style="flex:none;display:flex;gap:8px;align-items:center">${pillG(g)}</span></summary>
    <div style="display:flex;gap:4px;margin:12px 0">${legs.map(l => `<i style="flex:1;height:8px;border-radius:2px;background:var(--${how(l) === "win" ? "win" : how(l) === "lose" ? "lose" : st(l) === "in" ? "sig" : "glass2"})"></i>`).join("")}</div>
    ${legs.map(l => legRow(l)).join("")}<button class="btn wide" data-act="lshare:${x.id}" style="margin-top:12px">Share this slip</button></details>`;
}
function slipTab() {
  keepResults();
  const legs = slip().map(k => [k, findLeg(k)]).filter(x => x[1]), L = todayLocks();
  let h = "";
  if (legs.length) { const ls = legs.map(x => x[1]);
    h += `<div class="panel" style="border-color:var(--sig)"><h2 class="odds">Your slip</h2>${total(ls, group(ls, null))}
      ${legs.map(([k, l]) => legRow(l, `<button class="add in" data-add="${esc(k)}" aria-label="Take off my slip"><span>+</span></button>`)).join("")}
      <div class="row" style="margin-top:14px"><button class="btn" data-act="slip:clear">Clear</button><button class="btn" data-act="slip:share">Share</button><button class="btn go" data-act="slip:lock">Lock slip</button></div></div>`; }
  h += `<div style="margin-top:${legs.length ? 12 : 0}px">${askBox()}</div>`;
  if (!legs.length) h += `<p class="note">To build one by hand, tap + on any pick.</p>`;
  if (L.length) h += sec("Locked today", L.length) + L.map(lockedCard).join("");
  if (T?.pulse?.slips) h += `<p class="note" style="text-align:center">${n(T.pulse.slips, "slip")} locked across Blackbox today.</p>`;
  return h;
}
// ------------------------------------------------------------ history: past locked slips, kept 60 days on this phone
function historyTab() {
  const past = locks().filter(x => x.date !== boardDate()).sort((a, b) => b.at - a.at);
  if (!past.length) return `<p class="empty">No past slips yet. A slip you lock today shows here tomorrow.</p>`;
  const done = past.filter(x => x.legs.every(l => l.result)), won = done.filter(x => group(x.legs, null).cls === "win").length, lost = done.filter(x => group(x.legs, null).cls === "lose").length;
  let h = `<div class="row eq" style="text-align:center">${[["Slips", past.length, ""], ["Landed", won, "win"], ["Fell", lost, "lose"]].map(([k, v, c]) => `<div class="panel"><b class="big ${c}" style="font-size:32px">${counter("h" + k, v)}</b><p class="t" style="margin-top:6px">${k}</p></div>`).join("")}</div>`;
  for (const d of [...new Set(past.map(x => x.date))])
    h += sec(fmt(d + "T12:00:00Z", {weekday: "short", day: "numeric", month: "short"})) + past.filter(x => x.date === d).map(x => {
      const g = group(x.legs, null), open = x.legs.some(l => !l.result);
      return `<details class="panel" style="display:block"><summary style="list-style:none;cursor:pointer" class="row"><span><span class="t">${n(x.legs.length, "pick")}, locked ${hhmm(x.at)}</span><span class="odds" style="display:block;margin-top:6px">${odd(tot(x.legs))}</span></span>
        <span style="flex:none">${open ? `<span class="st">No result yet</span>` : pillG(g)}</span></summary><div style="margin-top:12px">${x.legs.map(l => legRow({...l, state: "post", standing: l.result})).join("")}</div></details>`; }).join("");
  return h + `<p class="note" style="text-align:center">Kept on this phone for 60 days.</p>`;
}
VIEWS.build = {render(el) {
  const t = btab();
  el.innerHTML = `<h1>Slips</h1><div class="seg">${[["slip", "Slip"], ["plan", "Plan"], ["history", "History"]].map(([k, v]) => `<button data-act="btab:${k}" class="${t === k ? "on" : ""}">${v}</button>`).join("")}</div>`
    + (t === "slip" ? slipTab() : t === "plan" ? planHtml() : historyTab());
}};
// ------------------------------------------------------------ a slip sent to you (#s= link or #c= code)
SHEETS.friend = {render(el) {
  const legs = (friend?.keys || []).map(findLeg).filter(Boolean), gone = (friend?.keys || []).length - legs.length;
  if (!legs.length) { el.innerHTML = `<h1>A slip for you</h1><p class="empty">${friend?.date && friend.date !== boardDate() ? `This slip was for ${esc(fmt(friend.date + "T12:00:00Z", {weekday: "long", day: "numeric", month: "long"}))}.` : "Its picks aren't on today's board any more."}</p>`; return; }
  el.innerHTML = `<h1>A slip for you</h1>${total(legs, group(legs, null))}${legs.map(l => legRow(l)).join("")}
    ${gone ? `<p class="note">${n(gone, "pick")} from it ${gone === 1 ? "isn't" : "aren't"} on today's board any more.</p>` : ""}
    <div class="row" style="margin-top:16px"><button class="btn" data-act="friend:add">Add to my slip</button><button class="btn go" data-act="friend:lock">Lock slip</button></div>`;
}};
ACT.friend = (v, el) => {
  const ks = (friend?.keys || []).filter(k => findLeg(k));
  if (v === "add") { saveSlip([...new Set([...slip(), ...ks])]); friend = null; closeSheet(); store.set("bb-build", "slip"); go("build"); }
  if (v === "lock" && armed(el)) { lockNow(ks.map(k => [k, findLeg(k)]), "friend"); friend = null; closeSheet(); store.set("bb-build", "slip"); go("build"); }
};
