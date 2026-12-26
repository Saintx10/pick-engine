// THE SCREENS. Each is a name, an icon, what goes in the bar at the top, and a function that draws it.
// To add a feature: write its screen, add it to the list at the bottom.
import { esc, pick, dot, odds, money, plural, day, state, store, share, toast, time, names, brief, icon } from "./ui.js";
import { shape, read } from "./shape.js";
import { understand, cut, swap, total } from "./tailor.js";

const by = (b) => (b.byId ||= new Map(b.picks.map((p) => [p.id, p])));
const claim = (b, l) => { const p = by(b).get(l.id); return p && { p, c: { ...l, result: p.claims?.find((c) => c.bet === l.bet)?.result ?? (p.bet === l.bet ? p.result : null) } }; };
const blank = (say, under = "") => `<div class="blank"><svg class="shape" viewBox="0 0 100 100" aria-hidden="true"><circle class="not" cx="50" cy="50" r="40"/><circle class="key" cx="50" cy="50" r="12"/></svg><h1>${say}</h1><p>${under}</p></div>`;

/* ---------- Today: One Fifty, then The Six ---------- */
function today(b) {
  if (!b.picks.length) return blank("No football today", "Back at midnight");
  const f = b.features.fifty, legs = (f?.legs || []).map((l) => claim(b, l)).filter(Boolean);
  const six = (b.features.six || []).map((l) => claim(b, l)).filter(Boolean).sort((x, y) => x.p.kickoff.localeCompare(y.p.kickoff));
  const slides = [legs.length === 1 ? pick(legs[0].p, legs[0].c) : legs.length ? `<div class="two">${legs.map((l) => pick(l.p, l.c)).join("")}<b class="both">${odds(f.odds)}</b></div>` : blank("No 1.50 today", "Nothing was good enough"),
    ...six.map(({ p, c }) => pick(p, c))];
  if (six.length < 6) slides.push(`<div class="blank few"><p class="dots" aria-hidden="true">${[0, 1, 2, 3, 4, 5].map((i) => `<i class="dot ${i < six.length ? "won" : "lost"}"></i>`).join("")}</p><h1>${six.length ? `Only ${six.length} today` : "No six today"}</h1><p>Nothing else was good enough</p></div>`);
  const mark = (x) => { const s = state({ kickoff: x.p.kickoff, result: x.c.result }); return dot(s); };
  const marks = [f ? dot(f && legs.every((l) => l.c.result === "won") ? "won" : legs.some((l) => l.c.result === "lost") ? "lost" : "wait") : dot("void"), ...six.map(mark), ...(six.length < 6 ? [dot("void")] : [])];
  return `<div class="deck" tabindex="-1">${slides.map((s, i) => `<section class="slide" data-name="${i ? "The Six" : "One Fifty"}" data-tone="${i ? "" : "bus"}" data-half="${/class="half" x="(-?\d+)/.exec(s)?.[1] || ""}">${s}</section>`).join("")}</div>
    <div class="pips">${marks.map((m, i) => `<button data-slide="${i}" aria-label="${i ? `The Six, ${i}` : "One Fifty"}">${m}</button>`).join("")}</div>`;
}

/* ---------- Full Card ---------- */
let league = "";
function card(b) {
  if (!b.picks.length) return blank("No football today", "Back at midnight");
  const show = b.picks.filter((p) => !league || p.league === league), hours = [...new Set(show.map((p) => time(p.kickoff)))];
  return `<div class="hours" role="group" aria-label="Kick-off">${hours.length > 1 ? hours.map((h) => `<button data-hour="${h}">${h}</button>`).join("") : ""}</div>
    <div class="wall">${show.map((p, i) => `<div${show[i - 1] && time(show[i - 1].kickoff) === time(p.kickoff) ? "" : ` id="h${time(p.kickoff).replace(":", "")}"`}>${pick(p)}</div>`).join("")}</div>`;
}
function cardBar(b) {
  const all = [...new Set(b.picks.map((p) => p.league))].sort();
  if (league && !all.includes(league)) league = "";
  return all.length > 1 ? `<select data-league aria-label="League"><option value="">Every league</option>${all.map((l) => `<option${l === league ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>` : "";
}

/* ---------- Tailor ---------- */
export const LOW = 1.5, HIGH = 1000, WIDE = 300;                // the ruler: how far it goes, and how stretched it is
const KIND = { result: "Results", goals: "Goals", corners: "Corners", cards: "Bookings", sot: "Shots" };
const GLYPH = { result: shape("home_draw"), goals: `<svg class="shape" viewBox="0 0 100 100"><circle class="ink" cx="50" cy="50" r="40"/></svg>`, corners: `<svg class="shape" viewBox="0 0 100 100"><path class="ink" d="M14 88V12a76 76 0 0 1 76 76z"/></svg>`,
  cards: `<svg class="shape" viewBox="0 0 100 100"><path class="ink" d="M22 8h56v84H22z"/></svg>`, sot: `<svg class="shape" viewBox="0 0 100 100"><path class="ink" fill-rule="evenodd" d="M8 50a42 42 0 1 0 84 0a42 42 0 1 0-84 0zM22 50a28 28 0 1 0 56 0a28 28 0 1 0-56 0zM37 50a13 13 0 1 0 26 0a13 13 0 1 0-26 0z"/></svg>` };
const about = (c) => { const k = read(c.bet).kind; return k === "shots" || k === "fouls" ? "sot" : k; };
const NOT = { wins: "result", chance: "result", both: "goals", goals: "goals", corners: "corners", cards: "cards", shots: "sot", fouls: "sot" };

const T = { asked: "", want: null, slip: null, off: new Set(), tried: new Set(), stake: 1000, shared: false };
const cloth = (b) => (T.off.size ? b.picks.map((p) => ({ ...p, claims: (p.claims || []).filter((c) => !T.off.has(about(c))) })) : b.picks);
const recut = (b) => { T.tried = new Set(); T.shared = false; T.slip = cut(cloth(b), T.want); };
const link = (legs, d) => `${location.origin}/#/slip/${d}/${legs.map((l) => `${l.m.id}.${l.c.bet}`).join(",")}`;
export const slipOdds = () => (T.slip?.legs.length ? odds(total(T.slip.legs)) : "0.00");

function ruler() {
  const x = (v) => Math.log(v / LOW) * WIDE, end = Math.ceil(x(HIGH)), marks = [2, 3, 5, 10, 20, 50, 100, 200, 500, 1000];
  let t = ""; for (let v = LOW; v <= HIGH + .001; v = +(v * 1.0718).toFixed(6)) t += `M${x(v).toFixed(1)} 0v14`;
  return `<div class="ruler" role="slider" tabindex="0" aria-label="Odds" aria-valuemin="${LOW}" aria-valuemax="${HIGH}" aria-valuenow="${T.want.total || 5}"><div style="width:${end}px"><svg width="${end}" height="52" aria-hidden="true"><path d="${t}${marks.map((m) => `M${x(m).toFixed(1)} 0v26`).join("")}"/>${marks.map((m) => `<text x="${x(m).toFixed(1)}" y="46" text-anchor="${m === 1000 ? "end" : "middle"}">${m}</text>`).join("")}</svg></div></div>`;
}

export function slipHTML(b) {
  const s = T.slip, why = { few: `Only ${s.had} fit`, far: "Closest it can get" }[s.why];
  if (!s.legs.length) return `<p class="none">${b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3) ? "Nothing fits. Loosen it a little." : "All played. Back at midnight."}</p>`;
  return `${why && !T.shared ? `<p class="none">${why}</p>` : ""}<ol class="legs">${s.legs.map((l, i) => `<li>${pick(l.m, { bet: l.c.bet, say: l.c.say, odds: l.c.odds, result: l.c.result ?? null }, "row")}
      <button class="round" data-swap="${i}" aria-label="Swap ${esc(l.c.say)}">${icon.swap}</button><button class="round" data-drop="${i}" aria-label="Remove ${esc(l.c.say)}">${icon.shut}</button></li>`).join("")}</ol>
    <p class="pays"><label>₦<input id="stake" inputmode="numeric" value="${T.stake}" autocomplete="off" aria-label="Stake"></label><span>pays</span><output for="stake">${money(T.stake * total(s.legs))}</output></p>
    <div class="pair"><button data-keep>Keep</button><button class="go" data-share>Share</button></div>`;
}

function kept() {
  const k = store.get("slips", []);
  return k.length ? `<div class="kept">${k.map((s, i) => {
    const r = s.legs.map((l) => l.result || (Date.parse(l.kickoff) > Date.now() ? "before" : "wait"));
    return `<details><summary><span>${esc(day(s.day))}</span><span class="dots">${r.map(dot).join("")}</span><b>${odds(s.odds)}</b></summary><ul>${s.legs.map((l, j) => `<li>${dot(r[j])}<span>${esc(l.say)}</span><b>${odds(l.odds)}</b></li>`).join("")}</ul><button data-forget="${i}">Delete</button></details>`;
  }).join("")}</div>` : "";
}

function tailor(b) {
  if (!T.want) { T.want = understand("5 odds", b.picks); recut(b); }
  return `<div class="tailor"><div class="dial"><output class="total" id="total">${slipOdds()}</output>${ruler()}
    <div class="kinds" role="group" aria-label="What to use">${Object.entries(GLYPH).map(([k, g]) => `<button data-kind="${k}" aria-pressed="${!T.off.has(k)}" aria-label="${KIND[k]}">${g}</button>`).join("")}</div>
    <form><input id="ask" maxlength="240" aria-label="Or say what you want" placeholder="or say it: 4 matches, no corners" enterkeyhint="go" autocomplete="off" value="${esc(T.asked)}"></form></div>
    <div id="cut" aria-live="polite">${slipHTML(b)}</div>${kept()}</div>`;
}

export const tailorDoes = {
  odds(b, v) { T.want.total = v; if (T.want.count && !T.asked) T.want.count = null; recut(b); },
  wanted: () => T.want?.total || 5,
  say(b, text) {
    T.asked = text.trim(); if (!T.asked) { T.want = { ...understand("5 odds", b.picks), total: T.want.total || 5 }; T.off.clear(); recut(b); return; }
    T.want = understand(T.asked, b.picks); if (T.want.stake) T.stake = T.want.stake;
    T.off = new Set(T.want.not.map((k) => NOT[k]).filter(Boolean));
    if (T.want.only.length && T.want.only.every((k) => NOT[k] || /overs|unders/.test(k))) { const on = new Set(T.want.only.map((k) => NOT[k] || "goals")); for (const k of Object.keys(GLYPH)) if (!on.has(k)) T.off.add(k); }
    recut(b);
    if (T.want.missed.length) toast(`Didn't catch “${T.want.missed.slice(0, 3).join(" ")}”`);
  },
  kind(b, k) {
    T.want.not = []; T.want.only = [];
    if (T.off.has(k)) T.off.delete(k); else if (T.off.size < Object.keys(GLYPH).length - 1) T.off.add(k); else { toast("Leave one on"); return; }
    recut(b);
  },
  swap(b, i) {
    const l = T.slip.legs[i]; T.tried.add(l.m.id + l.c.bet);
    const n = swap(cloth(b), T.want, T.slip.legs, i, T.tried);
    if (!n) { toast("Nothing else like it"); return; }
    T.slip.legs[i] = n; T.slip.why = "fits";
  },
  drop(b, i) { T.slip.legs.splice(i, 1); T.slip.why = "fits"; },
  keep(b) {
    const k = store.get("slips", []), s = { day: b.day, odds: total(T.slip.legs), legs: T.slip.legs.map(({ m, c }) => ({ id: m.id, bet: c.bet, say: brief(m, c.say), odds: c.odds, home: m.home, away: m.away, kickoff: m.kickoff })) };
    const key = (x) => x.day + x.legs.map((l) => l.id + l.bet).join();
    if (k.some((x) => key(x) === key(s))) { toast("Already kept"); return; }
    toast(store.set("slips", [s, ...k].slice(0, 30)) ? "Kept" : "Can't keep things in this browser");
  },
  forget(b, i) { const k = store.get("slips", []); k.splice(i, 1); store.set("slips", k); },
  share(b) { return share("Nod slip", `Nod, ${day(b.day)}\n\n${T.slip.legs.map(({ m, c }) => `${brief(m, c.say)} (${odds(c.odds)})\n${names(m).join(" v ")}, ${time(m.kickoff)}`).join("\n\n")}\n\nTotal ${odds(total(T.slip.legs))}`, link(T.slip.legs, b.day)); },
  stake(v) { T.stake = Math.min(+v.replace(/\D/g, "") || 0, 1e9); return money(T.stake * total(T.slip.legs)); },
  open(b, d, code) {                                       // a shared link
    if (d !== b.day) { toast("That slip was for another day"); return; }
    const l = code.split(",").map((x) => { const [id, bet] = x.split("."), m = by(b).get(id), c = m?.claims?.find((y) => y.bet === bet); return c && { m, c }; }).filter(Boolean);
    if (l.length) { T.want = { ...understand("5 odds", b.picks), total: total(l) }; T.slip = { legs: l, why: "fits", had: l.length }; T.shared = true; T.asked = ""; T.off.clear(); }
  },
};

// mark the slips kept on this phone, for as long as the results are held
export async function markKept() {
  const k = store.get("slips", []), open = [...new Set(k.filter((s) => s.legs.some((l) => !l.result)).map((s) => s.day))].slice(0, 7);
  for (const d of open) {
    let r = null;
    try { const x = await fetch(`/claims/${d}.json`); if (x.ok) r = await x.json(); } catch { /* offline: next time */ }
    if (r) for (const s of k) if (s.day === d) for (const l of s.legs) l.result ||= r[l.id]?.claims?.[l.bet] || null;
  }
  if (open.length) store.set("slips", k);
}

/* ---------- Results ---------- */
let which = "all", told = null;
const KINDS = [["all", "All"], ["six", "The Six"], ["fifty", "One Fifty"]];
const chosen = (d) => which === "fifty" ? (d.fifty ? [{ id: "f", bet: d.fifty.legs[0]?.bet, say: d.fifty.legs.map((l) => l.say).join(" + "), odds: d.fifty.odds, result: d.fifty.result, home: d.fifty.legs[0]?.home || "", away: d.fifty.legs[0]?.away || "", final: d.fifty.legs[0]?.final }] : []) : which === "six" ? d.picks.filter((p) => d.six.includes(p.id)) : d.picks;
function results(b, r) {
  const days = r.days.map((d) => ({ day: d.day, picks: chosen(d) })).filter((d) => d.picks.length), n = (x) => days.reduce((a, d) => a + d.picks.filter((p) => p.result === x).length, 0), won = n("won"), lost = n("lost");
  const top = Math.max(won, lost, 1), size = (x) => Math.max(.24, Math.sqrt(x / top)).toFixed(3);
  return `<div class="score" role="img" aria-label="${won} landed, ${lost} missed"><span class="won" style="--s:${size(won)}"><b>${won}</b></span><span class="lost" style="--s:${size(lost)}"><b>${lost}</b></span></div>
    <p class="key"><span>landed</span><span>missed</span></p>
    <div class="days">${days.map((d) => `<section><h2>${esc(day(d.day))}</h2><div class="dots">${d.picks.map((p, i) => `<button data-tell="${d.day}/${i}" aria-label="${esc(brief(p, p.say))}" aria-pressed="${told === `${d.day}/${i}`}">${dot(p.result)}</button>`).join("")}</div>${d.picks.map((p, i) => (told === `${d.day}/${i}` ? `<div class="told">${p.bet ? shape(p.bet, p.result === "lost") : ""}<b>${esc(brief(p, p.say))}</b><span>${esc(names(by(b).get(p.id) || p).join(" v "))}${p.final ? ` ${esc(p.final)}` : ""}</span><b>${odds(p.odds)}</b></div>` : "")).join("")}</section>`).join("")}</div>
    <p class="law">18+. No pick is certain.${b.priced ? ` Prices read ${esc(b.priced.slice(11, 16))}.` : ""}</p>`;
}
const resultsBar = () => `<div class="tabs" role="group" aria-label="Which picks">${KINDS.map(([k, s]) => `<button data-which="${k}" aria-pressed="${k === which}">${s}</button>`).join("")}</div>`;
export const choose = { league: (l) => { league = l; }, which: (w) => { which = w; told = null; }, tell: (t) => { told = told === t ? null : t; } };

export const SCREENS = [
  { id: "today", name: "Today", icon: icon.today, bar: (b) => (b.picks.length ? `<p id="name" aria-live="polite">One Fifty</p>` : ""), draw: today },
  { id: "tailor", name: "Tailor", icon: icon.tailor, bar: (b) => `<p>${esc(day(b.day))}</p>`, draw: tailor },
  { id: "card", name: "Full Card", icon: icon.card, bar: cardBar, draw: card },
  { id: "results", name: "Results", icon: icon.results, bar: resultsBar, draw: results },
];
