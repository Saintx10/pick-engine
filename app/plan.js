'use strict';
// ------------------------------------------------------------ A PLAN: a tower of steps from a start to a goal
// 18 Dec 2026 (Michael: "make it easier"). The person sets two numbers and a pace. THE MACHINE stacks the steps,
// says how many days the tower should take (from how the board's kickoffs fall: a step has to settle before the
// next one starts, so a night with early and late games fits more than one), how long a shot the whole of it is
// (words, never a number: Admin rule 5), and picks every step's slip by itself from the next kickoff window, or
// from a live call that fits. A step that lands moves the money on; one that falls ends the plan.
// Everything stays on this phone (localStorage); nothing about money ever leaves it.
const PLAN_KEY = "bb-plan";
const PACES = [[1.5, "CALM"], [2, "STEADY"], [3, "BOLD"]];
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
// the plan builds itself: whenever no step is in play, THE MACHINE picks the next one from the board and locks it,
// with no tap. It runs on every render and every few minutes, so steps appear as the day's windows open.
function planBuild(now = Date.now()) {
  const p = plan(); if (!p || p.state !== "on" || curStep(p)) return false;
  const b = autoStep(p, now), o = b?.options?.[0]; if (!o) return false;
  const first = Math.min(...o.legs.map(c => +new Date(c.leg.kickoff)));
  if (!(first - now < 18 * 3600e3)) return false;      // the next window, not a day ahead
  const entries = o.legs.map(c => [c.key, findLeg(c.key)]).filter(x => x[1]); if (!entries.length) return false;
  lockSlip(entries); track("plan_step", "built");
  p.steps.push({stake: p.stake, bank: p.bank, odds: o.tot, lock: locks().at(-1).id, auto: 1}); savePlan(p); pbuilt = null;
  const x = locks().at(-1);
  remember(x.legs.map(l => l.key), true).then(code => { if (!code) return; const a = locks(); const y = a.find(z => z.id === x.id); if (y) { y.code = code; saveLocks(a); } });
  event(`STEP ${p.steps.length} IS READY`, `${money(p.stake)} at ${odd(o.tot)}. This is the step. Play it.`, "in", true);
  return true;
}

// ------------------------------------------------------------ days: how many steps fit in a day
// A step's picks must all finish before the next step starts, so the board's kickoffs are read as windows: a
// window takes matches that start within an hour of its first, and the next window opens once the last match of
// this one is over (about 115 minutes after it kicks off). A window helps only if it holds enough matches for
// a step at this pace (a pick pays about 1.35, so a 2.00 step needs about 3 matches).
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
const legsFor = odds => Math.max(1, Math.ceil(Math.log(odds) / Math.log(1.35) - 0.05));
function perDay(odds) {
  const w = windows(allPicks()).filter(x => x.picks.length >= legsFor(odds)).length;
  return Math.max(1, Math.min(4, w || 1));
}
const daysFor = (steps, odds) => Math.ceil(steps / perDay(odds));

// ------------------------------------------------------------ the step's slip, picked by THE MACHINE
// From the next window that can make the step (so it settles early and the next step can still be played today),
// widening window by window; a live call open now that pays the step is offered first, because it settles soonest.
function autoStep(p, now = Date.now()) {
  const open = allPicks().filter(x => st(x) === "" && x.kickoff && new Date(x.kickoff) - now > 5 * 60e3);
  const W = windows(open);
  let got = null;
  for (let i = 0; i < W.length && !got; i++) {
    const pool = W.slice(0, i + 1).flatMap(w => w.picks), b = slipFor(p.odds, pool, now), o = b.options?.[0];
    if (o && o.tot >= p.odds * 0.97) got = {...b, from: W[0].first};
  }
  if (!got) got = slipFor(p.odds, open, now);
  const call = htOpen().map(c => ({c, o: c.options.find(o => o.odds >= p.odds * 0.95 && o.odds <= p.odds * 1.3)})).find(x => x.o);
  if (call) got.call = {key: legKey(call.c.fixture_id, "ht-" + call.o.id), label: call.o.label, odds: call.o.odds, home: call.c.home, away: call.c.away, at: call.c.at, left: call.c.left};
  return got;
}

// ------------------------------------------------------------ the screens
const tw = (cls, nTxt, mid, right, small = "") => `<div class="tw ${cls}"><span class="n">${nTxt}</span><span>${mid}${small ? `<br><small>${small}</small>` : ""}</span><b>${right}</b></div>`;
// the tower: steps grouped by the day they should fall on, the goal on top
function tower(steps, odds, goal, from = 0, now = -1) {
  const per = perDay(odds), out = [];
  steps.forEach((s, i) => {
    const k = from + i;
    if (k % per === 0) out.push(`<div class="day">DAY ${Math.floor(k / per) + 1}</div>`);
    const cls = s.result ? s.result : k === now ? "now" : "";
    out.push(tw(cls, String(k + 1).padStart(2, "0"), `${money(s.stake)} <span class="mute">×</span> ${odd(s.odds)}`, s.result === "lose" ? "FELL" : money(s.ret ?? s.stake * s.odds),
      s.result === "win" ? "LANDED" : s.result === "void" ? "VOID, AGAIN" : k === now ? "THIS STEP" : ""));
  });
  return `<div class="tower">${out.join("")}${tw("goal", "◆", "THE GOAL", money(goal))}</div>`;
}
const stepperField = (id, v, label) => `<div class="stepper"><button data-pstep="${id}:-" aria-label="Less">−</button><input id="${id}" inputmode="numeric" value="${esc(money(num(v) || 0).replace(MONEY, ""))}" aria-label="${label}"><button data-pstep="${id}:+" aria-label="More">+</button></div>`;
function planSetup() {
  return `<h2 class="title">Plan</h2><p class="sub">Two numbers and a pace. The Machine stacks the steps and picks every one.</p>
    <div class="asker"><div class="q">Start with</div>${stepperField("p-start", pdraft.start, "Start amount")}
    <div class="q">Reach</div>${stepperField("p-goal", pdraft.goal, "Goal amount")}
    <div class="q">Pace · what each step pays</div>
    <div class="pace">${PACES.map(([o, w]) => `<button data-pset="odds:${o}" class="${num(pdraft.odds) === o ? "on" : ""}"><b>${odd(o)}</b><span>${w}</span></button>`).join("")}</div>
    <div class="q">When a step lands</div>
    <div class="seg">${[["all", "ROLL IT ALL ON"], ["half", "BANK HALF"]].map(([k, t]) => `<button data-pset="roll:${k}" class="${pdraft.roll === k ? "on" : ""}">${t}</button>`).join("")}</div></div>
    <div id="plan-prev">${planPreview(draftCheck())}</div>`;
}
const roundDown = v => { const f = Math.pow(10, Math.max(0, Math.floor(Math.log10(v)) - 1)); return Math.floor(v / f) * f; };
function planPreview(c) {
  if (c.err) return `<div class="bubble"><span class="who">THE MACHINE</span>${esc(c.err)}</div>`;
  const w = planWord(c.L.steps), steps = c.L.steps.length, days = daysFor(steps, c.odds), per = perDay(c.odds);
  const fg0 = fairGoal(c.start, c.odds, c.roll), fg = fg0 && {...fg0, goal: roundDown(fg0.goal)};
  return `<div class="trio" style="margin-top:18px"><div><span class="k">STEPS</span><b class="num">${steps}</b></div><div><span class="k">DAYS</span><b class="num">${days}</b></div><div><span class="k">EACH</span><b class="num">${odd(c.odds)}</b></div></div>
    <div class="bubble ol-${w.k}"><span class="who">THE MACHINE · ${w.word}</span>${esc(`${w.say} ${per > 1 ? `Tonight's kickoffs fit ${per} steps a day at this pace.` : "About one step a day at this pace."}`)}</div>
    ${fg && fg.goal < c.goal ? `<button class="more wide" data-pset="goal:${Math.floor(fg.goal)}">A FAIR SHOT FROM HERE: ${money(fg.goal)} IN ${n(fg.n, "STEP")}</button>` : ""}
    ${tower(c.L.steps, c.odds, c.goal)}
    <button class="btn go wide" data-plan="start" style="margin-top:14px">START THE TOWER</button>
    <p class="note">The goal comes only if every step lands; one fall ends it. Stake only what you'd happily lose.</p>`;
}
function stepCard(p, s) {
  const legs = stepLegs(s), g = group(legs, null);
  return `<div class="ticket ${g.cls && g.cls !== "in" ? "b-" + g.cls : ""}"><div class="hd"><div><div class="k">STEP ${p.steps.length} · ${s.auto ? "BUILT FOR YOU · " : ""}IN PLAY</div><div class="o num">${money(s.stake * s.odds)}</div><div class="dim sm">${money(s.stake)} at ${odd(s.odds)}</div></div>${pillG(g)}</div>
    <div class="segs">${legs.map(l => `<i class="${how(l) || (st(l) === "in" ? "in" : "")}"></i>`).join("")}</div>
    ${legs.map(l => `<div class="leg"><div><div class="what ${how(l) ? "c-" + how(l) : ""}">${esc(said(l))}</div>${bkTag(l)}<div class="who">${vs(l.home, l.away, l.home_logo, l.away_logo)}</div></div>
      <div class="r"><b>${odd(l.odds)}</b><small>${when(l)}</small></div></div>`).join("")}
    <div class="acts"><button class="btn" data-lshare="${esc(s.lock)}">${SHARE_WORD}</button></div></div>
    <p class="note">Built and locked by itself. Play it. The next step builds itself when this one lands.</p>`;
}
function nextCard(p) {
  const stale = pbuilt?.options?.[0]?.legs?.some(c => !c.leg.kickoff || new Date(c.leg.kickoff) - Date.now() < 5 * 60e3);
  if (!pbuilt || stale || !pbuilt.options?.length) pbuilt = autoStep(p);
  const o = pbuilt?.options?.[0], ol = o ? outlook(o.legs.map(c => c.leg)) : null, cl = pbuilt?.call;
  let h = "";
  if (cl) h += `<div class="card alert"><div class="k c-in">A LIVE CALL FITS STEP ${p.steps.length + 1} · ${cl.left || 1} MIN LEFT</div>
    <div class="callpk"><div><div class="w" style="font-weight:600">${esc(cl.label)}</div><div class="dim sm">${vs(cl.home, cl.away, cl.home_logo, cl.away_logo)} · ${esc(cl.at)}</div></div><b class="x num c-in" style="font-size:22px">${odd(cl.odds)}</b></div>
    <button class="btn wide" data-plan="call" style="margin-top:12px">USE THE LIVE CALL</button></div>`;
  if (!o) return h + `<div class="bubble solo"><span class="who">THE MACHINE · STEP ${p.steps.length + 1}</span>${esc(pbuilt?.say || "")} I'll pick step ${p.steps.length + 1} from tomorrow's board after tonight's run.</div>`;
  return h + `<div class="ticket" style="margin-top:8px"><div class="hd"><div><div class="k">STEP ${p.steps.length + 1} · PICKED FOR YOU${pbuilt.from ? " · FROM " + hhmm(new Date(pbuilt.from).toISOString()) : ""}</div><div class="o num">${money(p.stake * o.tot)}</div><div class="dim sm">${money(p.stake)} at ${odd(o.tot)}</div></div>${ol ? `<span class="pill ol-${ol.k}">${ol.word}</span>` : ""}</div>
    ${o.legs.map(c => `<div class="leg"><div><div class="what">${esc(said(c.leg))}</div>${bkTag(c.leg)}<div class="who">${vs(c.leg.home, c.leg.away, c.leg.home_logo, c.leg.away_logo)} · ${hhmm(c.leg.kickoff)}</div></div>
      <div class="r"><b>${odd(c.odds)}</b></div></div>`).join("")}
    </div><p class="note">It locks by itself when its window opens.</p>`;
}
function planActive(p) {
  const s = curStep(p), done = p.steps.filter(x => x.result === "win").length;
  const ahead = ladder(p.stake, p.goal, p.odds, p.roll, p.bank).steps, total = done + ahead.length, w = planWord(ahead);
  const daysLeft = daysFor(ahead.length, p.odds);
  let h = `<h2 class="title">Plan</h2>
    <div class="trio"><div><span class="k">NOW</span><b class="num" style="font-size:22px">${money(p.stake + p.bank)}</b></div><div><span class="k">STEP</span><b class="num">${Math.min(done + 1, total)}<span class="mute" style="font-size:16px">/${total}</span></b></div><div><span class="k">DAYS LEFT</span><b class="num">${daysLeft}</b></div></div>
    <div class="bar" style="margin:12px 0 0">${Array.from({length: total}, (_, i) => `<i class="${i < done ? "win" : i === done && s?.lock ? "in" : ""}"></i>`).join("")}</div>
    <p class="dim sm" style="margin-top:8px">${money(p.start)} to ${money(p.goal)}${p.bank ? ` · ${money(p.bank)} banked` : ""} · from here, <span class="ol-${w.k}">${w.word.toLowerCase()}</span></p>`;
  h += s?.lock ? stepCard(p, s) : nextCard(p);
  h += `<div class="sec"><span class="k">THE TOWER</span><span class="k">${done} OF ${total} LANDED</span></div>`
    + tower([...p.steps.filter(x => x.result), ...ahead], p.odds, p.goal, 0, p.steps.filter(x => x.result).length)
    + `<button class="btn wide" data-plan="end" style="margin-top:14px">END THIS PLAN</button>`;
  return h;
}
function planOver(p) {
  const won = p.state === "done", landed = p.steps.filter(x => x.result === "win").length;
  const head = won ? money(p.stake + p.bank) : p.state === "fell" ? `STEP ${p.steps.length}` : "ENDED";
  const say = won ? `${n(landed, "step")} landed in a row, from ${money(p.start)} to ${money(p.stake + p.bank)}. Take it out before you plan again.`
    : p.state === "fell" ? `${landed ? n(landed, "step") + " landed before this one fell." : "The first step fell."}${p.bank ? ` ${money(p.bank)} was banked on the way.` : ""} That is how most towers end; it is the price of the climb, not a mistake.`
    : `Ended after ${n(landed, "landed step")}.`;
  return `<h2 class="title">Plan</h2><div class="ticket ${won ? "b-win" : p.state === "fell" ? "b-lose" : ""}"><div class="k">${won ? "GOAL REACHED" : p.state === "fell" ? "IT FELL AT" : "THE PLAN"}</div>
    <div class="o num ${won ? "c-win" : p.state === "fell" ? "c-lose" : ""}">${head}</div>
    <div class="bubble"><span class="who">THE MACHINE</span>${esc(say)}</div>
    <div class="acts"><button class="btn" data-plan="again">SAME AGAIN</button><button class="btn go" data-plan="new">NEW PLAN</button></div></div>
    ${tower(p.steps, p.odds, p.goal)}`;
}
function planHtml() {
  const p = plan();
  return (!p ? planSetup() : p.state === "on" ? planActive(p) : planOver(p))
    + `<div class="sec"><span class="k">OR ONE SLIP</span></div><button class="card next press" data-go="slip"><div><div class="k">MY SLIP</div><div class="m">Tell it the odds you want; it builds the slip</div></div><div class="t num">›</div></button>`;
}
function renderPlan() { const y = window.scrollY; $("#s-plan").innerHTML = planHtml(); window.scrollTo(0, y); }
// the BOX screen's line about the plan
function planCard() {
  const p = plan(); if (!p || p.state !== "on") return "";
  const done = p.steps.filter(x => x.result === "win").length, total = done + ladder(p.stake, p.goal, p.odds, p.roll, p.bank).steps.length, s = curStep(p);
  return `<button class="card next press" style="margin-top:8px" data-go="plan"><div style="min-width:0"><div class="k">PLAN · STEP ${Math.min(done + 1, total)} OF ${total}</div>
    <div class="m">${s?.lock ? `In play: ${money(s.stake)} to ${money(s.stake * s.odds)}` : `Step ${p.steps.length + 1} is picked and ready`}</div>
    <div class="bar" style="margin:10px 0 0;height:4px">${Array.from({length: total}, (_, i) => `<i class="${i < done ? "win" : i === done && s?.lock ? "in" : ""}"></i>`).join("")}</div></div><div class="t num">${money(p.stake + p.bank)}</div></button>`;
}

// ------------------------------------------------------------ what the buttons do
function planAct(a, el) {
  const p = plan();
  if (a === "start") { const c = draftCheck(); if (c.err) return toast(c.err); newPlan(c); pbuilt = null; track("plan_start", `${c.L.steps.length}x${c.odds} ${c.roll}`); planBuild(); toast("The tower is up. It builds every step by itself."); }
  else if (a === "call") {
    const c = pbuilt?.call, leg = c && findLeg(c.key); if (!p || !leg || !armed(el)) return;
    lockNow([[c.key, leg]], "plan_live");
    p.steps.push({stake: p.stake, bank: p.bank, odds: leg.odds, lock: locks().at(-1).id}); savePlan(p); pbuilt = null;
  }
  else if (a === "end") { if (!p || !armed(el)) return; p.state = "ended"; savePlan(p); track("plan_end", String(p.steps.length)); }
  else if (a === "again") { if (!p) return; newPlan({start: p.start, goal: p.goal, odds: p.odds, roll: p.roll}); pbuilt = null; }
  else if (a === "new") { savePlan(null); pbuilt = null; }
  renderPlan(); window.scrollTo(0, 0);
}
function planSet(v) {
  const [k, x] = v.split(":");
  pdraft[k] = x;
  if (k === "start") pdraft.goal = String(Math.max(num(pdraft.goal) || 0, num(x) * 2));
  saveDraft(); renderPlan();
}
// − and +: a step that feels like a person's (1,000s for thousands, 10,000s for tens of thousands)
function planStep(v) {
  const [id, dir] = v.split(":"), k = id === "p-start" ? "start" : "goal", cur = num(pdraft[k]) || 0;
  const unit = Math.pow(10, Math.max(2, Math.floor(Math.log10(Math.max(cur, 100))) - (cur >= 2 * Math.pow(10, Math.floor(Math.log10(Math.max(cur, 1)))) ? 0 : 1)));
  pdraft[k] = String(Math.max(unit, dir === "+" ? Math.floor(cur / unit) * unit + unit : Math.ceil(cur / unit) * unit - unit));
  saveDraft(); renderPlan();
}
// typing updates the numbers below only, so the field keeps its focus
function planType(el) {
  const k = {"p-start": "start", "p-goal": "goal"}[el.id]; if (!k) return false;
  pdraft[k] = String(num(el.value) || ""); saveDraft();
  const box = $("#plan-prev"); if (box) box.innerHTML = planPreview(draftCheck());
  return true;
}
