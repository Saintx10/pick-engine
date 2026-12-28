// THE SCREENS. Each is a name, an icon and a function that draws it. To add a feature: write one, add it to the list at the bottom.
import { esc, line, odds, plural, day, stand, slipStand, badge, versus, store, share, toast, time, names, brief, icon, mixed, night, SPORTS } from "./ui.js";
import { cut, total } from "./tailor.js";

const by = (b) => (b.byId ||= new Map(b.picks.map((p) => [p.id, p])));
const claim = (b, l) => { const p = by(b).get(l.id); return p && { p, c: { ...l, result: p.claims?.find((c) => c.bet === l.bet)?.result ?? (p.bet === l.bet ? p.result : null) } }; };
const how = ({ p, c }) => stand(p, c.bet, c.result);
const law = (b) => `<p class="law">18+. No pick is certain.${b.priced ? ` Prices read ${esc(b.priced.slice(11, 16))}.` : ""}</p>`;
const nothing = (big, small = "") => `<div class="nothing"><h1>${big}</h1><p>${small}</p></div>`;

/* ---------- Today: One Fifty and The Six ---------- */
export const daily = (b) => ({ fifty: (b.features.fifty?.legs || []).map((l) => claim(b, l)).filter(Boolean), six: (b.features.six || []).map((l) => claim(b, l)).filter(Boolean).sort((x, y) => x.p.kickoff.localeCompare(y.p.kickoff)) });
function today(b) {
  if (!b.picks.length) return nothing("Nothing on today", "Back at midnight");
  const { fifty, six } = daily(b), s = fifty.length ? slipStand(fifty.map(how)) : null, one = fifty.length === 1 ? how(fifty[0]) : null, tone = (one || s)?.tone || "off";
  const top = one ? `<a class="hero ${tone}" href="#/match/${esc(fifty[0].p.id)}/${esc(fifty[0].c.bet)}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${one.on && !one.over ? " on" : ""}">${esc(one.word)}${!one.on && !one.over && night(fifty[0].p) ? " tonight" : ""}</p><h1>${esc(brief(fifty[0].p, fifty[0].c.say))}</h1><p class="quiet match-line">${versus(fifty[0].p, one)}</p><p class="big">${odds(b.features.fifty.odds)}</p></a>`
    : s ? `<section class="hero ${tone}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${s.on && !s.over ? " on" : ""}">${esc(s.word)}</p><ul class="duo">${fifty.map(({ p, c }) => line(p, c, true)).join("")}</ul><p class="big">${odds(b.features.fifty.odds)}</p></section>`
    : `<section class="hero off"><canvas data-orb="off" aria-hidden="true"></canvas><p class="label">One Fifty</p><h1>None today</h1><p class="quiet">Nothing was good enough</p></section>`;
  return `<div class="page duo-col"><div class="col stick">${top}</div><div class="col"><h2 class="head">The Six<span class="pips">${[0, 1, 2, 3, 4, 5].map((i) => `<i class="${six[i] ? how(six[i]).tone : "none"}"></i>`).join("")}</span></h2>
    ${six.length < 6 ? `<p class="quiet note">${six.length ? `Only ${six.length} today. ` : ""}Nothing else was good enough.</p>` : ""}${six.length ? `<ul class="panel list">${six.map(({ p, c }) => line(p, c, mixed(six.map((x) => x.p)))).join("")}</ul>` : ""}${law(b)}</div></div>`;
}

/* ---------- Tailor: the odds, nothing else ---------- */
const T = { odds: 5, slip: null, shared: false };
const QUICK = [2, 3, 5, 10, 20, 50, 100, 500];
const ready = (b) => { if (!T.slip) T.slip = cut(b.picks, T.odds); };
const same = (a, b) => a.day === b.day && a.legs.map((l) => l.id + l.bet).join() === b.legs.map((l) => l.id + l.bet).join();
const asSlip = (b) => ({ day: b.day, odds: T.slip.odds, legs: T.slip.legs.map(({ m, c }) => ({ id: m.id, bet: c.bet, say: brief(m, c.say), odds: c.odds, home: names(m)[0], away: names(m)[1], kickoff: m.kickoff, sport: m.sport, logo_h: m.logo_h, logo_a: m.logo_a })) });
export function slipHTML(b) {
  const s = T.slip; if (!s.legs.length) return nothing("All played", "New matches at midnight");
  const kept = store.get("slips", []).some((x) => same(x, asSlip(b)));
  return `<h2 class="head">${T.shared ? "Shared with you" : s.far ? "The closest it gets" : plural(s.legs.length, "match", "matches")}<b><number-flow id="total" data-value="${s.odds}"></number-flow></b></h2><ul class="panel list">${s.legs.map(({ m, c }) => line(m, { ...c, result: c.result ?? null }, mixed(s.legs.map((l) => l.m)))).join("")}</ul>
    <div class="acts"><button class="btn" data-keep${kept ? " disabled" : ""}>${kept ? "Saved" : "Save"}</button><button class="btn quiet" data-share>Share</button></div>`;
}
export const quickHTML = () => QUICK.map((n) => `<button data-odds="${n}" aria-pressed="${T.odds === n}">${n}</button>`).join("");
function tailor(b) {
  ready(b);
  return `<div class="page duo-col"><div class="col stick"><div class="ask"><canvas data-orb="wait" aria-hidden="true"></canvas><label><span class="hide">The odds you want</span><input id="odds" inputmode="decimal" enterkeyhint="done" autocomplete="off" maxlength="7" value="${T.shared ? odds(T.slip.odds) : T.odds}"></label></div>
    <div class="quick" role="group" aria-label="Quick odds">${quickHTML()}</div></div><div class="col" id="cut" aria-live="polite">${slipHTML(b)}</div></div>`;
}
export const tailorDoes = {
  odds(b, v) { const n = typeof v === "number" ? v : parseFloat(String(v).replace(/,/g, ".").replace(/[^\d.]/g, "")); if (!(n >= 1.3)) return false; T.odds = Math.min(n, 1e5); T.shared = false; T.slip = cut(b.picks, T.odds); return true; },
  value: () => T.odds, fresh() { if (!T.shared) T.slip = null; },
  keep(b) { const k = store.get("slips", []), s = asSlip(b); if (!k.some((x) => same(x, s))) toast(store.set("slips", [s, ...k].slice(0, 200)) ? "Saved to History" : "This browser won't let the app save"); },
  share(b) { this.keep(b); return share("Nod slip", `Nod, ${day(b.day)}\n\n${T.slip.legs.map(({ m, c }) => `${brief(m, c.say)} (${odds(c.odds)})\n${names(m).join(" v ")}, ${time(m.kickoff)}`).join("\n\n")}\n\nTotal ${odds(T.slip.odds)}`, `${location.origin}/#/slip/${b.day}/${T.slip.legs.map((l) => `${l.m.id}.${l.c.bet}`).join(",")}`); },
  forget(i) { const k = store.get("slips", []); k.splice(i, 1); store.set("slips", k); },
  open(b, d, code) {                                       // a shared link
    if (d !== b.day) { toast("That slip was for another day"); return; }
    const l = code.split(",").map((x) => { const [id, ...z] = x.split("."), bet = z.join("."), m = by(b).get(id), c = m?.claims?.find((y) => y.bet === bet); return c && { m, c }; }).filter(Boolean); if (l.length) { T.slip = { legs: l, odds: total(l), far: false }; T.shared = true; T.odds = 0; }
  },
};

/* ---------- Full Card: every match of every sport, what is on first ---------- */
let sport = "all", league = "";
function card(b) {
  if (!b.picks.length) return nothing("Nothing on today", "Back at midnight");
  const have = Object.keys(SPORTS).filter((k) => b.picks.some((p) => p.sport === k)); if (sport !== "all" && !have.includes(sport)) sport = "all";
  const mine = b.picks.filter((p) => sport === "all" || p.sport === sport), all = [...new Set(mine.map((p) => p.league))].sort(); if (league && !all.includes(league)) league = "";
  const d = mine.filter((p) => !league || p.league === league).map((p) => ({ p, s: stand(p) })), on = d.filter((x) => x.s.on), next = d.filter((x) => !x.s.on && !x.s.over), done = d.filter((x) => !x.s.on && x.s.over).reverse(), hours = [...new Set(next.map((x) => x.p.kickoff.slice(0, 16)))], many = sport === "all" && have.length > 1;
  const block = (name, x) => (x.length ? `<section><h2 class="head">${name}</h2><ul class="panel list">${x.map(({ p }) => line(p, {}, many)).join("")}</ul></section>` : ""), chip = (k, n) => `<button data-sport="${k}" aria-pressed="${k === sport}">${icon[k]}<span>${n}</span></button>`;
  return `<div class="page">${have.length > 1 ? `<div class="sports" role="group" aria-label="Sport">${chip("all", "All")}${have.map((k) => chip(k, SPORTS[k])).join("")}</div>` : ""}
    <div class="tools">${sport !== "all" && all.length > 1 || have.length === 1 && all.length > 1 ? `<select data-league aria-label="League"><option value="">Every league</option>${all.map((l) => `<option${l === league ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>` : `<span></span>`}<span class="quiet">${plural(d.length, "match", "matches")}</span></div>
    <div class="blocks">${block("Live", on)}${hours.map((h) => block(`${h.slice(11)}${h.slice(0, 10) > b.day ? " tonight" : ""}`, next.filter((x) => x.p.kickoff.slice(0, 16) === h))).join("")}${block("Finished", done)}</div>${law(b)}</div>`;
}

/* ---------- History: your slips, and everything Nod ever said ---------- */
let tab = null, kind = "all"; const opened = new Set();
const KINDS = [["all", "Every pick"], ["six", "The Six"], ["fifty", "One Fifty"]];
const past = (d) => (kind === "six" ? [...d.picks, ...(d.more || [])].filter((p) => d.six.includes(p.id)) : kind === "fifty" ? (d.fifty ? d.fifty.legs.map((l) => ({ ...l, result: l.result ?? d.fifty.result })) : []) : d.picks);
const strip = (tones) => `<span class="strip">${tones.map((t) => `<i class="${t}"></i>`).join("")}</span>`;
const fold = (key, head, body) => `<details class="panel fold" data-key="${esc(key)}"${opened.has(key) ? " open" : ""}><summary>${head}</summary>${body}</details>`;
const now = (b, l, d) => { const p = by(b).get(l.id); return p && p.kickoff.slice(0, 10) >= d ? p : { ...l, site_path: null, kickoff: l.kickoff || `${d}T00:00+01:00`, link: false }; };
function mine(b) {
  const k = store.get("slips", []); if (!k.length) return nothing("No slips yet", "Save one in Tailor and watch it here");
  return k.map((s, i) => {
    const legs = s.legs.map((l) => { const p = now(b, l, s.day), r = l.result || p.claims?.find((c) => c.bet === l.bet)?.result || null; return { p, l, r, s: stand(p, l.bet, r) }; }), t = slipStand(legs.map((x) => x.s));
    return fold(`m${s.day}${s.odds}${s.legs.length}${s.legs[0]?.id}`, `<span class="when">${badge(t)}<b>${esc(day(s.day))}</b></span><span class="price ${t.tone}">${odds(s.odds)}</span>${strip(legs.map((x) => x.s.tone))}`, `<ul class="list">${legs.map(({ p, l, r }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: r }, mixed(legs.map((x) => x.p)))).join("")}</ul><button class="quiet drop" data-forget="${i}">Remove</button>`);
  }).join("");
}
const tell = (s) => { const done = s.filter((x) => x.over && x.tone !== "off").length; return done ? `${s.filter((x) => x.over && x.tone === "good").length} of ${done} landed` : s.every((x) => x.over) ? "All void" : `${s.length} to play`; };
function nods(b, r) {
  const days = r.days.map((d) => ({ d: d.day, x: past(d).map((l) => { const p = now(b, l, d.day); return { p, l, s: stand(p, l.bet, l.result) }; }) })).filter((d) => d.x.length), n = (t) => days.reduce((a, d) => a + d.x.filter((y) => y.s.over && y.s.tone === t).length, 0);
  return `<div class="tally"><p class="good"><b>${n("good")}</b>landed</p><p class="bad"><b>${n("bad")}</b>missed</p><p class="off"><b>${n("off")}</b>void</p></div><div class="quick small" role="group" aria-label="Which picks">${KINDS.map(([k, s]) => `<button data-which="${k}" aria-pressed="${k === kind}">${s}</button>`).join("")}</div>
    ${days.map((d, i) => fold(`d${d.d}`, `<span class="when"><b>${esc(day(d.d))}</b></span><span class="quiet">${tell(d.x.map((y) => y.s))}</span>${strip(d.x.map((y) => y.s.tone))}`, `<ul class="list">${d.x.map(({ p, l }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: l.result ?? null }, mixed(d.x.map((y) => y.p)))).join("")}</ul>`)).join("")}`;
}
function history(b, r) {
  tab ??= store.get("slips", []).length ? "mine" : "nod";
  return `<div class="page thin"><div class="tabs" role="group" aria-label="Whose history">${[["mine", "My slips"], ["nod", "Nod's picks"]].map(([k, s]) => `<button data-tab="${k}" aria-pressed="${k === tab}">${s}</button>`).join("")}</div>${tab === "mine" ? mine(b) : nods(b, r)}</div>`;
}
export const choose = { league: (l) => { league = l; }, sport: (x) => { sport = x; league = ""; }, tab: (t) => { tab = t; }, which: (w) => { kind = w; }, fold: (k, on) => { on ? opened.add(k) : opened.delete(k); } };

// mark the slips kept on this phone, for as long as the results are held
export async function markKept() {
  const k = store.get("slips", []), on = (l, s) => (l.kickoff || s.day).slice(0, 10), open = [...new Set(k.flatMap((s) => s.legs.filter((l) => !l.result).map((l) => on(l, s))))].sort().slice(-10);      // a game after midnight is marked under its own date
  for (const d of open) { let r = null; try { const x = await fetch(`/claims/${d}.json`); if (x.ok) r = await x.json(); } catch { /* offline, or nothing marked yet: next time */ }
    if (r) for (const s of k) for (const l of s.legs) if (on(l, s) === d) { l.result ||= r[l.id]?.claims?.[l.bet] || null; l.final ||= r[l.id]?.final || null; } }
  if (open.length) store.set("slips", k);
}
// is anything on screen about corners before the break?
export const aboutHalfCorners = (p) => p.sport === "football" && /^h1_corners/.test(p.bet) || (p.sport === "football" && (p.claims || []).some((c) => /^h1_corners/.test(c.bet)));

export const SCREENS = [{ id: "today", name: "Today", draw: today }, { id: "tailor", name: "Tailor", draw: tailor }, { id: "card", name: "Full Card", draw: card }, { id: "history", name: "History", draw: history }];
