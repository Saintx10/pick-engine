'use strict';
// ------------------------------------------------------------ PLAN (19 Dec 2026, Admin: "simple")
// The person types two numbers: what they have and what they want to reach. Nothing else is asked.
// THE MACHINE builds the route itself: steps of about the odds per step each (one or two of its clearest picks at real
// bookmaker prices), counts how many of today's kickoff windows can carry a step, and says plainly how many
// days the route takes. Then it shows today's step, built and locked by itself. A step that lands moves the
// money on and the next step builds itself; one that falls ends the plan.
// Everything stays on this phone; nothing about money ever leaves it.
const PLAN_KEY = "bb-plan", PLAN_MAX_STEPS = 40;
const MONEY = "₦";
const money = v => MONEY + Math.round(v).toLocaleString("en-NG");
const plan = () => { try { return JSON.parse(store.get(PLAN_KEY) || "null"); } catch { return null; } };
const savePlan = p => store.set(PLAN_KEY, JSON.stringify(p || null));
// the odds per step: the person's own (21 Dec 2026, Admin: "amount, target and odds"), 1.30 to 10, 1.60 if unsaid
const STEP = () => { const p = plan(), v = p?.state === "on" && p.step ? p.step : parseFloat(String(pdraft.step || "").replace(",", ".")); return v >= 1.3 && v <= 10 ? v : 1.6; };
let pdraft = (() => { try { return JSON.parse(store.get("bb-plan-draft") || "null"); } catch { return null; } })() || {start: "10k", goal: "50k"};
const saveDraft = () => store.set("bb-plan-draft", JSON.stringify(pdraft));
// "10k", "50,000", "1.5m"
const num = v => { const m = /^\s*([\d.,]+)\s*([km]?)/i.exec(String(v || "")); if (!m) return NaN;
  const x = parseFloat(m[1].replace(/,/g, "")); return x * ({k: 1e3, m: 1e6}[m[2].toLowerCase()] || 1); };
const stepsFor = (start, goal) => Math.ceil(Math.log(goal / start) / Math.log(STEP()) - 1e-9);

// ------------------------------------------------------------ today's windows: picks that finish before the next starts
const WIN_JOIN = 60 * 60e3, WIN_GAP = 115 * 60e3;
function windows(picks) {
  const ks = picks.filter(x => x.kickoff).map(x => ({p: x, k: new Date(x.kickoff).getTime()})).sort((a, b) => a.k - b.k), out = [];
  let cur = null;
  for (const x of ks) {
    if (cur && x.k < cur.first + WIN_JOIN) { cur.picks.push(x.p); cur.last = Math.max(cur.last, x.k); }
    else if (!cur || x.k >= cur.last + WIN_GAP) { cur = {first: x.k, last: x.k, picks: [x.p]}; out.push(cur); }
  }
  return out;
}
const openPicks = (now = Date.now()) => allPicks().filter(x => st(x) === "" && x.book && x.kickoff && new Date(x.kickoff) - now > 5 * 60e3);
// the windows left today that can carry a step at about the odds per step
const stepWindows = (now = Date.now()) => windows(openPicks(now)).filter(w => slipFor(STEP(), w.picks, now).options?.[0]?.tot >= STEP() * 0.97);

function route(start, goal, now = Date.now()) {
  const n = stepsFor(start, goal), today = stepWindows(now).length;
  const days = today >= n ? 1 : 1 + Math.ceil((n - today) / 2);   // after today, two windows a day is the usual board
  return {n, today, days};
}
function routeSay(r) {
  if (!r.today) return `${n(r.n, "step")} at about ${odd(STEP())} each. Today's board has no step left that finishes in time, so it starts tomorrow and takes about ${n(r.days - 1 || 1, "day")}.`;
  if (r.today >= r.n) return `${n(r.n, "step")} at about ${odd(STEP())} each. Today's matches can carry all of them.`;
  return `${n(r.n, "step")} at about ${odd(STEP())} each. Today's matches can carry ${r.today}, so it takes about ${n(r.days, "day")}.`;
}

// ------------------------------------------------------------ the plan, step by step
// p = {start, goal, at, state: "on"|"done"|"fell"|"ended", stake, steps: [{stake, odds, lock, result}]}
const curStep = p => p?.steps.at(-1)?.result ? null : p?.steps.at(-1) || null;
const stepLegs = s => (locks().find(x => x.id === s.lock)?.legs || []).map(nowLeg);
function planTick() {
  const p = plan(); if (!p || p.state !== "on") return;
  const s = curStep(p); if (!s?.lock) return;
  const legs = stepLegs(s); if (!legs.length) return;
  const g = group(legs, null);
  if (g.word === "LANDED") { s.result = "win"; p.stake = s.stake * s.odds; if (p.stake >= p.goal - 0.5) p.state = "done"; }
  else if (g.word === "FELL") { s.result = "lose"; p.state = "fell"; }
  else if (g.word === "VOID") s.result = "void";
  else return;
  savePlan(p); track("plan_step", s.result);
}
// with no step in play, the next step is built from the next window that can carry it, and locked by itself
function planBuild(now = Date.now()) {
  const p = plan(); if (!p || p.state !== "on" || curStep(p)) return false;
  const left = p.goal / p.stake, want = left <= STEP() * 1.15 ? Math.max(1.3, left) : STEP();
  const w = windows(openPicks(now)).map(w => slipFor(want, w.picks, now)).find(b => b.options?.[0]?.tot >= want * 0.97);
  const o = w?.options?.[0]; if (!o) return false;
  if (Math.min(...o.legs.map(c => +new Date(c.leg.kickoff))) - now > 18 * 3600e3) return false;
  const entries = o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]); if (!entries.length) return false;
  lockSlip(entries);
  p.steps.push({stake: p.stake, odds: o.tot, lock: locks().at(-1).id}); savePlan(p);
  return true;
}

// ------------------------------------------------------------ the screen
const field = (id, v, label) => `<div class="q">${label}</div><input class="field" id="${id}" inputmode="decimal" autocomplete="off" value="${esc(v)}" aria-label="${label}">`;
function planSetup() {
  const start = num(pdraft.start), goal = num(pdraft.goal), ok = start >= 1 && goal > start && stepsFor(start, goal) <= PLAN_MAX_STEPS;
  return `<h2 class="title">Plan</h2><div class="card asker">${field("p-start", pdraft.start, "What you have")}${field("p-goal", pdraft.goal, "Your target")}${field("p-step", pdraft.step || "1.60", "Odds per step")}
    <div id="plan-prev">${planPreview(start, goal, ok)}</div></div>`;
}
function planPreview(start, goal, ok) {
  if (!(start >= 1)) return say("Type what you have, like 10k.");
  if (!(goal > start)) return say("The target has to be more than what you have.");
  if (!ok) return say(`That is more than ${PLAN_MAX_STEPS} steps. A smaller target, please.`);
  return say(`${money(start)} to ${money(goal)}. ${routeSay(route(start, goal))}`) + lineup(start, goal) + `<button class="btn go wide" data-plan="start" style="margin-top:14px">START</button>`;
}
// the exact lineup of bets: what goes on each step and what it returns
function lineup(start, goal) {
  const rows = []; let v = start;
  while (v < goal - 0.5 && rows.length < PLAN_MAX_STEPS) { const o = Math.min(STEP(), Math.max(1.3, goal / v)); rows.push([v, o, v * o]); v *= o; }
  const show = rows.length > 8 ? [...rows.slice(0, 6), null, rows.at(-1)] : rows;
  return `<div class="reel" style="margin-top:12px">${show.map((r, i) => r ? `<p><b>${i === 7 ? rows.length : i + 1}</b><span>${money(r[0])} at ${odd(r[1])} → ${money(r[2])}</span></p>` : `<p><b>…</b><span></span></p>`).join("")}</div>`;
}
const say = t => `<div class="bubble"><span class="who">THE MACHINE</span>${esc(t)}</div>`;
function stepCard(p, s) {
  const legs = stepLegs(s), g = group(legs, null);
  return `<div class="ticket ${g.cls && g.cls !== "in" ? "b-" + g.cls : ""}"><div class="hd"><div><div class="k">TODAY'S STEP · ${p.steps.length}</div><div class="o num">${money(s.stake * s.odds)}</div><div class="dim sm">${money(s.stake)} at ${odd(s.odds)}</div></div>${pillG(g)}</div>
    ${legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)}</div></div>
      <div class="r"><b>${odd(l.odds)}</b><small>${when(l)}</small></div></div>`).join("")}
    <div class="acts"><button class="btn" data-lshare="${esc(s.lock)}">${SHARE_WORD}</button></div></div>`;
}
function planActive(p) {
  const s = curStep(p), done = p.steps.filter(x => x.result === "win").length, r = route(p.stake, p.goal);
  let h = `<h2 class="title">Plan</h2><div class="trio"><div><span class="k">NOW</span><b class="num" style="font-size:20px">${money(p.stake)}</b></div>
    <div><span class="k">TARGET</span><b class="num" style="font-size:20px">${money(p.goal)}</b></div><div><span class="k">STEPS LEFT</span><b class="num">${r.n}</b></div></div>`;
  h += s?.lock ? stepCard(p, s) : say(`${done ? n(done, "step") + " landed. " : ""}${routeSay(r)} The next step builds itself when its window opens.`);
  return h + `<button class="btn wide" data-plan="end" style="margin-top:14px">END THIS PLAN</button>`;
}
function planOver(p) {
  const won = p.state === "done", landed = p.steps.filter(x => x.result === "win").length;
  return `<h2 class="title">Plan</h2>${say(won ? `Target reached: ${money(p.stake)}, ${n(landed, "step")} in a row.`
    : p.state === "fell" ? `Step ${p.steps.length} fell. The plan ends here.` : `Ended after ${n(landed, "landed step")}.`)}
    <button class="btn go wide" data-plan="new" style="margin-top:14px">NEW PLAN</button>`;
}
function planHtml() {
  const p = plan();
  return (!p ? planSetup() : p.state === "on" ? planActive(p) : planOver(p))
    + `<div class="sec"><span class="k">OR ONE SLIP</span></div><button class="card next press" data-go="slip"><div><div class="k">MY SLIP</div><div class="m">Fixtures and odds: it builds the slip</div></div><div class="t num">›</div></button>`;
}
function renderPlan() { const y = window.scrollY; $("#s-plan").innerHTML = planHtml(); window.scrollTo(0, y); }
function planCard() {
  const p = plan(); if (!p || p.state !== "on") return "";
  const s = curStep(p);
  return `<button class="card next press" style="margin-top:8px" data-go="plan"><div style="min-width:0"><div class="k">PLAN · ${money(p.start)} TO ${money(p.goal)}</div>
    <div class="m">${s?.lock ? `Step ${p.steps.length} in play: ${money(s.stake)} at ${odd(s.odds)}` : "The next step builds itself"}</div></div><div class="t num">${money(p.stake)}</div></button>`;
}
function planAct(a, el) {
  const p = plan();
  if (a === "start") {
    const start = num(pdraft.start), goal = num(pdraft.goal);
    if (!(start >= 1 && goal > start && stepsFor(start, goal) <= PLAN_MAX_STEPS)) return;
    savePlan({start, goal, step: STEP(), at: Date.now(), state: "on", stake: start, steps: []}); track("plan_start", String(stepsFor(start, goal))); planBuild();
  }
  else if (a === "end") { if (!p || !armed(el)) return; p.state = "ended"; savePlan(p); track("plan_end", String(p.steps.length)); }
  else if (a === "new") savePlan(null);
  renderPlan(); window.scrollTo(0, 0);
}
// typing updates the words below only, so the field keeps its focus
function planType(el) {
  const k = {"p-start": "start", "p-goal": "goal", "p-step": "step"}[el.id]; if (!k) return false;
  pdraft[k] = el.value; saveDraft();
  const start = num(pdraft.start), goal = num(pdraft.goal), box = $("#plan-prev");
  if (box) box.innerHTML = planPreview(start, goal, start >= 1 && goal > start && stepsFor(start, goal) <= PLAN_MAX_STEPS);
  return true;
}
