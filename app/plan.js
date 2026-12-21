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

// ------------------------------------------------------------ the screen (Night Instrument, 22 Dec 2026)
const okPlan = (start, goal) => start >= 1 && goal > start && stepsFor(start, goal) <= PLAN_MAX_STEPS;
const pfield = (id, v, label, mode = "decimal") => `<div><label class="t" for="${id}">${label}</label><input class="field" id="${id}" inputmode="${mode}" autocomplete="off" value="${esc(v)}" style="text-align:center"></div>`;
function planSetup() {
  return `<div class="row">${pfield("p-start", pdraft.start, "You have")}${pfield("p-goal", pdraft.goal, "Target")}</div>${pfield("p-step", pdraft.step || "1.60", "Odds per step")}
    <div class="chips" style="margin-top:10px">${["1.30", "1.60", "2.00", "3.00"].map(v => `<button data-act="pstep:${v}" class="${odd(STEP()) === v ? "on" : ""}">${v}</button>`).join("")}</div>
    <div id="plan-prev">${planPreview(num(pdraft.start), num(pdraft.goal))}</div>`;
}
function planPreview(start, goal) {
  if (!(start >= 1)) return `<p class="note">Type what you have, like 10k.</p>`;
  if (!(goal > start)) return `<p class="note">The target has to be more than what you have.</p>`;
  if (!okPlan(start, goal)) return `<p class="note">More than ${PLAN_MAX_STEPS} steps. A smaller target, please.</p>`;
  const r = route(start, goal);
  return `<div class="row eq" style="margin-top:18px;text-align:center"><div class="panel"><b class="big" style="font-size:34px">${r.n}</b><p class="t" style="margin-top:6px">${r.n === 1 ? "step" : "steps"}</p></div>
      <div class="panel"><b class="big" style="font-size:34px">${r.days}</b><p class="t" style="margin-top:6px">${r.days === 1 ? "day" : "days"}</p></div></div>
    <p class="note" style="text-align:center">${r.today ? `Today can carry ${Math.min(r.today, r.n)} of them.` : "Starts tomorrow: no step left today finishes in time."}</p>
    ${rail(start, goal)}<button class="btn go wide" data-act="plan:start" style="margin-top:18px">Start</button>`;
}
// the exact lineup of bets as a rail: what goes on each step and what it returns
function rail(start, goal, at = -1) {
  const rows = []; let v = start;
  while (v < goal - 0.5 && rows.length < PLAN_MAX_STEPS) { const o = Math.min(STEP(), Math.max(1.3, goal / v)); rows.push([v, o, v * o]); v *= o; }
  const show = rows.length > 8 ? [...rows.slice(0, 6).map((r, i) => [i, r]), null, [rows.length - 1, rows.at(-1)]] : rows.map((r, i) => [i, r]);
  return `<div style="margin:18px 4px 0">${show.map(x => x ? `<div class="row" style="gap:14px;padding:8px 0">
    <span style="flex:none;width:12px;height:12px;border-radius:50%;border:2px solid var(--${x[0] < at ? "win" : x[0] === at ? "sig" : "faint"});${x[0] < at ? "background:var(--win)" : ""}"></span>
    <span class="num" style="flex:3;font-size:15px">${money(x[1][0])} <span class="dim">at ${odd(x[1][1])}</span></span><b class="num" style="text-align:right">${money(x[1][2])}</b></div>`
    : `<p class="t" style="padding:4px 0 4px 26px">…</p>`).join("")}</div>`;
}
function planActive(p) {
  const s = curStep(p), r = route(p.stake, p.goal), legs = s?.lock ? stepLegs(s) : [], g = legs.length ? group(legs, null) : null;
  let h = ring([[Math.log(p.stake / p.start) / Math.log(p.goal / p.start), "a-sig"]], `<div class="big" style="font-size:30px">${money(p.stake)}</div><p class="t" style="margin-top:8px">of ${money(p.goal)} · ${n(r.n, "step")} left</p>`);
  if (s?.lock) h += sec(`Step ${p.steps.length}`, `${money(s.stake)} at ${odd(s.odds)}`) + legs.map(l => legRow(l)).join("")
    + `<div class="row" style="margin-top:12px"><span class="big" style="font-size:30px">${money(s.stake * s.odds)}</span><span style="flex:none">${pillG(g)}</span></div>
      <button class="btn wide" data-act="lshare:${esc(s.lock)}" style="margin-top:12px">Share this step</button>`;
  else h += `<p class="note" style="text-align:center">${routeSay(r)} The next step builds itself when its window opens.</p>`;
  return h + `<button class="btn warn wide" data-act="plan:end" style="margin-top:14px">End this plan</button>`;
}
function planOver(p) {
  const won = p.state === "done", landed = p.steps.filter(x => x.result === "win").length;
  return ring([[won ? 1 : Math.log(p.stake / p.start) / Math.log(p.goal / p.start), won ? "a-win" : "a-lose"]], `<div class="big" style="font-size:30px">${money(p.stake)}</div><p class="t" style="margin-top:8px">${won ? "Target reached" : p.state === "fell" ? `Step ${p.steps.length} fell` : "Ended"}</p>`)
    + `<p class="note" style="text-align:center">${n(landed, "step")} landed.</p><button class="btn go wide" data-act="plan:new" style="margin-top:14px">New plan</button>`;
}
function planHtml() { const p = plan(); return !p ? planSetup() : p.state === "on" ? planActive(p) : planOver(p); }
ACT.plan = (a, el) => {
  const p = plan();
  if (a === "start") { const start = num(pdraft.start), goal = num(pdraft.goal); if (!okPlan(start, goal)) return;
    savePlan({start, goal, step: STEP(), at: Date.now(), state: "on", stake: start, steps: []}); track("plan_start", String(stepsFor(start, goal))); planBuild(); toast("Plan started"); }
  else if (a === "end") { if (!p || !armed(el)) return; p.state = "ended"; savePlan(p); track("plan_end", String(p.steps.length)); }
  else if (a === "new") savePlan(null);
  render(); window.scrollTo(0, 0);
};
ACT.pstep = v => { pdraft.step = v; saveDraft(); render(); };
// typing updates the preview only, so the field keeps its focus
function planType(el) {
  const k = {"p-start": "start", "p-goal": "goal", "p-step": "step"}[el.id]; if (!k) return false;
  pdraft[k] = el.value; saveDraft();
  const box = $("#plan-prev"); if (box) box.innerHTML = planPreview(num(pdraft.start), num(pdraft.goal));
  return true;
}
