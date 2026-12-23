// THE MONEY PLAN: what you have, what you want, the odds per step. The Machine works out the steps and builds each one by
// itself, from matches that finish before the next step starts. One that falls ends the plan. It never leaves this phone.
'use strict';
const PLAN = "bb-plan", MAX_STEPS = 40;
const money = v => "₦" + Math.round(v).toLocaleString("en-NG");
const plan = () => json(PLAN, null), savePlan = p => store.set(PLAN, JSON.stringify(p));
const draft = {start: "10k", goal: "50k", step: "1.6", ...json("bb-plan-draft", {})};
const num = v => { const m = /^\s*([\d.,]+)\s*([km]?)/i.exec(String(v || "")); return m ? parseFloat(m[1].replace(/,/g, "")) * ({k: 1e3, m: 1e6}[m[2].toLowerCase()] || 1) : NaN; };
const stepOdds = v => { const x = parseFloat(String(v || "").replace(",", ".")); return x >= 1.3 && x <= 10 ? x : 1.6; };
const stepsFor = (a, b, o) => Math.max(1, Math.ceil(Math.log(b / a) / Math.log(o) - 1e-9));
// today's kickoffs in groups, each over before the next begins
function windows(now = Date.now()) {
  const out = []; let cur = null;
  for (const p of byKick(allPicks()).filter(p => st(p) === "" && p.book && new Date(p.kickoff) - now > 5 * 60e3)) { const k = +new Date(p.kickoff);
    if (cur && k < cur.first + 36e5) { cur.picks.push(p); cur.last = k; } else if (!cur || k >= cur.last + 115 * 6e4) out.push(cur = {first: k, last: k, picks: [p]}); }
  return out;
}
const canCarry = (o, w) => slipFor(o, w.picks).options[0];
const stepLegs = s => (locks().find(x => x.id === s?.lock)?.legs || []).map(nowLeg);
function planTick() {
  const p = plan(); if (!p || p.state !== "on" || !T) return;
  const s = p.steps.at(-1), r = s && !s.result ? overall(stepLegs(s)) : "";
  if (s && !s.result) { if (!["win", "lose", "void"].includes(r) || !stepLegs(s).length) return;
    s.result = r; if (r === "win") { p.stake = s.stake * total(stepLegs(s).filter(l => st(l) !== "void")); if (p.stake >= p.goal - .5) p.state = "done"; } else if (r === "lose") p.state = "fell";
    track("plan_step", r); }
  if (p.state === "on") { const want = Math.max(1.3, Math.min(p.step, p.goal / p.stake)), o = windows().map(w => canCarry(want, w)).find(Boolean);
    if (o) { const x = lockSlip(o.legs.map(l => l.key), "Plan"); if (x) p.steps.push({stake: p.stake, odds: o.tot, lock: x.id}); } }
  savePlan(p);
}
function planPreview() {
  const a = num(draft.start), b = num(draft.goal), o = stepOdds(draft.step);
  if (!(a >= 1) || !(b > a)) return `<p class="note">Type what you have and a bigger target, like 10k and 50k.</p>`;
  const n = stepsFor(a, b, o); if (n > MAX_STEPS) return `<p class="note">That is more than ${MAX_STEPS} steps. Try a smaller target.</p>`;
  const t = windows().filter(w => canCarry(o, w)).length, days = t >= n ? 1 : (t ? 1 : 0) + Math.ceil((n - t) / 2);
  return `<div class="two gap"><div class="fact"><span>Steps, all must land</span><b>${n}</b></div><div class="fact"><span>About</span><b>${many(days, "day")}</b></div></div>
    <p class="note">${t ? `Today's matches can carry ${Math.min(t, n)}.` : "It starts with the next board."} Only put in what you can lose: one step that falls ends it.</p><button class="btn go gap" data-act="plan:start">Start the plan</button>`;
}
for (const k of ["start", "goal", "step"]) TYPE["p" + k] = v => { draft[k] = v; store.set("bb-plan-draft", JSON.stringify(draft)); $("#prev").innerHTML = planPreview(); };
ACT.plan = (a, b) => {
  const p = plan();
  if (a === "start") { const s = num(draft.start); savePlan({start: s, goal: num(draft.goal), step: stepOdds(draft.step), at: Date.now(), state: "on", stake: s, steps: []}); planTick(); toast("Plan started"); }
  if (a === "end" && sure("plan", b)) savePlan({...p, state: "ended"}); else if (a === "end") return;
  if (a === "new") savePlan(null);
  render();
};
function planT() {
  const p = plan();
  if (!p) return `<div class="panel"><div class="two">${[["start", "You have"], ["goal", "Target"]].map(([k, t]) => `<label class="small dim">${t}<input data-type="p${k}" value="${esc(draft[k])}" autocomplete="off"></label>`).join("")}</div>
    <label class="small dim" style="display:block;margin-top:12px">Odds per step<input inputmode="decimal" data-type="pstep" value="${esc(draft.step)}" autocomplete="off"></label><div id="prev">${planPreview()}</div></div>`;
  const s = p.steps.at(-1), on = p.state === "on", landed = p.steps.filter(x => x.result === "win").length, legs = on && s && !s.result ? stepLegs(s) : [];
  return `<div class="panel"><div class="total" style="font-size:46px">${money(p.stake)}</div><p class="note">${on ? `of ${money(p.goal)}. ${many(stepsFor(p.stake, p.goal, p.step), "step")} to go.` : {done: "Target reached.", fell: "A step fell, so the plan is over.", ended: "You ended this plan."}[p.state]} ${landed} landed.</p>
    <div class="bar"><i style="width:${Math.max(3, Math.min(100, Math.log(p.stake / p.start) / Math.log(p.goal / p.start) * 100))}%"></i></div></div>
    ${legs.length ? `<div class="sec"><h2>Step ${p.steps.length}</h2><span>${money(s.stake)} at ${odd(s.odds)}</span></div>${legs.map(legRow).join("")}` : on ? `<p class="note">The next step builds itself when the board has matches for it.</p>` : ""}
    <button class="btn ${on ? "warn" : "go"} gap" data-act="plan:${on ? "end" : "new"}">${on ? "End this plan" : "New plan"}</button>`;
}
