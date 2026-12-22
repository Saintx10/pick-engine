// MATCH (a sheet): the face-off, the pick, then one block at a time: story, other bets, live calls, film, memory,
// numbers (form, stats, lineups). A fixture the Machine didn't read shows the face-off, memory and numbers.
'use strict';
const MT = {tab: null, id: null}, MX = {}, FILM = {}, MEMO = {};
const redraw = () => { const s = $("#sheet"); if (s?.dataset.sheet === "match") drawSheet(s); };
ACT.mtab = v => { MT.tab = v; redraw(); };

const faceOff = (home, away, hl, al, mid, sub, comp, live) => banner(home, away, hl, al, `<b>${mid}</b>`, sub, live) + (comp ? `<p class="t" style="text-align:center;margin:-6px 0 16px">${esc(comp)}</p>` : "");
const fact = (k, v) => `<div class="panel" style="padding:12px 14px"><p class="t">${k}</p><p class="odds" style="margin-top:6px">${v}</p></div>`;
// ------------------------------------------------------------ the blocks
function storyB(p) {
  const out = [...(p.out?.home || []).map(x => `${x} (${p.home})`), ...(p.out?.away || []).map(x => `${x} (${p.away})`)];
  return (p.story ? `<p style="font-size:16px;line-height:1.6">${esc(p.story)}</p>` : "")
    + (out.length ? `<p class="t" style="margin-top:18px">Missing</p><p class="dim" style="margin-top:6px">${esc(out.join(", "))}</p>` : "") || `<p class="empty">No story for this one.</p>`;
}
const betsB = p => (p.more || []).map(m => `<div class="cap" style="min-height:58px"><span class="mid"><span class="line1" style="white-space:normal">${esc(said(m))}</span>
  <span class="line2">${esc(m.book || "")}</span></span>${st(p) !== "" && m.result ? `<span class="st ${m.result === "push" ? "void" : m.result}">${nice(WORD[m.result] || "VOID")}</span>` : ""}<span class="odds">${odd(m.odds)}</span>${st(p) === "" ? addBtn(p.fixture_id, m.id) : ""}</div>`).join("");
const callsOf = p => HT().filter(c => String(c.fixture_id) === String(p.fixture_id)).slice().reverse();
const callsB = p => callsOf(p).map(c => `<div class="cap ${c.open ? "live" : ""}"><span class="mid"><span class="line1">${esc(c.options[0].label)}</span><span class="line2">Called at ${esc(c.at)}, ${esc(c.ht)}${c.open ? ". Open now" : ""}</span></span>
  <span class="odds">${odd(c.options[0].odds)}</span>${addBtn(p.fixture_id, "ht-" + c.options[0].id)}</div>`).join("");
function filmB(id) {
  const f = FILM[id];
  if (f === undefined) { FILM[id] = null; get(`films/${id}.json`).then(d => { FILM[id] = d || false; redraw(); }); }
  if (!f) return f === false ? `<p class="empty">The film comes the night after the match.</p>` : scan(2);
  // for some leagues ESPN keeps only goals, cards and subs: then there is no pressure to draw and no count to trust
  const full = f.reel.some(r => ["off", "blocked", "corner", "offside", "foul"].includes(r[3]));
  const top = Math.max(1, ...f.pressure.flat()), pairT = k => f.totals?.[k] ? `${f.totals[k][0]}-${f.totals[k][1]}` : "--";
  const bar = (v, side, c) => `<b style="display:block;position:absolute;left:0;right:0;${side}:50%;height:${v / top * 50}%;background:var(--${c})"></b>`;
  return (full ? `<div><div style="display:flex;gap:3px;height:100px;${kit(f.home, f.away)}">${f.pressure.map(([a, b]) => `<i style="flex:1;position:relative">${bar(a, "bottom", "h")}${bar(b, "top", "a")}</i>`).join("")}</div></div>
    <p class="t" style="margin:8px 0 16px">Pressure, five minutes a bar. ${esc(f.home)} above the line, ${esc(f.away)} below.</p>
    <div class="row eq">${fact("Attempts", pairT("attempts"))}${fact("On target", pairT("on_target"))}${fact("Corners", pairT("corners"))}</div>` : `<p class="note" style="margin-top:0">Only the main events are on record for this match.</p>`)
    + `<div style="margin-top:14px">${f.reel.filter(r => r[3] !== "foul").map(([m, , , k, t]) => `<p style="display:flex;gap:12px;padding:9px 0;border-bottom:1px solid var(--edge);font-size:15px">
      <b class="num ${k === "goal" ? "sig" : ""}" style="min-width:32px">${m}'</b><span class="${k === "goal" ? "" : "dim"}">${esc(t)}</span></p>`).join("")}</div>`;
}
const rec6 = r => r ? `${r[1]}-${r[2]}-${r[3]}` : "--";
function memoryB(h, a) {
  const k = h + "|" + a, M = MEMO[k];
  if (!M) { MEMO[k] = "busy"; Promise.all([Mem.get(h), Mem.get(a)]).then(([H, A]) => { MEMO[k] = {H, A}; redraw(); }); }
  if (!M || M === "busy") return scan(2);
  const {H, A} = M; if (!H && !A) return `<p class="empty">No history on file for these clubs yet.</p>`;
  const rows = (p, at) => { if (!p) return [];
    const c = p.comps?.[p.lg] || p, tm = p.tm;
    return [["This season", rec6(p.now?.r)], [at === "h" ? "At home" : "Away", rec6(at === "h" ? c.h : c.a)],
      ...(tm?.n ? [["Scored first", `won ${tm.first[1]} of ${tm.first[0]}`], ["Late goals", `${tm.bf[5]} for, ${tm.ba[5]} against`]] : []),
      ...(p.club?.manager ? [["Manager", esc(p.club.manager)]] : [])]; };
  const L = rows(H, "h"), R = rows(A, "a"), m = H?.h2h?.[A?.name];
  return `<div class="row t" style="margin-bottom:6px"><span>${crestS("", h, "s")}</span><span style="text-align:center">W-D-L</span><span style="text-align:right">${crestS("", a, "s")}</span></div>`
    + Array.from({length: Math.max(L.length, R.length)}, (_, i) => `<div class="row" style="padding:10px 0;border-bottom:1px solid var(--edge);font-size:14px">
      <b class="num">${L[i]?.[1] ?? ""}</b><span class="t" style="text-align:center">${[...new Set([L[i]?.[0], R[i]?.[0]].filter(Boolean))].join(" / ")}</span><b class="num" style="text-align:right">${R[i]?.[1] ?? ""}</b></div>`).join("")
    + (m ? `<p class="note">Met ${m[0]} times: ${esc(h)} won ${m[1]}, ${m[2]} drawn, ${esc(a)} won ${m[3]}. Last: ${esc(m[6].slice(-3).join(", "))}.</p>` : "");
}
function numbersB(slug, id, home, away) {
  const k = slug + "|" + id, c = MX[k], live = allPicks().some(p => String(p.fixture_id) === String(id) && st(p) === "in");
  if (!c?.busy && (!c || Date.now() - c.at > (live ? 30e3 : 120e3))) {
    MX[k] = {...c, busy: true};
    get(`api/match?slug=${encodeURIComponent(slug)}&id=${encodeURIComponent(id)}`).then(d => { MX[k] = {d: d || c?.d || {error: 1}, at: Date.now()}; redraw(); });
  }
  const d = c?.d; if (!d) return scan(2); if (d.error) return `<p class="empty">ESPN has no stats for this match.</p>`;
  const fm = x => x ? x.slice(-5).split("").map(r => `<i class="st ${r === "W" ? "win" : r === "L" ? "lose" : ""}" style="font-style:normal;margin-left:4px">${r}</i>`).join("") : "--";
  let h = d.form?.home || d.form?.away ? `<h2 class="odds">Recent form</h2>${[[home, d.form.home], [away, d.form.away]].map(([nm, f]) => `<div class="row" style="padding:10px 0"><span class="vs">${crestS("", nm)}${esc(nm)}</span><span style="flex:none">${fm(f)}</span></div>`).join("")}` : "";
  if (d.stats?.length) h += `<h2 class="odds" style="margin-top:22px">Match stats</h2>` + d.stats.map(x => { const a = parseFloat(x.home) || 0, b = parseFloat(x.away) || 0, t = a + b || 1;
    return `<div style="margin-top:12px"><div class="row" style="font-size:14px"><b class="num">${esc(x.home)}${x.unit}</b><span class="t" style="text-align:center;flex:2">${esc(x.label)}</span><b class="num" style="text-align:right">${esc(x.away)}${x.unit}</b></div>
      <div style="display:flex;gap:3px;height:8px;margin-top:7px;${kit(home, away)}"><b style="width:${a / t * 100}%;background:var(--h);border-radius:2px"></b><b style="width:${b / t * 100}%;background:var(--a);border-radius:2px"></b></div></div>`; }).join("");
  const Lu = d.lineups || {}, col = (l, nm) => `<div style="min-width:0"><p class="t">${esc(nm)}${l.formation ? ", " + esc(l.formation) : ""}</p>${l.xi.map(x => `<p style="font-size:13.5px;padding:5px 0;${x.off ? "color:var(--dim)" : ""}"><b class="num dim" style="display:inline-block;width:24px">${esc(x.n)}</b>${esc(x.name)}</p>`).join("")}</div>`;
  h += Lu.home && Lu.away ? `<h2 class="odds" style="margin:22px 0 10px">Lineups</h2><div class="row" style="align-items:flex-start">${col(Lu.home, home)}${col(Lu.away, away)}</div>` : `<p class="note">Lineups come about an hour before kickoff.</p>`;
  return h;
}
// ------------------------------------------------------------ the sheet
SHEETS.match = {live: true, render(el, arg) {
  if (MT.id !== arg) { MT.id = arg; MT.tab = null; }
  const fx = arg.startsWith("fx:"), day = arg.startsWith("d:"), pool = day ? [...(DAYS.b?.fixtures || []), ...(DAYS.b?.irrelevant || [])] : allPicks();
  const p = fx ? null : pool.find(x => String(x.fixture_id) === (day ? arg.slice(2) : arg)), f = fx ? fxAll().find(x => x.id === arg.slice(3)) : null;
  if (!p && !f) { el.innerHTML = `<p class="empty">This match isn't on today's list any more.</p>`; return; }
  const home = p ? p.home : f.home.name, away = p ? p.away : f.away.name, hl = p ? p.home_logo : f.home.logo, al = p ? p.away_logo : f.away.logo;
  const slug = p ? p.slug || p.live?.slug : f.slug, ev = p ? p.event || p.live?.event || p.fixture_id : f.id;
  let mid, sub;
  if (p) { const s = st(p), sc = s !== "" ? p.score || p.final_score : "";
    mid = sc ? esc(sc) : hhmm(p.kickoff); sub = s === "in" || p.state === "in" ? `<span class="sig">${esc(minute(p) || "Live")}</span>` : s === "" ? `<span>${fmt(p.kickoff, {weekday: "short", day: "numeric", month: "short"})}</span>` : `<span>Full time</span>`; }
  else { mid = fxScore(f) || hhmm(f.kickoff); sub = f.state === "in" ? `<span class="sig">${esc(f.clock || "Live")}</span>` : `<span>${f.state === "post" ? "Full time" : fmt(f.kickoff, {weekday: "short", day: "numeric", month: "short"})}</span>`; }
  let h = faceOff(home, away, hl, al, mid, sub, p ? p.competition : f.league, sub.includes('class="sig"'));
  if (p) { const s = st(p), hw = how(p), lean = (day ? DAYS.b?.irrelevant || [] : board().irrelevant).includes(p);
    h += `<div class="panel" >
      <div class="row"><p class="t">${lean ? "A lean" : "The pick"}</p><span style="flex:none">${goingTag(p)}</span></div>
      <p style="font:800 26px/1.15 var(--sans);letter-spacing:-.02em;margin:6px 0 4px">${esc(said(p))}</p>${bk(p) ? `<p class="t">${esc(bk(p))}</p>` : ""}
      <div class="row" style="margin-top:16px"><span><span class="big">${odd(p.odds)}</span><span class="t" style="display:block;margin-top:4px">${p.book ? "at " + esc(p.book) : "The Machine's own price: no bookmaker lists one"}</span></span>
        </div>${p.id && s === "" && !day ? (on => `<button class="btn ${on ? "" : "go"} wide" data-add="${esc(legKey(p.fixture_id, p.id))}" aria-pressed="${on}" style="margin-top:16px">${on ? "Take off your slip" : "Add to your slip"}</button>`)(slip().includes(legKey(p.fixture_id, p.id))) : ""}</div>
      <div class="row eq" style="margin-top:10px">${fact("Kickoff, Lagos", p.kickoff ? hhmm(p.kickoff) : "--")}${fact("Predicted score", esc(scoreOf(p).score || "--"))}</div>`; }
  else h += `<p class="note">The Machine has no pick for this match. The clubs' history and match stats are below.</p>`;
  const tabs = [p && (p.story || p.out?.home?.length || p.out?.away?.length) && ["story", "Story"], p?.more?.length && ["bets", "Other bets"], p && callsOf(p).length && ["calls", "Live calls"],
    p?.final_score && ["film", "Film"], ["memory", "History"], slug && ["numbers", "Form and stats"]].filter(Boolean);
  if (!tabs.some(([k]) => k === MT.tab)) MT.tab = tabs[0][0];
  h += `<div class="chips" style="margin-top:22px">${tabs.map(([k, t]) => `<button data-act="mtab:${k}" class="${MT.tab === k ? "on" : ""}">${t}</button>`).join("")}</div><div style="margin-top:14px;min-height:140px">`;
  h += {story: () => storyB(p), bets: () => betsB(p), calls: () => callsB(p), film: () => filmB(p.fixture_id), memory: () => memoryB(home, away), numbers: () => numbersB(slug, ev, home, away)}[MT.tab]();
  el.innerHTML = h + `</div>`;
}};
