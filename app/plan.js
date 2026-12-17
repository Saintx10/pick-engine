'use strict';
// ------------------------------------------------------------ A PLAN: from a start to a goal, one slip at a time
// The person sets a start, a goal and what each step should pay. THE MACHINE lays out the ladder, says plainly
// how long a shot the whole of it is (words, never a number: Admin rule 5), builds each step's slip from the
// board and settles it from the results. A step that lands moves the money on; one that falls ends the plan.
// Everything stays on this phone (localStorage); nothing about money ever leaves it.
const PLAN_KEY = "bb-plan";
const PLAN_ODDS = [1.3, 1.5, 2, 3];
const PLAN_MAX_STEPS = 40;
const MONEY = "₦";
const money = v => MONEY + Math.round(v).toLocaleString("en-NG");
const plan = () => { try { return JSON.parse(store.get(PLAN_KEY) || "null"); } catch { return null; } };
const savePlan = p => store.set(PLAN_KEY, JSON.stringify(p || null));
let pdraft = (() => { try { return JSON.parse(store.get("bb-plan-draft") || "null"); } catch { return null; } })()
  || {start: "10000", goal: "100000", odds: "1.5", roll: "all"};
const saveDraft = () => store.set("bb-plan-draft", JSON.stringify(pdraft));
let pbuilt = null;            // the slip THE MACHINE built for the current step, before it is locked

// the ladder from a stake: every step pays `odds`; "all" rolls every win on, "half" banks half of each profit
function ladder(stake, goal, odds, roll, bank = 0) {
  const steps = [];
  let s = stake;
  while (steps.length < PLAN_MAX_STEPS) {
    const ret = s * odds;
    steps.push({stake: s, odds, ret, bank});
    if (ret + bank >= goal - 0.5) return {steps, reached: true};
    const profit = ret - s;
    if (roll === "half") { bank += profit / 2; s += profit / 2; } else s = ret;
  }
  return {steps, reached: false};
}
// the chance a step lands, for words only: the price with a bookmaker's margin taken off (the board's own
// calibrated chances usually sit above this, so the words lean cautious, never hopeful)
const stepChance = o => Math.min(0.97, 0.95 / o);
function planWord(steps) {
  const P = steps.reduce((a, s) => a * stepChance(s.odds), 1);
  return P >= 0.5 ? {k: "steady", word: "STEADY", say: "Short and steady. Still, one fall ends it."}
    : P >= 0.25 ? {k: "fair", word: "FAIR SHOT", say: "A real chance. The risk sits in the last steps, where the stake is biggest."}
    : P >= 0.08 ? {k: "long", word: "LONG SHOT", say: "More plans like this fall than finish. A smaller goal or fewer steps changes that."}
    : P >= 0.02 ? {k: "longer", word: "VERY LONG SHOT", say: "Most plans like this fall before the end. Only money you'd happily lose."}
    : {k: "moon", word: "MOONSHOT", say: "Almost every plan like this falls somewhere along the way. For fun only."};
}
// the biggest goal THE MACHINE would still call a fair shot from this start at these odds
function fairGoal(start, odds, roll) {
  let best = null;
  for (let n = 1; n <= PLAN_MAX_STEPS; n++) {
    const L = ladder(start, Infinity, odds, roll).steps.slice(0, n);
    if (planWord(L).k !== "steady" && planWord(L).k !== "fair") break;
    best = {n, goal: L.at(-1).ret + L.at(-1).bank};
  }
  return best;
}
const num = v => { const x = parseFloat(String(v).replace(/[^\d.]/g, "")); return Number.isFinite(x) ? x : NaN; };
function draftCheck(d = pdraft) {
  const start = num(d.start), goal = num(d.goal), odds = num(d.odds);
  if (!(start >= 1)) return {err: "Tell it what you start with."};
  if (!(goal > start)) return {err: "The goal has to be more than the start."};
  if (!(odds >= 1.3 && odds <= 10)) return {err: "Each step should pay between 1.30 and 10.00."};
  const L = ladder(start, goal, odds, d.roll);
  if (!L.reached) return {err: `That needs more than ${PLAN_MAX_STEPS} steps. Raise the odds per step or lower the goal.`};
  return {start, goal, odds, roll: d.roll, L};
}

// ------------------------------------------------------------ the plan's state, step by step
// p = {id, start, goal, odds, roll, at, state: "on"|"done"|"fell"|"ended", stake, bank, steps: [{n, stake, bank, odds, lock, ret, result}]}
function newPlan(c) {
  const p = {id: Date.now().toString(36), start: c.start, goal: c.goal, odds: c.odds, roll: c.roll, at: Date.now(),
    state: "on", stake: c.start, bank: 0, steps: []};
  savePlan(p); return p;
}
const curStep = p => p?.steps.at(-1)?.result ? null : p?.steps.at(-1) || null;
const stepLegs = s => (locks().find(x => x.id === s.lock)?.legs || []).map(nowLeg);
// settle the step in play from its locked slip; called on every render, so a result moves the plan by itself
function planTick() {
  const p = plan(); if (!p || p.state !== "on") return;
  const s = curStep(p); if (!s?.lock) return;
  const legs = stepLegs(s); if (!legs.length) return;
  const g = group(legs, null);
  const at = p.steps.length;
  if (g.word === "LANDED") {
    s.result = "win"; s.ret = s.stake * s.odds;
    const profit = s.ret - s.stake;
    if (p.roll === "half") { p.bank += profit / 2; p.stake = s.stake + profit / 2; } else p.stake = s.ret;
    if (p.stake + p.bank >= p.goal - 0.5) { p.state = "done"; event("GOAL REACHED", `${money(p.stake + p.bank)} in ${n(at, "step")}`, "win", true); }
    else event(`STEP ${at} LANDED`, `${money(p.stake)} rides on to step ${at + 1}`, "win", true);
  } else if (g.word === "FELL") {
    s.result = "lose"; p.state = "fell";
    event(`STEP ${at} FELL`, p.bank > 0 ? `The plan ends here. ${money(p.bank)} was banked on the way.` : "The plan ends here.", "lose", true);
  } else if (g.word === "VOID") {
    s.result = "void"; event(`STEP ${at} VOID`, `Every pick on it was void. ${money(s.stake)} goes again.`, "void", true);
  } else return;
  savePlan(p); track("plan_step", s.result);
}

// ------------------------------------------------------------ the screens
function planSetup() {
  const c = draftCheck();
  const chips = pchips;
  return `<div class="card asker"><div class="k">PLAN A RUN</div>
    <div class="q">Start with</div>
    <div class="inrow"><input class="field" id="p-start" inputmode="numeric" value="${esc(pdraft.start)}" aria-label="Start amount"></div>
    ${chips("start", [1000, 5000, 10000, 50000], money)}
    <div class="q">Goal</div>
    <div class="inrow"><input class="field" id="p-goal" inputmode="numeric" value="${esc(pdraft.goal)}" aria-label="Goal amount"></div>
    <div id="p-goalchips">${goalChips()}</div>
    <div class="q">Each step pays</div>
    <div class="inrow"><input class="field" id="p-odds" inputmode="decimal" value="${esc(pdraft.odds)}" aria-label="Odds per step"></div>
    ${chips("odds", PLAN_ODDS, odd)}
    <div class="q">When a step lands</div>
    <div class="seg">${[["all", "ROLL IT ALL ON"], ["half", "BANK HALF"]].map(([k, t]) => `<button data-pset="roll:${k}" class="${pdraft.roll === k ? "on" : ""}">${t}</button>`).join("")}</div>
    <div id="plan-prev">${planPreview(c)}</div></div>`;
}
const pchips = (k, vals, show) => `<div class="chips">${vals.map(v => `<button data-pset="${k}:${v}" class="${num(pdraft[k]) === num(v) ? "on" : ""}">${show(v)}</button>`).join("")}</div>`;
const goalChips = () => pchips("goal", [2, 5, 10, 100].map(x => (num(pdraft.start) || 1000) * x), money);
// a goal to suggest: rounded down to two figures, so it reads like a goal a person would set
const roundDown = v => { const f = Math.pow(10, Math.max(0, Math.floor(Math.log10(v)) - 1)); return Math.floor(v / f) * f; };
function planPreview(c) {
  if (c.err) return `<div class="bubble"><span class="who">THE MACHINE</span>${esc(c.err)}</div>`;
  const w = planWord(c.L.steps), last = c.L.steps.at(-1), fg0 = fairGoal(c.start, c.odds, c.roll), fg = fg0 && {...fg0, goal: roundDown(fg0.goal)};
  const other = PLAN_ODDS.filter(o => Math.abs(o - c.odds) > 0.001).map(o => { const L = ladder(c.start, c.goal, o, c.roll); return L.reached ? {o, n: L.steps.length, w: planWord(L.steps)} : null; }).filter(Boolean);
  const said = [`${n(c.L.steps.length, "step")} at ${odd(c.odds)} each takes ${money(c.start)} to ${money(last.ret + last.bank)}.`,
    `${w.word.charAt(0) + w.word.slice(1).toLowerCase()}: ${w.say}`,
    fg && fg.goal < c.goal ? `From ${money(c.start)} at ${odd(c.odds)}, the biggest goal it calls a fair shot is about ${money(fg.goal)} (${n(fg.n, "step")}).` : ""].filter(Boolean);
  return `<div class="bubble ol-${w.k}"><span class="who">THE MACHINE · ${w.word}</span>${said.map(esc).join(" ")}</div>
    ${other.length ? `<div class="k" style="margin:14px 0 8px">OTHER STEP SIZES</div><div class="chips">${other.map(x => `<button data-pset="odds:${x.o}">${odd(x.o)} · ${x.n} STEPS · <span class="ol-${x.w.k}">${x.w.word}</span></button>`).join("")}</div>` : ""}
    ${ladderTable(c.L.steps, c.roll, null)}
    ${fg && fg.goal < c.goal ? `<button class="btn wide" data-pset="goal:${Math.floor(fg.goal)}" style="margin-top:12px">USE THE FAIR-SHOT GOAL · ${money(fg.goal)}</button>` : ""}
    <button class="btn go wide" data-plan="start" style="margin-top:10px">START THIS PLAN</button>
    <p class="note">A plan only reaches the goal if every step lands; one fall ends it. Stake only what you'd happily lose.</p>`;
}
function ladderTable(steps, roll, from) {
  const half = roll === "half";
  return `<div class="ladder ${half ? "half" : ""}"><div class="lr lh"><span>STEP</span><span>STAKE</span><span>×</span><span>RETURN</span>${half ? "<span>BANKED</span>" : ""}</div>
    ${steps.map((s, i) => `<div class="lr ${s.result ? "r-" + s.result : ""} ${s.now ? "now" : ""}"><span>${(from || 0) + i + 1}</span><span class="num">${money(s.stake)}</span><span class="num">${odd(s.odds)}</span><span class="num"><b>${s.result === "lose" ? "fell" : money(s.ret ?? s.stake * s.odds)}</b></span>${half ? `<span class="num dim">${money(s.bank || 0)}</span>` : ""}</div>`).join("")}</div>`;
}
function planActive(p) {
  const s = curStep(p), done = p.steps.filter(x => x.result === "win").length;
  const ahead = ladder(p.stake, p.goal, p.odds, p.roll, p.bank).steps;
  const total = done + ahead.length;
  const pot = p.stake + p.bank, w = planWord(ahead);
  let h = `<div class="ticket"><div class="hd"><div><div class="k">MY PLAN · STEP ${Math.min(done + 1, total)} OF ${total}</div>
      <div class="o num">${money(pot)}</div><div class="dim sm">of ${money(p.goal)} · started with ${money(p.start)}${p.bank ? ` · ${money(p.bank)} banked` : ""}</div></div>
      <span class="pill ${s?.lock ? "live" : ""}">${s?.lock ? "IN PLAY" : "READY"}</span></div>
    <div class="segs">${Array.from({length: total}, (_, i) => `<i class="${i < done ? "win" : i === done && s?.lock ? "in" : ""}"></i>`).join("")}</div>
    <div class="bubble ol-${w.k}"><span class="who">THE MACHINE · FROM HERE, ${w.word}</span>${esc(w.say)}</div></div>`;
  if (s?.lock) {
    const legs = stepLegs(s), g = group(legs, null);
    h += `<div class="sec"><span class="k">STEP ${p.steps.length} · STAKE ${money(s.stake)} TO RETURN ${money(s.stake * s.odds)}</span></div>
      <div class="ticket ${g.cls && g.cls !== "in" ? "b-" + g.cls : ""}"><div class="hd"><div><div class="k">THE STEP'S SLIP</div><div class="o num">${odd(s.odds)}</div></div>${pillG(g)}</div>
      <div class="segs">${legs.map(l => `<i class="${how(l) || (st(l) === "in" ? "in" : "")}"></i>`).join("")}</div>
      ${legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${esc(l.home)} v ${esc(l.away)}</div></div>
        <div class="r"><b>${odd(l.odds)}</b><small>${when(l)}</small></div></div>`).join("")}
      <div class="acts"><button class="btn" data-lshare="${esc(s.lock)}">${SHARE_WORD}</button><button class="btn" data-plan="unlink">NOT PLACED</button></div></div>
      <p class="note">The plan moves by itself when the results are in: a landed step rolls on, a fallen one ends it.</p>`;
  } else {
    const o = pbuilt?.options?.[0], ol = o ? outlook(o.legs.map(c => c.leg)) : null;
    h += `<div class="sec"><span class="k">STEP ${p.steps.length + 1} · STAKE ${money(p.stake)} AT ${odd(p.odds)}</span></div>
      <div class="card">${pbuilt ? `<div class="bubble ${ol ? "ol-" + ol.k : ""}"><span class="who">THE MACHINE</span>${esc([pbuilt.say, ol ? `${ol.word.charAt(0) + ol.word.slice(1).toLowerCase()}: ${ol.say}` : ""].filter(Boolean).join(" "))}</div>` :
        `<div class="bubble"><span class="who">THE MACHINE</span>Ready when you are. I'll build a ${odd(p.odds)} slip from the matches that haven't started.</div>`}
      ${o ? o.legs.map(c => `<div class="leg"><div><div class="what">${esc(said(c.leg))}</div>${bkTag(c.leg)}<div class="who">${esc(c.leg.home)} v ${esc(c.leg.away)} · ${hhmm(c.leg.kickoff)}</div></div>
        <div class="r"><b>${odd(c.odds)}</b>${bandTag(c.leg)}</div></div>`).join("") + `<div class="total"><span class="k">${n(o.legs.length, "PICK")} · RETURNS ${money(p.stake * o.tot)}</span><span class="o num" style="font-size:28px">${odd(o.tot)}</span></div>` : ""}
      <div class="acts">${o ? `${pbuilt.another ? `<button class="btn" data-plan="another">ANOTHER</button>` : ""}<button class="btn go" data-plan="lock">LOCK STEP ${p.steps.length + 1}</button>` : `<button class="btn go" data-plan="build">BUILD STEP ${p.steps.length + 1}</button>`}</div></div>`;
  }
  h += `<div class="sec"><span class="k">THE LADDER</span><span class="k">${done} OF ${total} LANDED</span></div>`
    + ladderTable([...p.steps.filter(x => x.result), ...ahead.map((x, i) => ({...x, now: i === 0}))], p.roll, null)
    + `<button class="btn wide" data-plan="end" style="margin-top:14px">END THIS PLAN</button>`;
  return h;
}
function planOver(p) {
  const won = p.state === "done", landed = p.steps.filter(x => x.result === "win").length;
  const head = won ? `GOAL REACHED · ${money(p.stake + p.bank)}` : p.state === "fell" ? `FELL AT STEP ${p.steps.length}` : "PLAN ENDED";
  const say = won ? `${n(landed, "step")} landed in a row, from ${money(p.start)} to ${money(p.stake + p.bank)}. Take it out before you plan again.`
    : p.state === "fell" ? `${landed ? n(landed, "step") + " landed before this one fell." : "The first step fell."}${p.bank ? ` ${money(p.bank)} was banked on the way.` : ""} That is how most plans end; it is the price of the ladder, not a mistake.`
    : `Ended after ${n(landed, "landed step")}.`;
  return `<div class="ticket ${won ? "b-win" : p.state === "fell" ? "b-lose" : ""}"><div class="hd"><div><div class="k">MY PLAN</div><div class="o num ${won ? "c-win" : p.state === "fell" ? "c-lose" : ""}" style="font-size:26px">${head}</div></div></div>
    <div class="bubble"><span class="who">THE MACHINE</span>${esc(say)}</div>
    ${ladderTable(p.steps, p.roll, null)}
    <div class="acts"><button class="btn" data-plan="again">TRY AGAIN</button><button class="btn go" data-plan="new">NEW PLAN</button></div></div>`;
}
function planHtml() {
  const p = plan();
  if (!p) return planSetup();
  return p.state === "on" ? planActive(p) : planOver(p);
}
// the Today screen's line about the plan
function planCard() {
  const p = plan(); if (!p || p.state !== "on") return "";
  const done = p.steps.filter(x => x.result === "win").length, total = done + ladder(p.stake, p.goal, p.odds, p.roll, p.bank).steps.length, s = curStep(p);
  return `<button class="card next press" style="margin-top:10px" data-plango><div><div class="k">MY PLAN · STEP ${Math.min(done + 1, total)} OF ${total}</div>
    <div class="m">${s?.lock ? `In play: ${money(s.stake)} to return ${money(s.stake * s.odds)}` : `Next: ${money(p.stake)} at ${odd(p.odds)}`}</div></div><div class="t num">${money(p.stake + p.bank)}</div></button>`;
}

// ------------------------------------------------------------ what the buttons do
function planAct(a, el) {
  const p = plan();
  if (a === "start") { const c = draftCheck(); if (c.err) return toast(c.err); newPlan(c); pbuilt = null; track("plan_start", `${c.L.steps.length}x${c.odds} ${c.roll}`); toast("Plan started. Build step 1 when you're ready."); }
  else if (a === "build" || a === "another") {
    if (!p) return;
    if (a === "another" && pbuilt?.another) { const o = pbuilt.another(); if (o) pbuilt.options = [o]; }
    else pbuilt = slipFor(p.odds, allPicks());
    if (!pbuilt.options?.length) toast(pbuilt.say || "No slip can be built right now.");
  }
  else if (a === "lock") {
    const o = pbuilt?.options?.[0]; if (!p || !o || !armed(el)) return;
    lockNow(o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]), "plan");
    p.steps.push({stake: p.stake, bank: p.bank, odds: o.tot, lock: locks().at(-1).id});
    savePlan(p); pbuilt = null;
  }
  else if (a === "unlink") { const s = curStep(p); if (!s || !armed(el)) return; p.steps.pop(); savePlan(p); toast("The step is free again. The locked slip stays in My slip."); }
  else if (a === "end") { if (!p || !armed(el)) return; p.state = "ended"; savePlan(p); track("plan_end", String(p.steps.length)); }
  else if (a === "again") { if (!p) return; newPlan({start: p.start, goal: p.goal, odds: p.odds, roll: p.roll}); pbuilt = null; }
  else if (a === "new") { savePlan(null); pbuilt = null; }
  renderSlip(); window.scrollTo(0, 0);
}
function planSet(v) {
  const [k, x] = v.split(":");
  pdraft[k] = x;
  if (k === "start") pdraft.goal = String(Math.max(num(pdraft.goal) || 0, num(x) * 2));
  saveDraft(); renderSlip();
}
// typing updates the preview only, so the field keeps its focus
function planType(el) {
  const k = {"p-start": "start", "p-goal": "goal", "p-odds": "odds"}[el.id]; if (!k) return false;
  pdraft[k] = el.value; saveDraft();
  const box = $("#plan-prev"); if (box) box.innerHTML = planPreview(draftCheck());
  $$(`[data-pset^="${k}:"]`).forEach(b => b.classList.toggle("on", num(b.dataset.pset.split(":")[1]) === num(el.value)));
  if (k === "start") { const g = $("#p-goalchips"); if (g) g.innerHTML = goalChips(); }
  return true;
}
