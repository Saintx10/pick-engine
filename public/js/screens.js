// THE FEATURES. Each one is a name, a line that says what it is, and a function that draws it.
// To add one: write its screen, add it to this list. If `nav` is set it gets a place in the bar; if `home` is set, a place on Today.
import { esc, row, dot, odds, money, plural, score, longDay, state, store, share, toast, time } from "./ui.js";
import { understand, repeat, cut, swap, total } from "./tailor.js";

const by = (b) => (b.byId ||= new Map(b.picks.map((p) => [p.id, p])));
const claim = (b, l) => { const p = by(b).get(l.id); return p && { p, c: { ...l, result: p.claims?.find((c) => c.bet === l.bet)?.result ?? (p.bet === l.bet ? p.result : null) } }; };
const none = `<p class="quiet" style="margin-top:.75rem">No matches today in the leagues it follows. Tomorrow's picks arrive just after midnight.</p>`;

/* ---------- One Fifty ---------- */
function fifty(b) {
  const f = b.features.fifty;
  if (!f) return `<div class="fifty"><h2>One Fifty</h2><span class="say">No 1.50 today.</span><p>Nothing at that price was good enough. It would rather wait than force one.</p></div>`;
  const legs = f.legs.map((l) => claim(b, l)).filter(Boolean), got = legs.map((l) => state({ kickoff: l.p.kickoff, result: l.c.result }));
  const all = got.includes("lost") ? "Missed." : got.every((r) => r === "won") ? "Landed." : "";
  const where = ({ p }) => `${esc(p.home)} v ${esc(p.away)}<br>${p.final ? score(p.final) + "." : time(p.kickoff)}`;
  if (legs.length === 1) return `<button class="fifty" data-match="${legs[0].p.id}" data-bet="${legs[0].c.bet}"><h2>One Fifty: one pick a day at about 1.50</h2><span class="say">${esc(legs[0].c.say)}</span><span class="foot"><span>${where(legs[0])} ${all}</span><b>${odds(f.odds)}</b></span></button>`;
  return `<div class="fifty"><h2>One Fifty: about 1.50 a day, today in two</h2><div class="two">${legs.map((l) => `<button class="leg" data-match="${l.p.id}" data-bet="${l.c.bet}"><span class="say">${esc(l.c.say)}</span>${where(l)}</button>`).join("")}</div><p class="foot" style="margin-top:1.25rem"><span>Both together. ${all}</span><b>${odds(f.odds)}</b></p></div>`;
}

/* ---------- The Six ---------- */
function six(b) {
  const s = (b.features.six || []).map((l) => claim(b, l)).filter(Boolean).sort((x, y) => x.p.kickoff.localeCompare(y.p.kickoff));
  const words = ["No picks", "One pick", "Two picks", "Three picks", "Four picks", "Five picks"];
  return `<section><h2>The Six</h2><p>${s.length === 6 ? "The six picks hardest to argue against today." : s.length ? `${words[s.length]} today, not six. Nothing else was good enough.` : "None today. Nothing was good enough."}</p>
    ${s.length ? `<ol class="picks">${s.map(({ p, c }) => row(p, c)).join("")}</ol>` : ""}</section>`;
}

/* ---------- Today ---------- */
function today(b) {
  if (!b.picks.length) return `<section><h1>Nothing to pick today</h1>${none}</section>`;
  return FEATURES.filter((f) => f.home).map((f) => f.home(b)).join("") + `<section style="padding-top:.25rem"><a class="more" href="#/card">See all ${plural(b.picks.length, "pick")}</a></section>`;
}

/* ---------- Full Card ---------- */
let league = null;
function card(b) {
  const all = [...new Set(b.picks.map((p) => p.league))];
  if (league && !all.includes(league)) league = null;
  const show = b.picks.filter((p) => !league || p.league === league), hours = [...new Set(show.map((p) => time(p.kickoff)))];
  return `<section><h1>Full Card</h1><p>${b.picks.length ? `A pick for every match today, ${b.picks.length} in all.` : ""}</p>${b.picks.length ? "" : none}
    ${all.length > 1 ? `<div class="chips" role="group" aria-label="League">${[null, ...all].map((l) => `<button data-league="${esc(l ?? "")}" aria-pressed="${l === league}">${esc(l ?? "Every league")}</button>`).join("")}</div>` : ""}
    ${hours.length ? `<ol class="picks">${show.map((p) => row(p)).join("")}</ol>` : ""}</section>`;
}

/* ---------- Tailor ---------- */
let asked = "", want = null, slip = null, tried = new Set(), stake = 1000;
const TRIES = ["5 odds", "Turn ₦500 into ₦10,000", "4 matches, 8 odds, no corners", "Only teams to win", "3 odds tonight"];
const link = (legs, day) => `${location.origin}/#/slip/${day}/${legs.map((l) => `${l.m.id}.${l.c.bet}`).join(",")}`;

function legs(b) {
  const why = { few: `There are only ${slip.had} matches left that fit, so that's all of them.`, far: `It can't reach ${odds(want?.total)} with what it stands behind. This is the closest.` }[slip.why];
  return `${why ? `<p class="note">${why}</p>` : ""}<ol class="picks">${slip.legs.map((l, i) => {
    const of = `aria-label="${esc(l.c.say)}, ${esc(l.m.home)} v ${esc(l.m.away)}:`, extra = `<div class="tools"><button data-swap="${i}" ${of} swap">Swap</button><button data-drop="${i}" ${of} remove">Remove</button></div>`;
    return row(l.m, { say: l.c.say, odds: l.c.odds, result: l.c.result ?? null }, extra);
  }).join("")}</ol>
    <p class="sum"><span>${plural(slip.legs.length, "match", "matches")}</span><span>${odds(total(slip.legs))}</span></p>
    <p class="stake"><label for="stake">₦</label><input id="stake" inputmode="numeric" value="${stake}" autocomplete="off"><span>returns</span><output for="stake">${money(stake * total(slip.legs))}</output><span>if every one lands</span></p>
    <div class="pair"><button data-keep>Keep it</button><button class="go" data-share>Share it</button></div>`;
}

function kept(b) {
  const k = store.get("slips", []);
  if (!k.length) return "";
  return `<section><h2>Your slips</h2><p>Kept on this phone only.</p>${k.map((s, i) => {
    const r = s.legs.map((l) => l.result || (Date.parse(l.kickoff) > Date.now() ? "before" : "wait")), end = r.includes("lost") ? "Missed" : r.every((x) => x === "won" || x === "void") ? "Landed" : r.includes("won") ? `${r.filter((x) => x === "won").length} landed so far` : "Nothing marked yet";
    return `<details class="kept"><summary>${esc(longDay(s.day))}, ${plural(s.legs.length, "match", "matches")} at ${odds(s.odds)}. ${end}.</summary><div class="dots">${r.map(dot).join("")}</div>
      <ul class="also" style="margin-top:.75rem">${s.legs.map((l, j) => `<li><span>${dot(r[j])} ${esc(l.say)}<br><span class="quiet">${esc(l.home)} v ${esc(l.away)}</span></span><b>${odds(l.odds)}</b></li>`).join("")}</ul><button class="more" data-forget="${i}">Forget this slip</button></details>`;
  }).join("")}</section>`;
}

function tailor(b) {
  const left = b.picks.filter((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3 && p.claims?.length).length;
  return `<section class="tailor"><h1>Tailor</h1><p>Say what you want in your own words and it cuts a slip to fit.</p>
    <form><textarea id="ask" rows="2" maxlength="240" aria-label="What slip do you want?" placeholder="10 odds, 4 matches, no corners" enterkeyhint="go">${esc(asked)}</textarea>
    <button class="go">${slip ? "Cut it again" : "Cut my slip"}</button></form>
    ${want ? "" : `<ul class="tries">${TRIES.map((t) => `<li><button data-try="${esc(t)}">${esc(t)}</button></li>`).join("")}</ul>`}
    <div id="cut" aria-live="polite">${want ? `<p class="heard">${want.shared ? "Someone shared this slip with you." : `It heard: <b>${esc(repeat(want))}</b>.`}${want.missed.length ? ` It didn't catch “${esc(want.missed.slice(0, 4).join(" "))}”.` : ""}</p>` : ""}
    ${slip ? (slip.legs.length ? legs(b) : `<p class="note">${left ? "Nothing it stands behind today fits that. Try fewer limits, or another league." : "Every match today has started. Tomorrow's picks arrive just after midnight."}</p>`) : ""}</div></section>${kept(b)}`;
}

function run(b, text) {
  asked = text.trim(); if (!asked) { document.getElementById("ask")?.focus(); return; }
  want = understand(asked, b.picks); if (want.stake) stake = want.stake; tried = new Set(); slip = cut(b.picks, want);
}

export const tailorDoes = {
  submit(b, text) { run(b, text); },
  try(b, t) { run(b, t); },
  swap(b, i) {
    const l = slip.legs[i]; tried.add(l.m.id + l.c.bet);
    const n = swap(b.picks, want, slip.legs, i, tried);
    if (!n) { toast("Nothing else of that size fits what you asked for."); return; }
    slip.legs[i] = n; slip.why = "fits"; slip.legs.sort((a, z) => Date.parse(a.m.kickoff) - Date.parse(z.m.kickoff));
  },
  drop(b, i) { slip.legs.splice(i, 1); slip.why = "fits"; if (!slip.legs.length) { slip = want = null; } },
  keep(b) {
    const k = store.get("slips", []), s = { day: b.day, odds: total(slip.legs), legs: slip.legs.map(({ m, c }) => ({ id: m.id, bet: c.bet, say: c.say, odds: c.odds, home: m.home, away: m.away, kickoff: m.kickoff })) };
    const same = (x) => x.day === s.day && x.legs.map((l) => l.id + l.bet).join() === s.legs.map((l) => l.id + l.bet).join();
    if (k.some(same)) { toast("You already kept this one."); return; }
    toast(store.set("slips", [s, ...k].slice(0, 30)) ? "Kept. Find it under Your slips." : "This browser won't let the app keep things.");
  },
  forget(b, i) { const k = store.get("slips", []); k.splice(i, 1); store.set("slips", k); },
  share(b) { return share("Nod slip", `Nod slip, ${longDay(b.day)}\n\n${slip.legs.map(({ m, c }) => `${c.say} (${odds(c.odds)})\n${m.home} v ${m.away}, ${time(m.kickoff)}`).join("\n\n")}\n\n${plural(slip.legs.length, "match", "matches")} at ${odds(total(slip.legs))}`, link(slip.legs, b.day)); },
  stake(v) { stake = Math.min(+v.replace(/\D/g, "") || 0, 1e9); return money(stake * total(slip.legs)); },
  open(b, day, code) {                                       // a shared link
    if (day !== b.day) { toast("That slip was for another day."); return; }
    const l = code.split(",").map((x) => { const [id, bet] = x.split("."), m = by(b).get(id), c = m?.claims?.find((y) => y.bet === bet); return c && { m, c }; }).filter(Boolean);
    if (l.length) { want = { ...understand("", b.picks), total: null, shared: true }; slip = { legs: l, why: "fits", odds: total(l), had: l.length }; asked = ""; }
  },
};

// mark the slips kept on this phone, for as long as the results are held
export async function markKept(b) {
  const k = store.get("slips", []), open = [...new Set(k.filter((s) => s.legs.some((l) => !l.result)).map((s) => s.day))].slice(0, 7);
  for (const d of open) {
    let r = null;
    try { const x = await fetch(`/claims/${d}.json`); if (x.ok) r = await x.json(); } catch { /* offline: next time */ }
    if (r) for (const s of k) if (s.day === d) for (const l of s.legs) l.result ||= r[l.id]?.claims?.[l.bet] || null;
  }
  if (open.length) store.set("slips", k);
}

/* ---------- Results ---------- */
let which = "all";
const KINDS = [["all", "Every pick"], ["six", "The Six"], ["fifty", "One Fifty"]];
function results(b, r) {
  const days = r.days.map((d) => ({ day: d.day, picks: which === "fifty" ? (d.fifty ? [{ say: d.fifty.legs.map((l) => l.say).join(" and "), odds: d.fifty.odds, result: d.fifty.result, home: d.fifty.legs[0]?.home, away: d.fifty.legs[0]?.away, final: d.fifty.legs[0]?.final }] : []) : which === "six" ? d.picks.filter((p) => d.six.includes(p.id)) : d.picks })).filter((d) => d.picks.length);
  const n = (x) => days.reduce((a, d) => a + d.picks.filter((p) => p.result === x).length, 0), won = n("won"), lost = n("lost");
  return `<section><h1>Results</h1><p>Every pick, marked the same day. Nothing is taken down.</p>
    <div class="chips" role="group" aria-label="Which picks">${KINDS.map(([k, s]) => `<button data-which="${k}" aria-pressed="${k === which}">${s}</button>`).join("")}</div>
    <p class="tally">${won + lost ? `${won} landed, ${lost} missed.` : "Nothing marked yet."}</p>
    <p class="quiet" style="margin-top:.5rem">${dot("won")} landed &nbsp; ${dot("lost")} missed &nbsp; ${dot("wait")} not marked yet</p>
    ${days.map((d) => `<div class="day"><h3>${esc(longDay(d.day))}</h3><div class="dots">${d.picks.map((p) => dot(p.result)).join("")}</div>
      <details><summary>${plural(d.picks.length, "pick")}</summary><ul class="also" style="margin-top:.5rem">${d.picks.map((p) => `<li><span>${dot(p.result)} ${esc(p.say)}<br><span class="quiet">${esc(p.home)} v ${esc(p.away)}${p.final ? `, ${score(p.final)}` : ""}</span></span><b>${odds(p.odds)}</b></li>`).join("")}</ul></details></div>`).join("")}</section>`;
}
export const choose = { league: (l) => { league = l || null; }, which: (w) => { which = w; } };

const askLine = () => `<a class="ask" href="#/tailor">What slip do you want?</a>`;

export const FEATURES = [
  { id: "today", nav: "Today", draw: today },
  { id: "fifty", name: "One Fifty", home: fifty },
  { id: "tailor", name: "Tailor", nav: "Tailor", home: askLine, draw: tailor },
  { id: "six", name: "The Six", home: six },
  { id: "card", name: "Full Card", nav: "Full Card", draw: card },
  { id: "results", name: "Results", nav: "Results", draw: results, needs: "results" },
];
