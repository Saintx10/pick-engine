// THE SECTIONS. The screen is always the same two things: the core, and a list. Each section says what the core shows and what the list holds.
// To add a feature: write one, add it to SECTIONS at the bottom.
//   core(b, r)  -> { nodes, at, share, dial }        what is in orbit
//   read(b, r)  -> { big, two, under, match }        what is written in the middle
//   list(b, r)  -> html
import { esc, line, mark, odds, money, plural, day, state, store, share, toast, time, names, brief, icon } from "./ui.js";
import { peek } from "./match.js";
import { understand, cut, swap, total, about } from "./tailor.js";

const by = (b) => (b.byId ||= new Map(b.picks.map((p) => [p.id, p])));
const claim = (b, l) => { const p = by(b).get(l.id); return p && { p, c: { ...l, result: p.claims?.find((c) => c.bet === l.bet)?.result ?? (p.bet === l.bet ? p.result : null) } }; };
const how = (p, r) => { const s = state({ kickoff: p.kickoff, result: r === undefined ? p.result : r }); return s === "on" ? "live" : s; };
const law = (b) => `<p class="law">18+. No pick is certain.${b.priced ? ` Prices read ${esc(b.priced.slice(11, 16))}.` : ""}</p>`;
const nothing = (big, small) => `<div class="nothing"><h1>${big}</h1><p>${small}</p></div>`;
const reading = (x) => (x ? { big: odds(x.c?.odds ?? x.p.odds), under: brief(x.p, x.c?.say ?? x.p.pick), match: `${names(x.p).join(" v ")}, ${x.p.final || time(x.p.kickoff)}` } : { big: "", under: "", match: "" });

/* ---------- Today: One Fifty and The Six ---------- */
let at = 0;
const daily = (b) => { const f = (b.features.fifty?.legs || []).map((l) => claim(b, l)).filter(Boolean), s = (b.features.six || []).map((l) => claim(b, l)).filter(Boolean).sort((x, y) => x.p.kickoff.localeCompare(y.p.kickoff)); return { f, s, all: [...f, ...s] }; };
const today = {
  id: "today", name: "Today",
  core(b) { const d = daily(b).all; at = Math.min(at, Math.max(0, d.length - 1)); return { nodes: d.map((x) => how(x.p, x.c.result)), at }; },
  read: (b) => reading(daily(b).all[at]),
  pick(i) { at = i; }, find: (b, id, bet) => daily(b).all.findIndex((x) => x.p.id === id && x.c.bet === bet),
  list(b) {
    if (!b.picks.length) return nothing("No football today", "Back at midnight");
    const { f, s } = daily(b), row = ({ p, c }, i) => line(p, c, { open: i === at, inside: peek(p, c.bet), lead: i < f.length });
    return `<h2>One Fifty${f.length > 1 ? `<span>${odds(b.features.fifty.odds)} together</span>` : ""}</h2>${f.length ? `<ul class="list">${f.map(row).join("")}</ul>` : `<p class="soft pad">Nothing good enough at 1.50 today</p>`}
      <h2>The Six${s.length < 6 ? `<span>only ${s.length} good enough today</span>` : ""}</h2><ul class="list">${s.map((x, i) => row(x, i + f.length)).join("")}</ul>${law(b)}`;
  },
};

/* ---------- Full Card ---------- */
let league = "", spot = 0;
const shown = (b) => b.picks.filter((p) => !league || p.league === league);
const card = {
  id: "card", name: "Full Card",
  core(b) { const d = shown(b); spot = Math.min(spot, Math.max(0, d.length - 1)); return { nodes: d.map((p) => how(p)), at: spot }; },
  read: (b) => { const p = shown(b)[spot]; return reading(p && { p }); },
  pick(i) { spot = i; }, find: (b, id) => shown(b).findIndex((p) => p.id === id),
  list(b) {
    if (!b.picks.length) return nothing("No football today", "Back at midnight");
    const all = [...new Set(b.picks.map((p) => p.league))].sort(); if (league && !all.includes(league)) league = "";
    const d = shown(b); let h = "";
    return `<div class="bar"><select data-league aria-label="League"><option value="">Every league</option>${all.map((l) => `<option${l === league ? " selected" : ""}>${esc(l)}</option>`).join("")}</select><span>${plural(d.length, "match", "matches")}</span></div>
      ${d.map((p, i) => { const t = time(p.kickoff), head = t === h ? "" : `${h ? "</ul>" : ""}<h2>${(h = t)}</h2><ul class="list">`; return head + line(p, {}, { open: i === spot, inside: peek(p) }); }).join("")}</ul>${law(b)}`;
  },
};

/* ---------- Tailor ---------- */
export const LOW = 1.5, HIGH = 1000;
const span = Math.log(HIGH / LOW), KIND = { result: "Winner", goals: "Goals", corners: "Corners", cards: "Bookings", shots: "Shots" };
const NOT = { wins: "result", chance: "result", both: "goals", goals: "goals", overs: "goals", unders: "goals", corners: "corners", cards: "cards", shots: "shots", fouls: "shots" };
const T = { asked: "", want: null, slip: null, off: new Set(), tried: new Set(), stake: 1000, shared: false };
const cloth = (b) => (T.off.size ? b.picks.map((p) => ({ ...p, claims: (p.claims || []).filter((c) => !T.off.has(about(c))) })) : b.picks);
const recut = (b) => { T.tried = new Set(); T.shared = false; T.slip = cut(cloth(b), T.want); };
const ready = (b) => { if (!T.want) { T.want = understand("5 odds", b.picks); recut(b); } };
const link = (legs, d) => `${location.origin}/#/slip/${d}/${legs.map((l) => `${l.m.id}.${l.c.bet}`).join(",")}`;

export function slipHTML(b) {
  const s = T.slip, why = { few: `Only ${s.had} fit`, far: "The closest it can get" }[s.why];
  if (!s.legs.length) return b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3) ? nothing("Nothing fits", "Loosen it a little") : nothing("All played", "New matches at midnight");
  return `<h2>${T.shared ? "Shared with you" : "Your slip"}<span>${why && !T.shared ? why : plural(s.legs.length, "match", "matches")}</span></h2><ul class="list">${s.legs.map((l, i) => line(l.m, { bet: l.c.bet, say: l.c.say, odds: l.c.odds, result: l.c.result ?? null }, { tools: `<button class="round" data-swap="${i}" aria-label="Swap ${esc(l.c.say)}">${icon.swap}</button><button class="round" data-drop="${i}" aria-label="Remove ${esc(l.c.say)}">${icon.shut}</button>` })).join("")}</ul>
    <p class="pays"><label>₦<input id="stake" inputmode="numeric" value="${T.stake}" autocomplete="off" aria-label="Stake"></label><span>pays</span><output for="stake">${money(T.stake * total(s.legs))}</output></p>
    <p class="acts wide"><button class="btn" data-share>Share</button><button class="btn quiet" data-keep>Keep</button></p>`;
}

const tailor = {
  id: "tailor", name: "Tailor",
  core(b) { ready(b); return { nodes: T.slip.legs.map((l) => how(l.m)), at: -1, dial: Math.min(1, Math.max(0, Math.log((T.want.total || 5) / LOW) / span)) }; },
  read(b) { ready(b); const n = T.slip.legs.length; return { big: n ? odds(total(T.slip.legs)) : odds(T.want.total || 5), under: "", match: "", dim: !n }; },
  list(b) {
    ready(b); const k = store.get("slips", []);
    return `<form><input id="ask" maxlength="240" aria-label="Say what you want" placeholder="Say it: 4 matches, no corners" enterkeyhint="go" autocomplete="off" value="${esc(T.asked)}"></form>
      <div class="chips" role="group" aria-label="What to use">${Object.entries(KIND).map(([i, n]) => `<button data-kind="${i}" aria-pressed="${!T.off.has(i)}">${n}</button>`).join("")}</div>
      <div id="cut">${slipHTML(b)}</div>
      ${k.length ? `<h2>Kept</h2>${k.map((s, i) => { const r = s.legs.map((l) => l.result || (Date.parse(l.kickoff) > Date.now() ? "before" : "wait")); return `<details><summary><span>${esc(day(s.day))}</span><span class="marks">${r.map(mark).join("")}</span><b>${odds(s.odds)}</b></summary><ul class="mini">${s.legs.map((l, j) => `<li>${mark(r[j])}<span>${esc(l.say)}</span><b>${odds(l.odds)}</b></li>`).join("")}</ul><button class="soft" data-forget="${i}">Delete</button></details>`; }).join("")}` : ""}`;
  },
};

export const tailorDoes = {
  turn(b, u) { T.want.total = LOW * Math.exp(Math.min(1, Math.max(0, u)) * span); if (T.want.count && !T.asked) T.want.count = null; recut(b); },
  level: () => Math.log((T.want?.total || 5) / LOW) / span, wanted: () => T.want?.total || 5,
  say(b, text) {
    T.asked = text.trim(); if (!T.asked) { T.want = { ...understand("5 odds", b.picks), total: T.want.total || 5 }; T.off.clear(); recut(b); return; }
    T.want = understand(T.asked, b.picks); if (T.want.stake) T.stake = T.want.stake;
    T.off = new Set(T.want.not.map((k) => NOT[k]).filter(Boolean));
    if (T.want.only.length && T.want.only.every((k) => NOT[k])) { const on = new Set(T.want.only.map((k) => NOT[k])); for (const k of Object.keys(KIND)) if (!on.has(k)) T.off.add(k); }
    recut(b); if (T.want.missed.length) toast(`Didn't catch “${T.want.missed.slice(0, 3).join(" ")}”`);
  },
  kind(b, k) {
    if (T.off.has(k)) T.off.delete(k); else if (T.off.size < Object.keys(KIND).length - 1) T.off.add(k); else { toast("Leave one on"); return; }
    T.want.not = []; T.want.only = []; T.asked = ""; recut(b);
  },
  swap(b, i) { const l = T.slip.legs[i]; T.tried.add(l.m.id + l.c.bet); const n = swap(cloth(b), T.want, T.slip.legs, i, T.tried); if (!n) { toast("Nothing else like it"); return; } T.slip.legs[i] = n; T.slip.why = "fits"; },
  drop(b, i) { T.slip.legs.splice(i, 1); T.slip.why = "fits"; },
  keep(b) {
    const k = store.get("slips", []), s = { day: b.day, odds: total(T.slip.legs), legs: T.slip.legs.map(({ m, c }) => ({ id: m.id, bet: c.bet, say: brief(m, c.say), odds: c.odds, home: m.home, away: m.away, kickoff: m.kickoff })) }, key = (x) => x.day + x.legs.map((l) => l.id + l.bet).join();
    if (k.some((x) => key(x) === key(s))) { toast("Already kept"); return; }
    toast(store.set("slips", [s, ...k].slice(0, 30)) ? "Kept" : "Can't keep things in this browser");
  },
  forget(b, i) { const k = store.get("slips", []); k.splice(i, 1); store.set("slips", k); },
  share: (b) => share("Nod slip", `Nod, ${day(b.day)}\n\n${T.slip.legs.map(({ m, c }) => `${brief(m, c.say)} (${odds(c.odds)})\n${names(m).join(" v ")}, ${time(m.kickoff)}`).join("\n\n")}\n\nTotal ${odds(total(T.slip.legs))}`, link(T.slip.legs, b.day)),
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
let which = "all";
const KINDS = [["all", "All"], ["six", "The Six"], ["fifty", "One Fifty"]], NIGHT = "T00:00+01:00";
const chosen = (d) => which === "fifty" ? (d.fifty ? [{ id: "", say: d.fifty.legs.map((l) => l.say).join(" + "), odds: d.fifty.odds, result: d.fifty.result, home: d.fifty.legs[0]?.home || "", away: d.fifty.legs[0]?.away || "", final: d.fifty.legs[0]?.final }] : []) : which === "six" ? d.picks.filter((p) => d.six.includes(p.id)) : d.picks;
const days = (r) => r.days.map((d) => ({ day: d.day, picks: chosen(d) })).filter((d) => d.picks.length), tally = (p, x) => p.filter((y) => y.result === x).length;
const count = (r) => { const all = days(r).flatMap((d) => d.picks); return [tally(all, "won"), tally(all, "lost")]; };
const results = {
  id: "results", name: "Results",
  core: (b, r) => ({ nodes: [], at: -1, share: count(r) }),
  read(b, r) { const [w, l] = count(r); return { two: [[w, "landed"], [l, "missed"]] }; },
  list: (b, r) => `<div class="chips tabs" role="group" aria-label="Which picks">${KINDS.map(([k, s]) => `<button data-which="${k}" aria-pressed="${k === which}">${s}</button>`).join("")}</div>
    ${days(r).map((d, i) => `<details${i ? "" : " open"}><summary><span>${esc(day(d.day))}</span><span class="soft">${tally(d.picks, "won")} landed, ${tally(d.picks, "lost")} missed</span></summary><ul class="list">${d.picks.map((p) => { const q = by(b).get(p.id); return line({ kickoff: d.day + NIGHT, ...(q || {}), ...p, pick: p.say, late: null, kickoff: q?.kickoff || d.day + NIGHT }); }).join("")}</ul></details>`).join("") || nothing("Nothing yet", "The first results come in today")}${law(b)}`,
};
export const choose = { league: (l) => { league = l; spot = 0; }, which: (w) => { which = w; } };

export const SECTIONS = [today, tailor, card, results];
