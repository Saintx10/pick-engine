// THE WATCH: the five agents, on duty day and night (worker/mind.js): who is on, when each last made a round, what it did.
// Then the people here (counts only) and this phone's settings.
'use strict';
const JOB = {ade: "Security", kemi: "Words and stories", tunde: "Simulations", bisi: "Keeps it running", femi: "Match films and tidying"};
const ago = t => { const m = Math.round((Date.now() - t) / 6e4); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${many(Math.round(m / 60), "hour")} ago` : `${many(Math.round(m / 1440), "day")} ago`; };
const agentName = k => k[0].toUpperCase() + k.slice(1);
const alertsSet = () => store.get("bb-alerts") === "1";
const HOW = [["Where picks come from", "Every night it reads each match in our leagues, takes the bookmakers' prices as the starting point, plays the match thousands of times, and checks it against 400 real matches priced the same."],
  ["Call or lean", "A call is a likely answer at a fair price from several bookmakers, that still held when Tunde changed the numbers a little. A lean is the best answer on the match, but not one of those."],
  ["Can it be wrong?", "Yes, often. A pick that lands 6 times in 10 falls 4 times in 10. No one can remove that."],
  ["Your privacy", "No account. Your name, slips and money plan stay on this phone."]];
SHEETS.watch = {live: true, open: loadMind, title: () => "The watch", render() {
  const C = MIND?.crew, P = MIND?.people || {}, on = Object.values(C || {}).filter(a => a.on).length, th = store.get("bb-theme") || "";
  const set = (t, v, act) => `<button class="row" data-act="${act}"><span class="t"><b>${t}</b></span><span class="dim">${v}</span></button>`, ios = /iphone|ipad/i.test(navigator.userAgent);
  return `<h1>${C ? on === 5 ? "All five on duty" : `${on} of 5 on duty` : "The watch"}</h1><p class="lead">They work through the day and night, whether the app is open or not.</p>
    ${C ? Object.entries(C).map(([k, a]) => `<button class="agent" data-sheet="agent" data-arg="${k}"><span class="face">${agentName(k)[0]}</span><span><span class="vs" style="margin:0"><b style="font-size:18px">${agentName(k)}</b><span class="small" style="display:flex;align-items:center;gap:7px"><i class="pulse ${a.on ? "" : "off"}"></i>${a.last_round ? ago(a.last_round) : "off"}</span></span>
      <span class="dim small">${JOB[k]}. ${many(a.rounds_today || 0, "round")} today</span><span class="say1" style="display:block">${esc(a.memory?.[0]?.text || a.hello)}</span></span></button>`).join("") : `<div class="scan s"></div><div class="scan s"></div><div class="scan s"></div>`}
    ${P.week != null ? `<div class="sec"><h2>People here</h2></div><div class="three"><div class="fact"><span>Today</span><b>${P.today || 0}</b></div><div class="fact"><span>This week</span><b>${P.week || 0}</b></div><div class="fact"><span>Slips this week</span><b>${P.slips_week || 0}</b></div></div>` : ""}
    <div class="sec"><h2>This phone</h2></div><label class="small dim">Your name<input data-type="name" value="${esc(store.get("bb-name") || "")}" placeholder="What should we call you?" maxlength="24" autocomplete="off"></label>
    <div class="pills gap" style="padding-bottom:0">${[["", "Match my phone"], ["ink", "Dark"], ["paper", "Light"]].map(([k, t]) => `<button data-act="theme:${k}" class="${th === k ? "on" : ""}">${t}</button>`).join("")}</div>
    <div class="gap">${set("Alerts", alertsSet() ? "On" : "Off", "alerts")}
    ${!NATIVE && !standalone() ? /android/i.test(navigator.userAgent) ? `<a class="row" style="text-decoration:none" href="get-app"><span class="t"><b>Get the Android app</b></span><span class="dim">Download</span></a>` : ios ? `<div class="row"><span class="t"><b>Put it on your Home Screen</b><small style="white-space:normal">In Safari tap Share, then Add to Home Screen. Alerts need this on iPhone.</small></span></div>` : "" : ""}
    ${INSTALL ? set("Install Blackbox", "Add", "install") : ""}${set("Share Blackbox", "Send", "shareapp")}</div>
    <div class="sec"><h2>How it works</h2></div>${HOW.map(([t, w]) => `<details class="panel"><summary><b>${t}</b></summary><p class="note">${w}</p></details>`).join("")}
    <p class="note" style="text-align:center">Bet only what you can lose. 18 and over.</p>`;
}};
SHEETS.agent = {live: true, title: () => "The watch", render(k) {
  const a = MIND?.crew?.[k]; if (!a) return `<p class="empty">No word yet.</p>`;
  return `<div class="row" style="border:0"><span class="face" style="width:76px;height:76px;font-size:34px;border-radius:22px">${agentName(k)[0]}</span><span class="t"><h1 style="margin:0">${agentName(k)}</h1><span class="dim">${JOB[k]}</span></span></div>
    <p class="story" style="margin-top:8px">${esc(a.hello)}</p><div class="three" style="margin-top:20px"><div class="fact"><span>Last round</span><b style="font-size:18px">${a.last_round ? ago(a.last_round) : "None"}</b></div><div class="fact"><span>Rounds today</span><b>${a.rounds_today || 0}</b></div><div class="fact"><span>Comes round</span><b style="font-size:18px">every ${a.every || 5} min</b></div></div>
    <div class="sec"><h2>What ${agentName(k)} did</h2></div>${(a.memory || []).map(m => `<div class="log"><small>${ago(m.at)}</small>${esc(m.text)}</div>`).join("") || `<p class="note">Nothing yet.</p>`}`;
}};
TYPE.name = v => store.set("bb-name", v.trim());
ACT.theme = v => { store.set("bb-theme", v); setTheme(); drawSheet(); };
const setTheme = () => { const t = store.get("bb-theme"), p = t === "paper" || (t !== "ink" && matchMedia("(prefers-color-scheme: light)").matches);
  document.documentElement.dataset.theme = p ? "paper" : "ink"; $('meta[name="theme-color"]').content = p ? "#f2ede2" : "#0c0d10"; };
matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", setTheme); setTheme();
ACT.alerts = async () => {
  if (alertsSet()) { await alertsOff(); toast("Alerts are off"); }
  else if (await alertsOn().catch(() => false)) { track("push_on"); toast("Alerts are on", "win"); }
  else toast(/iphone|ipad/i.test(navigator.userAgent) && !standalone() ? "Add Blackbox to your Home Screen first" : "Allow notifications in your phone's settings");
  render(); if ($("#sheet").classList.contains("on")) drawSheet();
};
ACT.install = async () => { INSTALL?.prompt(); INSTALL = null; track("install"); };
ACT.shareapp = () => { track("share", "app"); share("Blackbox: tonight's football, read by the Machine.", SITE()); };
