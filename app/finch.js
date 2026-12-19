// THE FINCH (19 Dec 2026): ask for the odds you want; it builds them only from prices its own statistics say are
// wrong by more than they cost (thefinch/, apart from THE MACHINE's picks). Everything here follows the guide
// it was given: price -> probability -> edge -> evidence -> size, judged by outcome minus price, never win rate.
// No percentages (Admin rule): chances show as odds, edges as naira per ₦100 staked.
'use strict';
const FINCH = {d: null, r: null, at: 0, want: store.get("bb-finch") || "", built: null};
async function loadFinch() {
  if (Date.now() - FINCH.at < 120e3) return; FINCH.at = Date.now();
  const [d, r] = await Promise.all([get("finch/today.json"), get("finch/record.json")]);
  if (d) FINCH.d = d; if (r) FINCH.r = r;
  if (FINCH.want && FINCH.d) FINCH.built = finchBuild(parseFloat(FINCH.want));
  if (screen === "finch") renderFinch();
}
const fo = p => p > 0 ? odd(1 / p) : "--";                       // a chance, shown as the odds it is worth
const per100 = (p, o) => Math.round((p * o - 1) * 100);           // expected return on ₦100 staked
// "give me 5 odds": legs that each clear the bar, one per match, not started; of the slips within a quarter
// above the target, the one with the biggest edge over its compounded model error. Or plainly nothing.
function finchBuild(target) {
  const D = FINCH.d; if (!D) return {say: "THE FINCH hasn't priced today yet."};
  if (!(target > 1)) return {say: "Type the odds you want, like 2 or 5."};
  const now = Date.now(), legs = (D.picks || []).filter(c => c.pass && new Date(c.kickoff) - now > 10 * 60e3);
  const one = new Map(); for (const c of legs) if (!one.has(c.event) || one.get(c.event).R < c.R) one.set(c.event, c);
  const C = [...one.values()].sort((a, b) => b.R - a.R).slice(0, 30), err = D.model_error || 0.03;
  if (!C.length) return {say: `Nothing on today's prices is wrong by more than it costs, so I can't build ${odd(target)}. The honest answer is no bet. Prices checked: ${D.priced} on ${D.matches} matches.`};
  let best = null;
  (function walk(i, pick, O, P, V) {
    if (pick.length && O >= target * 0.97) {
      const c = 1 / O, e = P - c, bar = P * Math.sqrt(V) + 0.005;
      if (O <= target * 1.25 && e > bar && (!best || e / bar > best.k)) best = {legs: [...pick], O, P, k: e / bar};
      return;
    }
    if (i >= C.length || pick.length >= 8) return;
    const x = C[i]; pick.push(x); walk(i + 1, pick, O * x.odds, P * x.p, V + (err / x.p) ** 2); pick.pop(); walk(i + 1, pick, O, P, V);
  })(0, [], 1, 1, 0);
  if (!best) {
    const most = C.reduce((a, c) => a * c.odds, 1);
    return {say: most < target * 0.97 ? `The legs that clear the bar today reach ${odd(most)} at most, short of ${odd(target)}. I won't pad it with bets that don't.`
      : `I can reach ${odd(target)}, but not with an edge that beats the error it carries once the legs are multiplied. No bet is the better answer.`};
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
function finchRecord() {
  const R = FINCH.r; if (!R) return `<div class="sk"></div>`;
  const row = (k, v) => `<p class="mrow"><span>${k}</span>${v}</p>`;
  let h = `<div class="sec"><span class="k">THE RECORD · JUDGED BY OUTCOME MINUS PRICE</span><span class="k">LEVEL ${R.level} OF 4</span></div><div class="card">`;
  h += row("EVIDENCE", esc(R.level_words.toUpperCase()));
  h += row("FORECASTS GRADED", R.forecasts) + (R.forecasts ? row("BRIER · OURS / THE MARKET'S", `${R.brier} / ${R.brier_market}`) + row("LOG LOSS", R.log_loss) + row("BRIER SKILL", R.skill > 0 ? `${R.skill} · beats the market` : `${R.skill} · not beating the market`) : "");
  h += row("TRADES · MATCHES", `${R.trades} · ${R.events}`) + (R.trades ? row("OUTCOME MINUS PRICE", `₦${Math.round((R.mean_outcome_minus_price || 0) * 100)} per ₦100 · t ${R.t_edge ?? "--"} (needs ${R.t_bar})`)
    + row("PROFIT AT ₦100 A TRADE", `₦${Math.round(R.profit_units * 100).toLocaleString("en-NG")}`) + row("TRADES STILL NEEDED", R.trades_needed ? R.trades_needed.toLocaleString("en") : "no edge to prove yet")
    + row("CLOSING LINE VALUE", R.clv_n ? `₦${Math.round(R.clv_mean * 100)} per ₦100 · t ${R.t_clv}` : "none yet") : "");
  if (R.monte_carlo?.runs) h += row("10,000 RUNS OF 100 TRADES", `1-in-20 drawdown: ₦${Math.round(R.monte_carlo.dd_1_in_20 * 1e5).toLocaleString("en-NG")} of every ₦100,000`);
  h += row("VARIANTS TRIED", `${R.variants} · bar t ${R.t_bar}`) + row("OUT OF SAMPLE", esc(R.out_of_sample)) + `</div>`;
  if (R.calibration?.length) h += `<div class="sec"><span class="k">CALIBRATION · SAID / LANDED LIKE</span><span class="k">N</span></div>` +
    R.calibration.map(([, n, p, f]) => `<p class="mrow"><span>SAID ${fo(p)}</span>${f > 0 ? "LANDED LIKE " + fo(f) : "NEVER LANDED"} · ${n}</p>`).join("");
  const B = R.bias?.["1X2-H"] || [];
  if (B.length) h += `<div class="sec"><span class="k">FAVOURITE-LONGSHOT · 30 SEASONS · HOME WINS</span><span class="k">${(R.base_matches || 0).toLocaleString("en")}</span></div>` +
    B.filter(x => x[1] >= 200).map(([mid, n, m, ci]) => `<p class="mrow"><span>PRICED ${fo(mid)}</span>LANDED LIKE ${fo(mid + m)}${Math.abs(m) > (ci || 0) ? "" : " · within the noise"}</p>`).join("");
  return h;
}
function renderFinch() {
  loadFinch();
  const D = FINCH.d, B = FINCH.built;
  let h = `<h2 class="title">The Finch</h2><p class="sub">Price, probability, edge, evidence, size. Nothing else.</p>
    <div class="card asker"><div class="q">What odds do you want?</div>
    <div class="inrow"><input class="field" id="ftgt" inputmode="decimal" placeholder="e.g. 5" value="${esc(FINCH.want)}" aria-label="Odds wanted"><button class="btn go" data-finch="go">BUILD</button></div>`;
  if (B) {
    h += B.say ? `<div class="bubble"><span class="who">THE FINCH</span>${esc(B.say)}</div>`
      : `<div class="total"><span class="k">${n(B.legs.length, "LEG")} · ITS ODDS ${fo(B.P)}</span><span class="o num">${odd(B.O)}</span></div>
        ${B.legs.map(c => legCheck(c, D)).join("")}
        <div class="bubble"><span class="who">THE FINCH · SIZE</span>₦${Math.round(B.size * 1e5).toLocaleString("en-NG")} on every ₦100,000 you keep for this. Expected back on ₦100: ₦${per100(B.P, B.O) + 100}. It can still lose; the edge shows only over many bets.</div>
        <div class="acts"><button class="btn go" data-finch="share">${SHARE_WORD}</button></div>`;
  }
  h += `</div>`;
  if (D) h += `<div class="sec"><span class="k">TODAY · CLEARS THE BAR</span><span class="k">${(D.picks || []).length} OF ${D.priced}</span></div>` +
    ((D.picks || []).length ? D.picks.slice(0, 12).map(c => legCheck(c, D)).join("") : `<p class="note">None of today's ${D.priced} prices is wrong by more than it costs (the bar: the model's error and a little for the price moving). That is the usual state of a fair market.</p>`);
  h += finchRecord();
  $("#s-finch").innerHTML = h;
}
function finchAct(a) {
  if (a === "go") { FINCH.want = ($("#ftgt")?.value || "").replace(",", ".").trim(); store.set("bb-finch", FINCH.want); FINCH.built = finchBuild(parseFloat(FINCH.want)); track("finch", FINCH.want); renderFinch(); }
  if (a === "share" && FINCH.built?.legs) share(`THE FINCH ${odd(FINCH.built.O)}\n` + FINCH.built.legs.map(c => `${c.home} v ${c.away}: ${c.label} (${odd(c.odds)} ${c.book || ""})`).join("\n"));
}
