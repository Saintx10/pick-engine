// FINCH: the statistician (thefinch/). It prices every market of every match from 1.20 up, no top: a real bookmaker's price
// where there is one, its own fair price where there isn't, and it backs only a price that passes the guide's five checks.
'use strict';
const FI = {today: null, rec: null, cat: null, models: {}, q: "", made: null, find: "", band: 0, at: 0}, FMIN = 1.2, STEP_IN = .35;
const BANDS = [["Likely", 1.2, 1.8], ["Middle", 1.8, 4], ["Long", 4, 15], ["Very long", 15, 1e9]];
async function loadFinch() {
  if (Date.now() - FI.at < 3e5) return; FI.at = Date.now();
  [FI.today, FI.rec, FI.cat] = await Promise.all([get("finch/today.json"), get("finch/record.json"), FI.cat || get("finch/catalog.json")]);
  const days = new Set((FI.today?.board || []).filter(m => m.model).map(m => lagosDay(+new Date(m.kickoff))));
  for (const d of days) Object.assign(FI.models, (await get(`finch/model/${d}.json`))?.m);
  FI.lines = {}; render(true); if ($("#sheet").dataset.sheet?.startsWith("finch")) drawSheet();
}
const open = () => (FI.today?.board || []).filter(m => new Date(m.kickoff) - Date.now() > 3e5);
const asPick = m => ({fixture_id: m.event, home: m.home, away: m.away, home_logo: m.hl, away_logo: m.al, kickoff: m.kickoff, competition: m.league});
// a price's fair chance, stepped towards the Machine's in log odds, as thefinch/run.py does
const step = (q, m) => { const L = x => Math.log(x / (1 - x)), c = x => Math.min(1 - 1e-4, Math.max(1e-4, x)); return 1 / (1 + Math.exp(-(L(c(q)) + STEP_IN * (L(c(m)) - L(c(q)))))); };
const inWords = (m, [mk, sel]) => { const f = s => s.replace(/\bHome Team\b|\bHome\b/g, shortName(m.home)).replace(/\bAway Team\b|\bAway\b/g, shortName(m.away)); 
  return /^(yes|no|over|under|odd|even|none|[\d+-])/i.test(sel) ? {label: `${f(mk)}: ${f(sel)}`, market: ""} : {label: f(sel), market: f(mk)}; };
// every market of a match: [{id, label, market, odds, book (null: Finch's own), p}], likeliest first
function linesOf(m) {
  FI.lines ??= {}; if (FI.lines[m.event]) return FI.lines[m.event];
  const M = FI.models[m.event], fresh = new Map(m.lines.map(([label, odds, book, , p, , id]) => [id, {id, label, market: "", odds, book, p}])), out = [...fresh.values()];
  if (M && FI.cat) FI.cat.forEach(([mk, sel, id], i) => {
    const w = M.w[i] / 1000, v = (M.v[i] || 0) / 1000, q = M.q?.[i]; if (!w || fresh.has(id)) return;
    const p = q ? q[1] ? step(q[1] / 1000, w / (1 - v)) * (1 - v) : (w + 1 / (q[0] * 1.07)) / 2 : w;
    out.push({id, ...inWords(m, [mk, sel]), odds: q ? q[0] : Math.round((1 - v) / w * 100) / 100, book: q ? q[2] : null, p});
  });
  return FI.lines[m.event] = out.filter(l => l.odds >= FMIN).sort((a, b) => b.p - a.p);
}
// a match as the slip builder reads it: its real prices only, the best-kept worth in every band
function asGame(m) {
  const top = BANDS.flatMap(([, a, b], i) => linesOf(m).filter(l => l.book && l.odds >= a && l.odds < b && l.p > .02).sort((x, y) => y.p * y.odds - x.p * x.odds).slice(0, [24, 20, 12, 4][i]));
  return top.length ? {...asPick(m), ...top[0], more: top.slice(1)} : null;
}
TYPE.fq = v => { FI.q = v; };
ACT.fask = v => {
  if (typeof v === "string" && v) FI.q = v;
  const q = FI.q.trim().toLowerCase(); FI.made = null; if (!q) return;
  track("ask", q);
  const plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const club = plain(q).replace(/\b(odds?|for|give|me|the|match|v|vs|of|on|win|a|please|\d+(\.\d+)?)\b/g, " ").trim().split(/\s+/).filter(w => w.length > 2 && !/^(fixtures?|games?|matches|legs?|picks?|selections?)$/.test(w));
  const hit = club.length && open().find(m => club.some(w => plain(m.home + " " + m.away + " " + shortName(m.home) + " " + shortName(m.away)).includes(w)));
  if (hit) { render(); return openSheet("finchm", hit.event); }
  if (club.length) FI.made = {say: `No match left on Finch's board fits "${FI.q.trim()}".`, options: []};
  else { const {n, target} = readAsk(q); FI.made = slipFor(target, open().map(asGame).filter(Boolean), Date.now(), n, FMIN); }
  render();
};
const finchPick = c => `<button class="row" data-sheet="finchp" data-arg="${esc(c.event + "~" + c.id)}">${pair(asPick(c))}<span class="t"><b>${esc(c.label)}</b><small>${esc(shortName(c.home))} v ${esc(shortName(c.away))}, ${hhmm(c.kickoff)}</small></span><span class="end"><span class="odds">${odd(c.odds)}</span><span class="five">${checks(c).map(x => `<i class="${x[2] ? "on" : ""}"></i>`).join("")}</span></span></button>`;
const tens = p => `${(p * 10).toFixed(1)} in 10`;
const checks = c => [["Price", `${odd(c.odds)} at ${c.book} asks for ${tens(c.c)}.`, c.odds >= FMIN],
  ["Probability", `With the bookmaker's cut taken out the market thinks ${tens(c.fair)}. Finch thinks ${tens(c.p)}.`, c.p > c.c],
  ["Edge", c.pass ? "The gap is bigger than the cost and Finch's own error." : "The gap is smaller than the cost and Finch's own error.", c.pass],
  ["Evidence", `Finch's record so far shows ${FI.today?.level_words || "nothing yet"}.`, (FI.today?.level || 0) >= 2],
  ["Size", c.size > 0 ? `Stake about ${money(c.size * 1e5)} of every ₦100,000 you keep for this.` : "Stake nothing.", c.size > 0]];
const allCards = () => [...(FI.today?.picks || []), ...(FI.today?.near || [])];
VIEWS.finch = {open: loadFinch, render() {
  loadFinch();
  const d = FI.today, r = FI.rec, m = FI.made, o = m?.options?.[0], ms = open();
  return `<h1>Finch</h1><p class="lead">A second mind that only trusts prices. Ask it for odds on any match, from 1.20 up.</p>
    <form class="panel" data-send="fask"><input data-type="fq" value="${esc(FI.q)}" placeholder="Arsenal, or 3 fixtures 10 odds" autocomplete="off" aria-label="Ask Finch"><button class="btn go gap">Ask Finch</button></form>
    <div class="pills">${["5 odds", "3 fixtures 10 odds", "5 fixtures 50 odds"].map(x => `<button data-act="fask:${x}">${x}</button>`).join("")}</div>
    ${m?.say ? `<p class="note" style="margin:0 2px 14px">${esc(m.say)}</p>` : ""}
    ${o ? `<div class="total">${odd(o.tot)}</div><div class="gap">${o.legs.map(({leg: l}) => `<button class="row" data-sheet="finchm" data-arg="${esc(l.fixture_id)}">${pair(l)}<span class="t"><b>${esc(l.label)}</b><small>${esc(shortName(l.home))} v ${esc(shortName(l.away))}${l.market ? ", " + esc(l.market) : ""}</small></span><span class="end"><span class="odds">${odd(l.odds)}</span><small class="dim">${esc(l.book)}</small></span></button>`).join("")}</div><button class="btn gap" data-act="fshare">Share it</button>` : ""}
    ${!d ? `<div class="scan s"></div><div class="scan s"></div>` : `<div class="sec"><h2>${d.picks?.length ? "Finch would back" : "Nothing worth backing"}</h2><span>five checks</span></div>
      ${d.picks?.length ? d.picks.slice(0, 12).map(finchPick).join("") : `<p class="lead">No price today passes all five checks. ${d.near?.length ? "These came closest." : ""}</p>${(d.near || []).filter(c => new Date(c.kickoff) > Date.now()).slice(0, 4).map(finchPick).join("")}`}
      ${ms.length ? `<div class="sec"><h2>Every match it prices</h2><span>${ms.length}</span></div>${ms.map(x => `<button class="row" data-sheet="finchm" data-arg="${esc(x.event)}">${pair(asPick(x))}<span class="t"><b>${esc(shortName(x.home))} v ${esc(shortName(x.away))}</b><small>${esc(x.league)}, ${dayName(x.kickoff)} ${hhmm(x.kickoff)}</small></span><span class="end small dim">${linesOf(x).length} prices</span></button>`).join("")}` : ""}`}
    ${r?.forecasts ? `<div class="sec"><h2>Its record</h2><span>nothing hidden</span></div><div class="panel"><div class="three"><div class="fact"><span>Forecasts</span><b>${r.forecasts}</b></div><div class="fact"><span>Backed</span><b>${r.trades}</b></div><div class="fact"><span>Landed</span><b>${r.won}</b></div></div>
      <p class="note">${r.trades ? `One unit on each: ${r.profit_units >= 0 ? "up" : "down"} ${Math.abs(r.profit_units).toFixed(1)} units. ` : ""}Its forecasts are ${r.skill > .002 ? "a little better than" : r.skill < -.002 ? "a little worse than" : "level with"} the bookmakers' own so far${r.trades < 100 ? ", and it is too early to trust it with real money" : ""}.</p></div>` : ""}`;
}};
ACT.fshare = () => { const L = FI.made.options[0].legs.map(x => ({...x.leg, market: ""})); track("share", "finch"); share(slipText(L, "Finch"), SITE()); };
SHEETS.finchp = {title: () => "The five checks", render(arg) {
  const c = allCards().find(x => x.event + "~" + x.id === arg); if (!c) return `<p class="empty">This price has gone.</p>`;
  return `${plate(asPick(c), `<span class="score">${hhmm(c.kickoff)}</span>`, {big: 1})}<div class="verdict"><h2>${esc(c.label)}</h2><div class="odds" style="margin-top:12px">${odd(c.odds)}</div></div>
    ${checks(c).map(([t, w, ok], i) => `<div class="row"><b class="face" style="width:36px;height:36px;border-radius:50%;font-size:16px;${ok ? "background:var(--win);color:var(--onwin)" : "background:var(--panel2);color:var(--dim)"}">${i + 1}</b><span class="t"><b>${t}</b><small style="white-space:normal">${esc(w)}</small></span></div>`).join("")}`;
}};
TYPE.ffind = v => { FI.find = v; $("#flines").innerHTML = flines($("#sheet").dataset.arg); };
ACT.fband = i => { FI.band = Number(i); drawSheet(); };
function flines(ev) {
  const m = open().find(x => x.event === ev), q = FI.find.toLowerCase().trim(), [, a, b] = BANDS[FI.band];
  const L = m ? linesOf(m).filter(l => q ? (l.label + " " + l.market).toLowerCase().includes(q) : l.odds >= a && l.odds < b) : [];
  L.sort((x, y) => !!y.book - !!x.book || y.p - x.p);
  return L.slice(0, 60).map(l => `<div class="row"><span class="t"><b>${esc(l.label)}</b><small>${esc(l.market)}</small></span><span class="end"><span class="odds">${odd(l.odds)}</span><small class="dim">${esc(l.book || "Finch's own")}</small></span></div>`).join("")
    + (L.length > 60 ? `<p class="note">${L.length - 60} more. Search to narrow them down.</p>` : !L.length ? `<p class="empty">Nothing here.</p>` : "");
}
SHEETS.finchm = {open: () => { FI.find = ""; FI.band = 0; drawSheet(); }, title: () => "Finch's prices", render(ev) {
  const m = open().find(x => x.event === ev); if (!m) return `<p class="empty">This match has kicked off.</p>`;
  return `${plate(asPick(m), `<span class="score">${hhmm(m.kickoff)}<small>${dayName(m.kickoff)}</small></span>`, {big: 1})}
    <input class="gap" data-type="ffind" placeholder="Search corners, both teams, cards" value="${esc(FI.find)}" autocomplete="off" aria-label="Search markets">
    <div class="pills gap" style="padding-bottom:0">${BANDS.map(([t], i) => `<button data-act="fband:${i}" class="${i === FI.band ? "on" : ""}">${t}</button>`).join("")}</div><div id="flines">${flines(ev)}</div>`;
}};
