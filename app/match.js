// THE CASE FILE (a match opened): house banner, the face-off, the verdict in the Machine's brackets, then one tab at a
// time: the story, the other answers, live calls, the film, the clubs' history, form and stats. A match the Machine
// didn't read still opens: face-off, history and stats.
'use strict';
const MT = {id: null, tab: null}, MX = {}, FILM = {}, MEMO = {};
const PAST = {b: null};                                   // a past day's board, when a case is opened from DAYS ("d:<id>")
ACT.mtab = v => { MT.tab = v; drawSheet(); };
const colourOf = (name, i, fb) => { const c = CLUBS?.clubs?.[name]; return c?.[i] ? "#" + c[i] : fb; };
const sides = (h, a) => `--h:${colourOf(h, 1, "var(--amber)")};--a:${colourOf(a, 1, "var(--seal)")}`;
function caseOf(arg) {
  if (arg.startsWith("fx:")) { const f = fxAll().find(x => x.id === arg.slice(3)); return f && {f}; }
  const past = arg.startsWith("d:"), id = past ? arg.slice(2) : arg;
  const p = past ? [...(PAST.b?.fixtures || []), ...(PAST.b?.irrelevant || [])].find(x => String(x.fixture_id) === id) : pickOf(id);
  return p && {p, past};
}
// ------------------------------------------------------------ the tabs
const storyT = p => {
  const out = [...(p.out?.home || []).map(x => `${x} (${p.home})`), ...(p.out?.away || []).map(x => `${x} (${p.away})`)].map(x => Array.isArray(x) ? x[0] : x);
  return (p.story ? `<p class="story">${esc(p.story)}</p>` : `<p class="empty">No story for this one.</p>`)
    + (out.length ? `<p class="lab" style="margin-top:20px">Missing</p><p class="dim" style="margin-top:6px">${esc(out.join(", "))}</p>` : "");
};
const answersT = (p, past) => (past ? "" : `<p class="note" style="margin:14px 0 4px">Every one of these lands in the likeliest score. Nothing here contradicts the pick.</p>`)
  + (p.more || []).map(m => `<div class="line"><div class="w"><b>${esc(said(m))}</b><small>${esc(bk(m))}${m.book ? " · " + esc(m.book) : ""}</small></div>
    ${m.result ? `<span class="tag ${m.result === "push" ? "void" : m.result}">${WORD[m.result === "push" ? "void" : m.result]}</span>` : ""}<b class="odds">${odd(m.odds)}</b>${!past && st(p) === "" ? addBtn(legKey(p.fixture_id, m.id)) : ""}</div>`).join("");
const callsOf = p => (board().halftime || []).filter(c => String(c.fixture_id) === String(p.fixture_id)).slice().reverse();
const callsT = p => callsOf(p).map(c => `<div class="line ${c.open ? "br" : ""}"><div class="w"><b>${esc(c.options[0].label)}</b><small>Called at ${esc(c.at)}, ${esc(c.ht || "")}${c.open ? " · open now" : ""}</small></div>
  <b class="odds">${odd(c.options[0].odds)}</b>${c.open ? addBtn(legKey(c.fixture_id, "ht-" + c.options[0].id)) : ""}</div>`).join("");
function filmT(p) {
  const id = p.fixture_id, f = FILM[id];
  if (f === undefined) { FILM[id] = null; get(`films/${id}.json`).then(d => { FILM[id] = d || false; drawSheet(); }); }
  if (!f) return f === false ? `<p class="empty">The film comes the night after the match.</p>` : `<div class="scan"></div>`;
  const full = f.reel.some(r => ["off", "blocked", "corner", "offside", "foul"].includes(r[3])), top = Math.max(1, ...f.pressure.flat());
  const pair = k => f.totals?.[k] ? `${f.totals[k][0]}-${f.totals[k][1]}` : "--";
  return (full ? `<div class="bars" style="margin-top:16px;${sides(f.home, f.away)}">${f.pressure.map(([a, b]) => `<i><b style="bottom:50%;height:${a / top * 50}%;background:var(--h)"></b><b style="top:50%;height:${b / top * 50}%;background:var(--a)"></b></i>`).join("")}</div>
    <p class="note" style="margin-top:8px">Pressure, five minutes a bar: ${esc(f.home)} above the line, ${esc(f.away)} below.</p>
    <div class="grid2" style="grid-template-columns:repeat(3,1fr);margin-top:12px"><div class="fact"><span class="lab">Attempts</span><b>${pair("attempts")}</b></div><div class="fact"><span class="lab">On target</span><b>${pair("on_target")}</b></div><div class="fact"><span class="lab">Corners</span><b>${pair("corners")}</b></div></div>`
    : `<p class="note">Only the main events are on record for this match.</p>`)
    + `<div style="margin-top:12px">${f.reel.filter(r => r[3] !== "foul").map(([m, , , k, t]) => `<div class="line"><b class="num ${k === "goal" ? "amber" : "dim"}" style="min-width:34px">${m}'</b><span class="w ${k === "goal" ? "" : "dim"}">${esc(t)}</span></div>`).join("")}</div>`;
}
const rec = r => r ? `${r[1]}-${r[2]}-${r[3]}` : "--";
function historyT(h, a) {
  const k = h + "|" + a, M = MEMO[k];
  if (!M) { MEMO[k] = "busy"; Promise.all([Mem.get(h), Mem.get(a)]).then(([H, A]) => { MEMO[k] = {H, A}; drawSheet(); }); }
  if (!M || M === "busy") return `<div class="scan"></div>`;
  const {H, A} = M; if (!H && !A) return `<p class="empty">No history on file for these clubs yet.</p>`;
  const rows = (p, at) => { if (!p) return [];
    const c = p.comps?.[p.lg] || p, tm = p.tm;
    return [["This season", rec(p.now?.r)], [at === "h" ? "At home" : "Away", rec(at === "h" ? c.h : c.a)],
      ...(tm?.n ? [["Scored first", `won ${tm.first[1]} of ${tm.first[0]}`], ["Late goals", `${tm.bf[5]} for, ${tm.ba[5]} against`]] : []),
      ...(p.club?.manager ? [["Manager", p.club.manager]] : [])]; };
  const L = rows(H, "h"), R = rows(A, "a"), m = H?.h2h?.[A?.name];
  return `<div class="line lab"><span style="flex:1">${esc(h)}</span><span>won-drawn-lost</span><span style="flex:1;text-align:right">${esc(a)}</span></div>`
    + Array.from({length: Math.max(L.length, R.length)}, (_, i) => `<div class="line"><b class="num" style="flex:1">${esc(L[i]?.[1] ?? "")}</b><span class="lab">${esc([...new Set([L[i]?.[0], R[i]?.[0]].filter(Boolean))].join(" / "))}</span><b class="num" style="flex:1;text-align:right">${esc(R[i]?.[1] ?? "")}</b></div>`).join("")
    + (m ? `<p class="note">Met ${m[0]} times: ${esc(h)} won ${m[1]}, ${m[2]} drawn, ${esc(a)} won ${m[3]}. Last: ${esc(m[6].slice(-3).join(", "))}.</p>` : "");
}
function formT(slug, id, h, a, live) {
  const k = slug + "|" + id, c = MX[k];
  if (!c?.busy && (!c || Date.now() - c.at > (live ? 30e3 : 120e3))) {
    MX[k] = {...c, busy: true};
    get(`api/match?slug=${encodeURIComponent(slug)}&id=${encodeURIComponent(id)}`).then(d => { MX[k] = {d: d || c?.d || {error: 1}, at: Date.now()}; drawSheet(); });
  }
  const d = c?.d; if (!d) return `<div class="scan"></div>`; if (d.error) return `<p class="empty">No stats for this match yet.</p>`;
  const form = f => f ? f.slice(-5).split("").map(r => `<span class="tag ${r === "W" ? "win" : r === "L" ? "lose" : "void"}" style="margin-left:4px">${r}</span>`).join("") : "--";
  let out = d.form?.home || d.form?.away ? `<p class="lab" style="margin-top:18px">Recent form</p>${[[h, d.form.home], [a, d.form.away]].map(([n, f]) => `<div class="line">${crest(n)}<span class="w">${esc(n)}</span><span>${form(f)}</span></div>`).join("")}` : "";
  if (d.stats?.length) out += `<p class="lab" style="margin-top:22px">The numbers</p><div style="${sides(h, a)}">` + d.stats.map(x => { const u = parseFloat(x.home) || 0, v = parseFloat(x.away) || 0, t = u + v || 1;
    return `<div class="stat"><div class="row"><b class="num">${esc(x.home)}${esc(x.unit)}</b><span class="lab">${esc(x.label)}</span><b class="num">${esc(x.away)}${esc(x.unit)}</b></div>
      <div class="track"><b style="width:${u / t * 100}%;background:var(--h)"></b><b style="width:${v / t * 100}%;background:var(--a)"></b></div></div>`; }).join("") + `</div>`;
  const L = d.lineups || {}, col = (l, n) => `<div style="flex:1;min-width:0"><p class="lab">${esc(n)}${l.formation ? " · " + esc(l.formation) : ""}</p>${l.xi.map(x => `<p style="font-size:13.5px;padding:5px 0;${x.off ? "color:var(--dim)" : ""}"><b class="num" style="display:inline-block;width:24px">${esc(x.n)}</b>${esc(x.name)}</p>`).join("")}</div>`;
  return out + (L.home && L.away ? `<p class="lab" style="margin:22px 0 8px">Lineups</p><div class="row" style="align-items:flex-start">${col(L.home, h)}${col(L.away, a)}</div>` : `<p class="note">Lineups come about an hour before kickoff.</p>`);
}
// ------------------------------------------------------------ the file
SHEETS.match = {live: true, title: arg => { const c = caseOf(arg); return c ? `Case file · ${c.p?.competition || c.f?.league || ""}` : "Case file"; }, render(arg) {
  if (MT.id !== arg) { MT.id = arg; MT.tab = null; }
  const c = caseOf(arg); if (!c) return `<p class="empty"><b>This file is closed.</b>The match isn't on today's list any more.</p>`;
  const {p, f, past} = c, home = p ? p.home : f.home.name, away = p ? p.away : f.away.name;
  const slug = p ? p.slug || p.live?.slug : f.slug, ev = p ? p.event || p.live?.event || p.fixture_id : f.id;
  const live = p ? st(p) === "in" : f.state === "in", sc = p ? scoreNow(p) : f.state !== "pre" ? `${f.home.score}-${f.away.score}` : "";
  const sub = live ? `<span class="lab" style="color:var(--lose)">${esc(p ? minute(p) || "LIVE" : f.clock || "LIVE")}</span>`
    : `<span class="lab">${sc ? "Full time" : dayName(p ? p.kickoff : f.kickoff)}</span>`;
  let h = `<div class="banner" style="--house:${house(slug)}"></div>
    <div class="face"><div class="c">${crest(home, p ? p.home_logo : f.home.logo, 1)}<p class="t">${esc(home)}</p></div>
      <div><p class="s num">${esc(sc || hhmm(p ? p.kickoff : f.kickoff))}</p>${sub}</div>
      <div class="c">${crest(away, p ? p.away_logo : f.away.logo, 1)}<p class="t">${esc(away)}</p></div></div>`;
  if (p?.id) {
    const lean = past ? (PAST.b?.irrelevant || []).includes(p) : (board().irrelevant || []).includes(p), k = legKey(p.fixture_id, p.id);
    h += `<div class="panel box br"><div class="row" style="justify-content:space-between"><span class="seal ${lean ? "lean" : ""}">${lean ? "LEAN" : "CALL"}</span>${tag(p)}</div>
      <h3>${esc(said(p))}</h3>${bk(p) ? `<p class="lab">${esc(bk(p))}</p>` : ""}
      <div class="row" style="justify-content:space-between;margin-top:16px"><div><span class="big odds">${odd(p.odds)}</span><p class="note" style="margin-top:4px">${p.book ? "at " + esc(p.book) : "The Machine's own price: no bookmaker lists one"}</p></div></div>
      ${!past && st(p) === "" ? `<button class="btn ${isOn(k) ? "" : "go"} wide" data-add="${esc(k)}" style="margin-top:16px">${isOn(k) ? "Take it off your slip" : "Add to your slip"}</button>` : ""}
      <div class="grid2" style="margin-top:12px"><div class="fact"><span class="lab">Kickoff, Lagos</span><b class="num">${hhmm(p.kickoff)}</b></div><div class="fact"><span class="lab">Likeliest score</span><b class="num">${esc(p.predicted || p.prediction?.score || "--")}</b></div></div></div>`;
  } else h += `<p class="note">The Machine has no answer for this match. History and stats are below.</p>`;
  const tabs = [p && (p.story || p.out?.home?.length) && ["story", "Story"], p?.more?.length && ["answers", "Other answers"], p && callsOf(p).length && ["calls", "Live calls"],
    p?.final_score && ["film", "Film"], ["history", "History"], slug && ["form", "Form & stats"]].filter(Boolean);
  if (!tabs.some(([k]) => k === MT.tab)) MT.tab = tabs[0][0];
  h += `<div class="tabs">${tabs.map(([k, t]) => `<button data-act="mtab:${k}" class="${MT.tab === k ? "on" : ""}">${t}</button>`).join("")}</div><div style="min-height:160px">`;
  return h + {story: () => storyT(p), answers: () => answersT(p, past), calls: () => callsT(p), film: () => filmT(p), history: () => historyT(home, away),
    form: () => formT(slug, ev, home, away, live)}[MT.tab]() + `</div>`;
}};
