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
  if (screen === "finch") render();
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
// ------------------------------------------------------------ the screen (Night Instrument, 22 Dec 2026)
const kv = (k, v, c = "") => `<div class="row" style="padding:9px 0;border-bottom:1px solid var(--edge);font-size:14px"><span class="t">${k}</span><b class="num ${c}" style="text-align:right">${v}</b></div>`;
const naira = v => "₦" + Math.round(v).toLocaleString("en-NG");
// one leg that clears the bar; tap to see the five checks it passed
const legCheck = (c, D) => `<details class="cap" style="display:block"><summary class="row" style="list-style:none;cursor:pointer;gap:12px">${pair(c.home, c.away, c.hl, c.al)}
    <span class="mid"><span class="line1">${esc(c.label)}</span><span class="line2">${esc(c.home)} v ${esc(c.away)} · ${hhmm(c.kickoff)}</span></span><span class="odds sig" style="flex:none;font-size:17px">${odd(c.odds)}</span></summary>
  <div style="margin-top:10px">${kv("Price", `${odd(c.odds)} ${esc((c.book || "").toUpperCase())}`)}${kv("Worth", fo(c.p))}${kv("Edge on ₦100", naira(per100(c.p, c.odds)), "win")}${kv("Evidence", "Level " + D.level)}${kv("Size per ₦100,000", naira(c.size * 1e5))}</div></details>`;
// one match's prices: Finch's own with what each is worth (lit when it clears the bar), then THE MACHINE's
function oddsCard(m) {
  const p = allPicks().find(x => named(x.home, plain(m.home).trim().split(/\s+/)[0]) && named(x.away, plain(m.away).trim().split(/\s+/)[0]));
  const local = p ? [p, ...(p.more || [])].filter(l => l.book && l.odds) : [];
  const row = (a, b, o, w, hot) => `<div class="row" style="padding:10px 0;border-bottom:1px solid var(--edge);font-size:14px"><span style="flex:3;${hot ? "color:var(--sig)" : ""}">${esc(a)}</span>
    <span class="t" style="text-align:right">${esc(String(b || "").toUpperCase())}</span><b class="num" style="flex:none;min-width:44px;text-align:right">${odd(o)}</b><span class="t" style="flex:none;min-width:58px;text-align:right">${w}</span></div>`;
  return `<div class="panel" style="display:block"><p class="t">${esc(m.league || "")} · ${fmt(m.kickoff, {weekday: "short"})} ${hhmm(m.kickoff)}</p>
    <div class="row" style="margin:12px 0;gap:10px">${crestS(m.hl, m.home)}<b style="flex:1">${esc(m.home)}</b><span class="t" style="flex:none">v</span><b style="flex:1;text-align:right">${esc(m.away)}</b>${crestS(m.al, m.away)}</div>
    <div class="row t" style="font-size:9px"><span style="flex:3">Line</span><span></span><span style="flex:none;min-width:44px;text-align:right">Price</span><span style="flex:none;min-width:58px;text-align:right">Worth</span></div>
    ${m.lines.map(([label, o, book, , pp, pass]) => row(label, book, o, fo(pp), pass)).join("")}
    ${local.length ? `<p class="t" style="margin-top:14px">The Machine's board</p>` + local.map(l => row(said(l), l.book, l.odds, "", false)).join("") : ""}
    <p class="note">Lit lines are priced longer than they're worth.</p></div>`;
}
function finchRecord() {
  const R = FINCH.r; if (!R) return "";
  let h = `<details class="panel" style="display:block;margin-top:22px"><summary class="row" style="list-style:none;cursor:pointer"><span class="t">The record</span><span class="st">Level ${R.level} of 4</span></summary><div style="margin-top:10px">`;
  h += kv("Evidence", esc(R.level_words)) + kv("Forecasts graded", R.forecasts);
  if (R.forecasts) h += kv("Brier · ours / market", `${R.brier} / ${R.brier_market}`) + kv("Log loss", R.log_loss) + kv("Brier skill", R.skill, R.skill > 0 ? "win" : "lose");
  h += kv("Trades · matches", `${R.trades} · ${R.events}`);
  if (R.trades) h += kv("Outcome minus price", `${naira((R.mean_outcome_minus_price || 0) * 100)} per ₦100 · t ${R.t_edge ?? "--"}/${R.t_bar}`)
    + kv("Profit at ₦100 a trade", naira(R.profit_units * 100), R.profit_units >= 0 ? "win" : "lose") + kv("Trades still needed", R.trades_needed ? R.trades_needed.toLocaleString("en") : "--")
    + kv("Closing line value", R.clv_n ? `${naira(R.clv_mean * 100)} per ₦100 · t ${R.t_clv}` : "none yet");
  if (R.monte_carlo?.runs) h += kv("Bad-run drawdown (1 in 20)", `${naira(R.monte_carlo.dd_1_in_20 * 1e5)} per ₦100,000`);
  h += kv("Variants tried", `${R.variants} · bar t ${R.t_bar}`) + kv("Out of sample", esc(R.out_of_sample));
  if (R.calibration?.length) h += `<p class="t" style="margin-top:14px">Said · landed like</p>` + R.calibration.map(([, k, pp, f]) => kv(`Said ${fo(pp)}`, `${f > 0 ? fo(f) : "never"} · ${k}`)).join("");
  return h + `</div></details>`;
}
ACT.finch = (q, el) => {
  FINCH.q = String(q === "go" ? $("#fask")?.value || "" : q).trim(); if (!FINCH.q) return;
  document.activeElement?.blur(); store.set("bb-finch", FINCH.q); FINCH.a = finchAnswer(FINCH.q); track("finch", FINCH.q.slice(0, 40)); render();
  setTimeout(() => $("#fans")?.scrollIntoView({behavior: "smooth", block: "start"}), 60);
};
ACT.toslip = () => { store.set("bb-build", "slip"); go("build"); };
ACT.fgo = v => ACT.finch(v || "go");
ACT.fshare = () => FINCH.a?.legs && share(`FINCH ${odd(FINCH.a.O)}\n` + FINCH.a.legs.map(c => `${c.home} v ${c.away}: ${c.label} (${odd(c.odds)} ${c.book || ""})`).join("\n"));
VIEWS.finch = {render(el) {
  loadFinch();
  const D = FINCH.d, A = FINCH.a, club = plain((D?.board || [])[0]?.home || "Arsenal").trim().split(/\s+/)[0];
  let h = `<h1>Finch</h1><p class="dim" style="margin-top:-6px">Ask for a match's odds, or a slip.</p>
    <div class="row" style="margin-top:18px;gap:8px"><input class="field" id="fask" placeholder="3 fixtures 10 odds" value="${esc(FINCH.q)}" data-enter="fgo" aria-label="Ask Finch" autocomplete="off" enterkeyhint="go">
      <button class="btn go" data-act="finch:go" style="flex:none">Ask</button></div>
    <div class="chips" style="margin-top:12px">${["3 fixtures 10 odds", "5 odds", "2 fixtures 3 odds", `odds for ${club}`].map(s => `<button data-act="finch:${esc(s)}" class="${FINCH.q === s ? "on" : ""}">${esc(s)}</button>`).join("")}</div><div id="fans"></div>`;
  if (!D) { el.innerHTML = h + scan(3) + finchRecord(); return; }
  if (A?.say) h += `<p class="note">${esc(A.say)}</p>${A.other ? `<button class="btn wide" data-act="toslip" style="margin-top:10px">The Machine's slip builder</button>` : ""}`;
  if (A?.legs) h += `<div class="panel" style="display:block;margin-top:18px;border-color:color-mix(in srgb,var(--sig) 40%,transparent)">
      <div class="row"><span><span class="t">${n(A.legs.length, "fixture")} · worth ${fo(A.P)}</span><span class="big" style="display:block;margin-top:6px">${counter("fo", A.O, 2)}</span></span>
        <span style="flex:none;text-align:right"><span class="t">Stake</span><b class="num" style="display:block;margin-top:6px">${naira(A.size * 1e5)}</b><span class="t">per ₦100,000</span></span></div>
      <div style="margin-top:12px">${A.legs.map(c => legCheck(c, D)).join("")}</div>
      <p class="note">Back on ₦100: about ${naira(per100(A.P, A.O) + 100)}. It can still lose.</p><button class="btn wide" data-act="fshare">Share</button></div>`;
  if (A?.odds) h += A.odds.map(oddsCard).join("");
  else if (!A?.legs) h += sec("Clears the bar today", `${(D.picks || []).length} of ${D.priced}`)
    + ((D.picks || []).length ? D.picks.slice(0, 8).map(c => legCheck(c, D)).join("") : `<p class="empty">None of today's ${D.priced} prices is wrong by more than it costs. No bet.</p>`);
  el.innerHTML = h + finchRecord();
}};
