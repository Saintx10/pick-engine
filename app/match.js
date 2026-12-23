// THE MATCH, opened: the banner, the Machine's answer, then one tab at a time: the story, other answers, live calls, the
// film, the clubs' history, form and stats. "d:<id>" opens it from a past day's board (PAST.b).
'use strict';
const MT = {id: null, tab: null}, MX = {}, FILM = {}, MEMO = {};
const PAST = {b: null};                                   // a past day's board, when a case is opened from DAYS ("d:<id>")
ACT.mtab = v => { MT.tab = v; drawSheet(); };
function caseOf(arg) {
  const past = arg.startsWith("d:"), id = past ? arg.slice(2) : arg;
  const p = past ? [...(PAST.b?.fixtures || []), ...(PAST.b?.irrelevant || []), ...(PAST.b?.none || [])].find(x => String(x.fixture_id) === id) : pickOf(id);
  return p && {p, past};
}
// ------------------------------------------------------------ the tabs
const storyT = p => {
  const out = [...(p.out?.home || []).map(x => `${x} (${p.home})`), ...(p.out?.away || []).map(x => `${x} (${p.away})`)].map(x => Array.isArray(x) ? x[0] : x);
  return (p.story ? `<p class="story">${esc(p.story)}</p>` : `<p class="empty">No story for this one.</p>`)
    + (out.length ? `<div class="panel gap"><b>Missing</b><p class="dim small">${esc(out.join(", "))}</p></div>` : "");
};
const answersT = (p, past) => (p.more || []).map(m => { const l = {...m, state: p.state, minute: p.minute};
  return `<div class="row"><span class="t"><b>${esc(said(m))}</b><small>${esc(bk(m))}</small></span><span class="end"><span class="odds">${odd(m.odds)}</span>${tag(l)}</span>${!past && st(p) === "" ? addBtn(legKey(p.fixture_id, m.id)) : ""}</div>`; }).join("")
  + `<p class="note">Other fair prices on this match. None of them contradicts the pick.</p>`;
const callsOf = p => (board().halftime || []).filter(c => String(c.fixture_id) === String(p.fixture_id)).slice().reverse();
const callsT = p => callsOf(p).map(c => { const k = legKey(c.fixture_id, "ht-" + c.options[0].id);
  return `<div class="row"><span class="t"><b>${esc(c.options[0].label)}</b><small>Called at ${esc(c.at)}, ${esc(c.ht || "")}</small></span><span class="end"><span class="odds">${odd(c.options[0].odds)}</span>${tag(findLeg(k) || {})}</span>${c.open ? addBtn(k) : ""}</div>`; }).join("");
function filmT(p) {
  const id = p.fixture_id, f = FILM[id];
  if (f === undefined) { FILM[id] = null; get(`films/${id}.json`).then(d => { FILM[id] = d || false; drawSheet(); }); }
  if (!f) return f === false ? `<p class="empty">The film comes the night after the match.</p>` : `<div class="scan s gap"></div>`;
  const full = f.reel.some(r => ["off", "blocked", "corner", "offside", "foul"].includes(r[3])), top = Math.max(1, ...f.pressure.flat());
  const pair = k => f.totals?.[k] ? `${f.totals[k][0]}-${f.totals[k][1]}` : "--";
  return (full ? `<div class="bars" style="${colours(f.home, f.away)}">${f.pressure.map(([a, b]) => `<i><b style="bottom:50%;height:${a / top * 50}%;background:var(--h)"></b><b style="top:50%;height:${b / top * 50}%;background:var(--a)"></b></i>`).join("")}</div>
    <p class="note" style="margin-top:8px">Pressure, five minutes a bar: ${esc(f.home)} above the line, ${esc(f.away)} below.</p>
    <div class="three gap"><div class="fact"><span>Attempts</span><b>${pair("attempts")}</b></div><div class="fact"><span>On target</span><b>${pair("on_target")}</b></div><div class="fact"><span>Corners</span><b>${pair("corners")}</b></div></div>`
    : `<p class="note">Only the main events are on record for this match.</p>`)
    + `<div style="margin-top:12px">${f.reel.filter(r => r[3] !== "foul").map(([m, , , k, t]) => `<div class="row" style="min-height:0"><b class="num ${k === "goal" ? "" : "dim"}" style="min-width:36px">${m}'</b><span class="t ${k === "goal" ? "" : "dim small"}">${k === "goal" ? `<b>${esc(t)}</b>` : esc(t)}</span></div>`).join("")}</div>`;
}
const rec = r => r ? `${r[1]}-${r[2]}-${r[3]}` : "--";
function historyT(h, a) {
  const k = h + "|" + a, M = MEMO[k];
  if (!M) { MEMO[k] = "busy"; Promise.all([Mem.get(h), Mem.get(a)]).then(([H, A]) => { MEMO[k] = {H, A}; drawSheet(); }); }
  if (!M || M === "busy") return `<div class="scan s gap"></div>`;
  const {H, A} = M; if (!H && !A) return `<p class="empty">No history on file for these clubs yet.</p>`;
  const rows = (p, at) => { if (!p) return [];
    const c = p.comps?.[p.lg] || p, tm = p.tm;
    return [["This season", rec(p.now?.r)], [at === "h" ? "At home" : "Away", rec(at === "h" ? c.h : c.a)],
      ...(tm?.n ? [["Scored first", `won ${tm.first[1]} of ${tm.first[0]}`], ["Late goals", `${tm.bf[5]} for, ${tm.ba[5]} against`]] : []),
      ...(p.club?.manager ? [["Manager", p.club.manager]] : [])]; };
  const L = rows(H, "h"), R = rows(A, "a"), m = H?.h2h?.[A?.name];
  return `<div class="vs"><b>${esc(shortName(h))}</b><b>${esc(shortName(a))}</b></div>`
    + Array.from({length: Math.max(L.length, R.length)}, (_, i) => `<div class="vs"><b class="num">${esc(L[i]?.[1] ?? "")}</b><span>${esc([...new Set([L[i]?.[0], R[i]?.[0]].filter(Boolean))].join(" / "))}</span><b class="num" style="text-align:right">${esc(R[i]?.[1] ?? "")}</b></div>`).join("")
    + `<p class="note">Won, drawn, lost.${m ? ` They have met ${many(m[0], "time")}: ${esc(h)} won ${m[1]}, ${m[2]} drawn, ${esc(a)} won ${m[3]}. Last: ${esc(m[6].slice(-3).map(x => x.replace(" H ", " at home ").replace(" A ", " away ")).join(", "))}.` : ""}</p>`;
}
function formT(slug, id, h, a, live) {
  const k = slug + "|" + id, c = MX[k];
  if (!c?.busy && (!c || Date.now() - c.at > (live ? 30e3 : 120e3))) {
    MX[k] = {...c, busy: true};
    get(`api/match?slug=${encodeURIComponent(slug)}&id=${encodeURIComponent(id)}`).then(d => { MX[k] = {d: d || c?.d || {error: 1}, at: Date.now()}; drawSheet(); });
  }
  const d = c?.d; if (!d) return `<div class="scan s gap"></div>`; if (d.error) return `<p class="empty">No stats for this match yet.</p>`;
  const form = f => f ? `<span class="five">${f.slice(-5).split("").map(r => `<b class="${r === "W" ? "win" : r === "L" ? "lose" : "dim"}">${r}</b>`).join("")}</span>` : "";
  let out = d.form?.home || d.form?.away ? [[h, d.form.home], [a, d.form.away]].map(([n, f]) => `<div class="row" style="min-height:0">${crest(n, "", 1)}<span class="t"><b>${esc(n)}</b></span>${form(f)}</div>`).join("") : "";
  if (d.stats?.length) out += `<div style="${colours(h, a)}">` + d.stats.map(x => { const u = parseFloat(x.home) || 0, v = parseFloat(x.away) || 0, t = u + v || 1;
    return `<div class="vs"><b class="num">${esc(x.home)}${esc(x.unit)}</b><span>${esc(x.label)}</span><b class="num">${esc(x.away)}${esc(x.unit)}</b></div>
      <div class="track"><b style="width:${u / t * 100}%;background:var(--h)"></b><b style="width:${v / t * 100}%;background:var(--a)"></b></div>`; }).join("") + `</div>`;
  const L = d.lineups || {}, col = (l, n) => `<div style="min-width:0"><b>${esc(shortName(n))}</b> <span class="dim">${esc(l.formation || "")}</span>${l.xi.map(x => `<p class="small ${x.off ? "dim" : ""}" style="padding:5px 0"><b class="num" style="display:inline-block;width:26px">${esc(x.n)}</b>${esc(x.name)}</p>`).join("")}</div>`;
  return out + (L.home && L.away ? `<div class="two" style="margin-top:24px">${col(L.home, h)}${col(L.away, a)}</div>` : `<p class="note">Lineups come about an hour before kickoff.</p>`);
}
// ------------------------------------------------------------ the file
SHEETS.match = {live: true, title: arg => caseOf(arg)?.p?.competition || "", render(arg) {
  if (MT.id !== arg) { MT.id = arg; MT.tab = null; }
  const c = caseOf(arg); if (!c) return `<p class="empty"><b>This match has left the board.</b>Past days are under Matches.</p>`;
  const {p, past} = c, slug = p.slug || p.live?.slug, ev = p.event || p.live?.event || p.fixture_id, live = st(p) === "in", k = legKey(p.fixture_id, p.id);
  const call = (past ? PAST.b?.fixtures : board().relevant)?.includes(p);
  let h = plate(p, midOf(p), {big: 1, x: past ? 50 : boltAt(p)});
  h += p.id ? `<div class="verdict"><div class="vs" style="margin:0 0 10px"><b>${call ? "The call" : "A lean, not a call"}</b>${tag(p)}</div><h2>${esc(said(p))}</h2><p class="note" style="margin-top:8px">${esc(bk(p))}</p>
      <div class="vs" style="align-items:flex-end;margin-top:16px"><div><div class="odds">${odd(p.odds)}</div><span class="small">${esc(p.book ? priceAt(p) : "No bookmaker prices it; this is the Machine's own")}</span></div>
      ${p.predicted ? `<div class="fact" style="text-align:right"><span>Likeliest score</span><b class="num" style="font-size:30px">${esc(p.predicted)}</b></div>` : ""}</div>
      ${!past && st(p) === "" ? `<button class="btn ${isOn(k) ? "" : "go"}" data-add="${esc(k)}" style="margin-top:18px">${isOn(k) ? "Take off my slip" : "Add to my slip"}</button>` : ""}</div>`
    : `<div class="verdict"><h2>No pick</h2></div>`;
  const tabs = [p.story && ["story", "Story"], p.more?.length && ["answers", "Other answers"], !past && callsOf(p).length && ["calls", "Live calls"],
    p.final_score && ["film", "Film"], ["history", "History"], slug && ["form", "Stats"]].filter(Boolean);
  if (!tabs.some(([t]) => t === MT.tab)) MT.tab = tabs[0][0];
  return h + `<div class="tabs">${tabs.map(([t, w]) => `<button data-act="mtab:${t}" class="${MT.tab === t ? "on" : ""}">${w}</button>`).join("")}</div><div style="min-height:200px">`
    + {story: () => storyT(p), answers: () => answersT(p, past), calls: () => callsT(p), film: () => filmT(p), history: () => historyT(p.home, p.away),
      form: () => formT(slug, ev, p.home, p.away, live)}[MT.tab]() + `</div>`;
}};
