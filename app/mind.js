// CORE (a sheet from the orb): the people using Blackbox and the five agents (/api/mind, counts only), then this
// phone's own controls: name, alerts, colour, light or dark, install, share, and how it works in short folds.
'use strict';
let MIND = null, mindAt = 0;
async function loadMind() {
  if (Date.now() - mindAt < 60e3) return; mindAt = Date.now();
  const m = await get("api/mind"); if (m?.agents) { MIND = m; const s = $("#sheet"); if (s?.dataset.sheet === "core") drawSheet(s); }
}
const HOW = [
  ["The board", "Each night it tells every match's story from 30 seasons of memory, plays it out thousands of times, and calls only what the price hasn't seen. One answer and one score a match."],
  ["The price", "A real bookmaker's price, 1.30 or more: SportyBet, then BetKing, then the European books. Its own price only when no book has one, and it says so."],
  ["Learning", "Each morning it puts every story next to what happened and reweights what it reads."],
  ["Live", "During matches it reads where each game is heading. When one turns, it calls it and your phone buzzes."],
  ["Finch", "A separate statistician. It only uses prices it can show are wrong by more than they cost, and keeps its record open."],
  ["Privacy", "No account. Your name, slips and history stay on this phone."]];
const ago = t => { const m = Math.round((Date.now() - t) / 60e3); return m < 1 ? "now" : m < 60 ? m + "m" : Math.round(m / 60) + "h"; };
const setRow = (lab, val, attr) => `<button class="cap" ${attr} style="min-height:54px"><span class="mid"><span class="line1">${lab}</span></span><span class="t" style="flex:none">${val}</span></button>`;
ACT.shareapp = () => share("Blackbox: tonight's football, read by THE MACHINE.");
SHEETS.core = {live: true, render(el) {
  loadMind();
  let h = `<h1>Settings and about</h1>`;
  const pushOnNow = pushIsOn(), inst = !NATIVE && !standalone() && (isAndroid() || isIOS());
  h += sec("Your settings") + setRow("Name", esc(NAME() || "Set"), "data-name") + setRow("Live call alerts", pushOnNow ? "On" : "Turn on", pushOnNow ? "" : "data-notify")
    + (inst ? isAndroid() ? `<a class="cap" href="get-app" style="min-height:54px"><span class="mid"><span class="line1">Get the app</span></span><span class="t" style="flex:none">Open</span></a>` : setRow("Add to Home Screen", "Open", 'data-act="inst:ios"') : "")
    + setRow("Share Blackbox", "Open", 'data-act="shareapp"');
  h += sec("Button colour") + `<div class="row" style="gap:18px;margin:6px 5px 18px">${Object.entries(SIGNALS).map(([k, v]) => [k, v[document.documentElement.dataset.theme === "dark" ? 1 : 0]]).map(([k, c]) => `<button data-signal-set="${k}" aria-label="${{house: "Blackbox", ember: "Orange", aurora: "Teal", nova: "Pink"}[k]}" aria-pressed="${signal() === k}" style="flex:none;width:46px;height:46px;border-radius:50%;
      background:${c};box-shadow:${signal() === k ? `0 0 0 3px var(--night),0 0 0 4.5px var(--ink),0 0 0 4.5px var(--ink)` : "none"};transition:box-shadow .3s var(--ease)"></button>`).join("")}</div>
    <div class="seg" style="margin-top:16px">${[["system", "System"], ["light", "Light"], ["dark", "Dark"]].map(([k, t]) => `<button data-theme-set="${k}" class="${theme() === k ? "on" : ""}">${t}</button>`).join("")}</div>`;
  h += sec("How it works") + HOW.map(([t, p]) => `<details class="cap" style="display:block"><summary style="list-style:none;cursor:pointer" class="line1">${t}</summary><p class="dim" style="font-size:15px;margin-top:8px">${p}</p></details>`).join("");
  h += sec("Who's here");
  if (!MIND) h += scan(3);
  else {
    const P = MIND.people || {}, C = MIND.crew || {}, L = MIND.lexicon;
    h += `<div class="row eq" style="text-align:center">${[["Today", P.today], ["This week", P.week], ["Alerts on", P.alerts_on]].map(([k, v]) =>
      `<div class="panel"><b class="big" style="font-size:30px">${counter("m" + k, Number(v) || 0)}</b><p class="t" style="margin-top:6px">${k}</p></div>`).join("")}</div>
      <p class="t" style="text-align:center;margin-top:10px">${Number(P.all) || 0} phones so far, ${Number(P.installed) || 0} with the app. ${n(Number(P.slips_today) || 0, "slip")} locked today.</p>`;
    h += sec("The agents", L ? `${(L.words || 0) + (L.team || 0) + (L.league || 0)} words known` : "") + MIND.agents.map(a => { const m = (C[a.key]?.memory || [])[0];
      return `<details class="cap" style="display:block"><summary class="row" style="list-style:none;cursor:pointer;gap:12px">
        <i style="flex:none;width:7px;height:7px;border-radius:50%;background:var(--${a.state === "fault" ? "lose" : a.state === "watch" ? "sig" : "win"})"></i>
        <span class="mid"><span class="line1">${esc(a.name)}</span><span class="line2">${esc(a.role)}</span></span><span class="t" style="flex:none">${m ? ago(m.at) : ""}</span></summary>
        <p class="dim" style="font-size:15px;margin-top:10px">${esc(m?.text || a.now || "Quiet for now.")}</p></details>`; }).join("");
  }
  el.innerHTML = h + `<p class="note" style="text-align:center;margin-top:20px">Bet only what you can lose. Picks are reads, never promises.</p>`;
}};
