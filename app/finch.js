// FINCH (rebuilt 21 Dec 2026): ask it for odds or for a slip. "Odds for Arsenal" shows every price it holds for the
// match with what its own statistics say each is worth; "3 fixtures 10 odds" or "5 odds" builds a slip only from
// prices its statistics say are wrong by more than they cost (thefinch/, apart from THE MACHINE's picks), and says
// plainly when that can't be done. It follows its guide and nothing else: price -> probability -> edge -> evidence
// -> size, judged by outcome minus price, never win rate. No percentages: chances show as odds.
'use strict';
const FINCH = {d: null, r: null, at: 0, q: store.get("bb-finch") || "", a: null};
async function loadFinch() {
  if (Date.now() - FINCH.at < 120e3) return; FINCH.at = Date.now();
  const [d, r] = await Promise.all([get("finch/today.json"), get("finch/record.json")]);
  if (d) FINCH.d = d; if (r) FINCH.r = r;
  if (FINCH.q && FINCH.d && !FINCH.a) FINCH.a = finchAnswer(FINCH.q);
  if (screen === "finch") renderFinch();
}
const fo = p => p > 0 ? odd(1 / p) : "--";                       // a chance, shown as the odds it is worth
const per100 = (p, o) => Math.round((p * o - 1) * 100);           // expected return on ₦100 staked
const plain = x => String(x || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z ]/g, " ");
const named = (team, w) => plain(team).split(/\s+/).some(t => t.length > 2 && (t.startsWith(w) || w.startsWith(t)));

// what the person asked: a slip (odds, maybe fixtures) or one match's odds (a club's name)
function finchAnswer(q) {
  const D = FINCH.d; if (!D) return {say: "Finch hasn't priced today yet. It prices four times a day."};
  const words = plain(q).replace(/\b(odds?|for|of|the|price|prices|give|me|show|what|are|is|vs?|versus|against|and|fixtures?|games?|matches?|legs?|picks?|slip|build|a|i|want)\b/g, " ")
    .split(/\s+/).filter(w => w.length > 2);
  if (words.length) {
    const ms = (D.board || []).filter(m => words.some(w => named(m.home, w) || named(m.away, w)));
    return ms.length ? {odds: ms.slice(0, 3)} : {say: `I hold no price for "${q.trim()}". I price the next 40 hours of the leagues ESPN carries.`};
  }
  const ask = readAsk(q);
  return finchBuild(ask.target, ask.n);
}
// legs that each clear the bar, one per match, not started, exactly that many fixtures when asked; of the slips
// within a quarter above the target, the one with the biggest edge over its compounded model error
function finchBuild(target, want = 0) {
  const D = FINCH.d, tail = " THE MACHINE's slip builder can make it from its own picks.";
  if (!(target > 1)) return {say: "Ask for odds, like \"5 odds\" or \"3 fixtures 10 odds\", or for a match's prices, like \"odds for Arsenal\"."};
  const now = Date.now(), legs = (D.picks || []).filter(c => c.pass && new Date(c.kickoff) - now > 10 * 60e3);
  const one = new Map(); for (const c of legs) if (!one.has(c.event) || one.get(c.event).R < c.R) one.set(c.event, c);
  const C = [...one.values()].sort((a, b) => b.R - a.R).slice(0, 30), err = D.model_error || 0.03, n = Math.round(want) || 0;
  if (!C.length) return {other: true, say: `Nothing on today's prices is wrong by more than it costs, so I can't build ${odd(target)}. The honest answer is no bet. Prices checked: ${D.priced} on ${D.matches} matches.` + tail};
  if (n > C.length) return {other: true, say: `Only ${C.length} ${C.length === 1 ? "price clears" : "prices clear"} the bar today, so I can't give you ${n} fixtures. I won't pad a slip with bets that don't.` + tail};
  let best = null;
  (function walk(i, pick, O, P, V) {
    if (pick.length && O >= target * 0.97 && (!n || pick.length === n)) {
      const e = P - 1 / O, bar = P * Math.sqrt(V) + 0.005;
      if (O <= target * 1.25 && e > bar && (!best || e / bar > best.k)) best = {legs: [...pick], O, P, k: e / bar};
      return;
    }
    if (i >= C.length || pick.length >= (n || 8)) return;
    const x = C[i]; pick.push(x); walk(i + 1, pick, O * x.odds, P * x.p, V + (err / x.p) ** 2); pick.pop(); walk(i + 1, pick, O, P, V);
  })(0, [], 1, 1, 0);
  if (!best) {
    const most = [...C].sort((a, b) => b.odds - a.odds).slice(0, n || 8).reduce((a, c) => a * c.odds, 1);
    return {other: true, say: most < target * 0.97 ? `The prices that clear the bar today reach ${odd(most)} at most${n ? ` with ${n} fixtures` : ""}, short of ${odd(target)}.` + tail
      : `I can reach ${odd(target)}${n ? ` with ${n} fixtures` : ""}, but not with an edge that beats the error it carries once the legs are multiplied. No bet is the better answer.` + tail};
  }
  const kelly = Math.max(0, (best.P - 1 / best.O) / (1 - 1 / best.O)) * (D.kelly || 0.25);
  return {say: "", ...best, size: Math.min(kelly, D.theme_cap || 0.15)};
}
function legCheck(c, D) {
  return `<div class="leg fleg"><div style="min-width:0"><div class="what">${esc(c.label)}</div><div class="who">${vs(c.home, c.away, c.hl, c.al)} · ${hhmm(c.kickoff)}</div>
    <div class="check"><span><i>PRICE</i>${odd(c.odds)} ${esc((c.book || "").toUpperCase())} · fair ${fo(c.fair)}</span><span><i>PROBABILITY</i>${fo(c.p)}</span>
      <span><i>EDGE</i>₦${per100(c.p, c.odds)} on ₦100 · bar ₦${Math.round(c.bar * c.odds * 100)}</span><span><i>EVIDENCE</i>LEVEL ${D.level}</span>
      <span><i>SIZE</i>₦${Math.round(c.size * 1e5).toLocaleString("en-NG")} per ₦100,000</span></div></div>
    <div class="r"><b>${odd(c.odds)}</b></div></div>`;
}
// one match's prices: Finch's own (with what its statistics say each is worth), then THE MACHINE's from its board
function oddsCard(m) {
  const p = allPicks().find(x => named(x.home, plain(m.home).trim().split(/\s+/)[0]) && named(x.away, plain(m.away).trim().split(/\s+/)[0]));
  const local = p ? [p, ...(p.more || [])].filter(l => l.book && l.odds) : [];
  const row = (a, b, c, d, hot) => `<div class="pline ${hot ? "hot" : ""}"><span>${esc(a)}</span><span class="bk">${esc(String(b || "").toUpperCase())}</span><b class="num">${c}</b><small>${d}</small></div>`;
  return `<div class="card"><div class="k">${esc(m.league || "")} · ${fmt(m.kickoff, {weekday: "short"}).toUpperCase()} ${hhmm(m.kickoff)}</div>
    <div class="teams" style="margin:8px 0 10px">${vs(m.home, m.away, m.hl, m.al)}</div>
    ${m.lines.map(([label, o, book, , pp, pass]) => row(label, book, odd(o), "worth " + fo(pp), pass)).join("")}
    ${local.length ? `<div class="k" style="margin-top:12px">THE MACHINE'S BOARD</div>` + local.map(l => row(said(l), l.book, odd(l.odds), "", false)).join("") : ""}
    <p class="note">"Worth" is the price Finch's own statistics put on a line. A price longer than its worth is one the bookmaker has wrong in your favour; lit lines clear the bar.</p></div>`;
}
function finchRecord() {
  const R = FINCH.r; if (!R) return "";
  const row = (k, v) => `<p class="mrow"><span>${k}</span>${v}</p>`;
  let h = `<details class="card"><summary class="sec" style="margin:0"><span class="k">THE RECORD · OUTCOME MINUS PRICE</span><span class="k">LEVEL ${R.level} OF 4</span></summary>`;
  h += row("EVIDENCE", esc(R.level_words.toUpperCase()));
  h += row("FORECASTS GRADED", R.forecasts) + (R.forecasts ? row("BRIER · OURS / THE MARKET'S", `${R.brier} / ${R.brier_market}`) + row("LOG LOSS", R.log_loss) + row("BRIER SKILL", R.skill > 0 ? `${R.skill} · beats the market` : `${R.skill} · not beating the market`) : "");
  h += row("TRADES · MATCHES", `${R.trades} · ${R.events}`) + (R.trades ? row("OUTCOME MINUS PRICE", `₦${Math.round((R.mean_outcome_minus_price || 0) * 100)} per ₦100 · t ${R.t_edge ?? "--"} (needs ${R.t_bar})`)
    + row("PROFIT AT ₦100 A TRADE", `₦${Math.round(R.profit_units * 100).toLocaleString("en-NG")}`) + row("TRADES STILL NEEDED", R.trades_needed ? R.trades_needed.toLocaleString("en") : "no edge to prove yet")
    + row("CLOSING LINE VALUE", R.clv_n ? `₦${Math.round(R.clv_mean * 100)} per ₦100 · t ${R.t_clv}` : "none yet") : "");
  if (R.monte_carlo?.runs) h += row("10,000 RUNS OF 100 TRADES", `1-in-20 drawdown: ₦${Math.round(R.monte_carlo.dd_1_in_20 * 1e5).toLocaleString("en-NG")} of every ₦100,000`);
  h += row("VARIANTS TRIED", `${R.variants} · bar t ${R.t_bar}`) + row("OUT OF SAMPLE", esc(R.out_of_sample));
  if (R.calibration?.length) h += `<div class="k" style="margin-top:12px">CALIBRATION · SAID / LANDED LIKE</div>` +
    R.calibration.map(([, n, p, f]) => `<p class="mrow"><span>SAID ${fo(p)}</span>${f > 0 ? "LANDED LIKE " + fo(f) : "NEVER LANDED"} · ${n}</p>`).join("");
  return h + `</details>`;
}
function renderFinch() {
  loadFinch();
  const D = FINCH.d, A = FINCH.a, club = (D?.board || [])[0]?.home || "Arsenal";
  let h = `<h2 class="title">Finch</h2><p class="sub">Ask for a match's odds, or for a slip. Price, probability, edge, evidence, size. Nothing else.</p>
    <div class="card asker console"><div class="inrow"><input class="field" id="fask" placeholder="3 fixtures 10 odds · odds for ${esc(club)}" value="${esc(FINCH.q)}" aria-label="Ask Finch" autocomplete="off" enterkeyhint="go"><button class="btn go" data-finch="go">ASK</button></div>
    <div class="chips">${["3 fixtures 10 odds", "5 odds", "2 fixtures 3 odds", `odds for ${plain(club).trim().split(/\s+/)[0]}`].map(s => `<button data-fq="${esc(s)}">${esc(s.toUpperCase())}</button>`).join("")}</div>`;
  if (A?.say) h += `<div class="bubble"><span class="who">FINCH</span>${esc(A.say)}${A.other ? `<button class="btn" data-go="slip" style="margin-top:10px;width:100%">THE MACHINE'S SLIP BUILDER</button>` : ""}</div>`;
  if (A?.legs) h += `<div class="total"><span class="k">${n(A.legs.length, "FIXTURE")} · ITS ODDS ${fo(A.P)}</span><span class="o num">${odd(A.O)}</span></div>
      ${A.legs.map(c => legCheck(c, D)).join("")}
      <div class="bubble"><span class="who">FINCH · SIZE</span>₦${Math.round(A.size * 1e5).toLocaleString("en-NG")} on every ₦100,000 you keep for this. Expected back on ₦100: ₦${per100(A.P, A.O) + 100}. It can still lose; the edge shows only over many bets.</div>
      <div class="acts"><button class="btn go" data-finch="share">${SHARE_WORD}</button></div>`;
  h += `</div>`;
  if (A?.odds) h += A.odds.map(oddsCard).join("");
  else if (D) h += `<div class="sec"><span class="k">TODAY · CLEARS THE BAR</span><span class="k">${(D.picks || []).length} OF ${D.priced}</span></div>` +
    ((D.picks || []).length ? D.picks.slice(0, 8).map(c => legCheck(c, D)).join("") : `<p class="note">None of today's ${D.priced} prices is wrong by more than it costs. That is the usual state of a fair market.</p>`);
  h += finchRecord();
  $("#s-finch").innerHTML = h;
}
function finchAct(a, q) {
  if (a === "go") { FINCH.q = String(q ?? $("#fask")?.value ?? "").trim(); store.set("bb-finch", FINCH.q); FINCH.a = finchAnswer(FINCH.q); track("finch", FINCH.q.slice(0, 40)); renderFinch(); }
  if (a === "share" && FINCH.a?.legs) share(`FINCH ${odd(FINCH.a.O)}\n` + FINCH.a.legs.map(c => `${c.home} v ${c.away}: ${c.label} (${odd(c.odds)} ${c.book || ""})`).join("\n"));
}
