// THE SCREENS. Each is a name, an icon and a function that draws it. To add a feature: write one, add it to the list at the bottom.
import { esc, line, odds, plural, day, stand, slipStand, badge, versus, store, toast, names, brief, icon, mixed, when, SPORTS, phoneOS } from "./ui.js";
import { blend, total, sorts, kindHTML, none } from "./tailor.js";
import { leg } from "./names.js";
import { climb } from "./climb.js";
import { strip as tip, unsafe, who } from "./nudge.js";

const by = (b) => (b.byId ||= new Map(b.picks.map((p) => [p.id, p])));
// a pick on Today, at the price it has now: the same number as on every other screen. `was` is the price it was chosen at.
const claim = (b, l) => { const p = by(b).get(l.id); if (!p) return p; const c = p.claims?.find((c) => c.bet === l.bet), own = p.bet === l.bet; return { p, c: { ...l, was: l.odds, odds: c?.odds || (own && p.odds) || l.odds, result: c?.result ?? (own ? p.result : null) } }; };
const how = ({ p, c }) => stand(p, c.bet, c.result);
const law = (b) => `<p class="law">18+. No pick is certain.${b.priced ? ` Prices read ${esc(b.priced.slice(11, 16))}.` : ""}</p>`;
export const nothing = (big, small = "") => `<div class="nothing"><h1>${big}</h1><p>${small}</p></div>`;

/* ---------- Today: One Fifty and The Six ---------- */
export const daily = (b) => ({ fifty: (b.features.fifty?.legs || []).map((l) => claim(b, l)).filter(Boolean), six: (b.features.six || []).map((l) => claim(b, l)).filter(Boolean).sort((x, y) => x.p.kickoff.localeCompare(y.p.kickoff)) });
function today(b) {
  const making = (b.made || "").slice(0, 10) < b.day;                  // the first minutes after midnight: the day's football isn't done yet
  if (!b.picks.length) return making ? nothing("Choosing today's picks", "Back in a few minutes") : nothing("Nothing on today", "Back at midnight");
  const { fifty, six } = daily(b), s = fifty.length ? slipStand(fifty.map(how)) : null, one = fifty.length === 1 ? how(fifty[0]) : null, tone = (one || s)?.tone || "off", price = total(fifty), was = b.features.fifty?.odds, cost = `<p class="big">${odds(price)}</p>${was && Math.abs(price - was) >= .03 ? `<p class="was">It was ${odds(was)} when Nod chose it</p>` : ""}`;
  const top = one ? `<a class="hero ${tone}" href="#/match/${esc(fifty[0].p.id)}/${esc(fifty[0].c.bet)}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${one.on && !one.over ? " on" : ""}">${esc(!one.on && !one.over ? when(fifty[0].p) : one.word)}</p><h1>${esc(brief(fifty[0].p, fifty[0].c.say))}</h1><p class="quiet match-line">${versus(fifty[0].p, one)}</p>${cost}</a>`
    : s ? `<section class="hero ${tone}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${s.on && !s.over ? " on" : ""}">${esc(s.word)}</p><ul class="duo">${fifty.map(({ p, c }) => line(p, c, true, true)).join("")}</ul>${cost}</section>`
    : `<section class="hero off"><canvas data-orb="off" aria-hidden="true"></canvas><p class="label">One Fifty</p><h1>${making ? "Being chosen" : "None today"}</h1><p class="quiet">${making ? "Back in a few minutes" : "Nothing was good enough"}</p></section>`;
  return `<div class="page duo-col"><div class="col stick"><p class="hello"><b>${esc(day(b.day))}</b><span>${plural(b.picks.length, "match", "matches")}</span></p>${top}${riding(b)}${tip()}</div><div class="col"><h2 class="head">The Six<span class="pips">${[0, 1, 2, 3, 4, 5].map((i) => `<i class="${six[i] ? how(six[i]).tone : "none"}"></i>`).join("")}</span></h2>
    ${six.length < 6 ? `<p class="quiet note">${making ? "Being chosen now." : `${six.length ? `Only ${six.length} today. ` : ""}Nothing else was good enough.`}</p>` : ""}${six.length ? `<ul class="panel list">${six.map(({ p, c }) => line(p, c, mixed(six.map((x) => x.p)), true)).join("")}</ul>` : ""}${law(b)}${phone()}</div></div>`;
}
// your own slips that are still in play, the nearest to its end first
function riding(b) {
  const l = slips.get().filter((s) => s.day <= b.day).slice(0, 20).map((s) => { const legs = legsOf(b, s); return { s, legs, t: slipStand(legs.map((x) => x.s)) }; }).filter((x) => !x.t.over && x.legs.some((z) => !z.s.over)).sort((x, y) => y.t.on - x.t.on).slice(0, 3);
  return l.length ? `<h2 class="head">Your slips</h2><ul class="panel rows">${l.map(({ s, legs, t }) => { const done = legs.filter((x) => x.s.over && x.s.tone === "good").length, next = legs.filter((x) => !x.s.over && !x.s.on)[0]; return `<li><a class="row ride" href="${s.sid ? `#/s/${esc(s.sid)}` : "#/history"}"><span class="grow"><b class="${t.on ? t.tone : ""}">${t.on ? `${done} of ${legs.length} landed` : plural(legs.length, "match", "matches")}</b><small>${legs.some((x) => x.s.on && !x.s.over) ? "Playing now" : next ? `Next at ${when(next.p)}` : "Waiting for the result"}</small></span><span class="price ${t.on ? t.tone : ""}">${odds(s.odds)}</span>${stripOf(legs)}</a></li>`; }).join("")}</ul>` : "";
}
// on the website only: where to get the app
const phone = () => (who.site ? `<section class="panel getbox"><img src="/icon.svg" alt="" width="48" height="48"><p><b>Nod on your phone</b><small>${phoneOS === "ios" ? "On your Home Screen, in one tap" : "Free, for Android"}</small></p><button class="mini" data-do="get">Get it</button></section>` : "");

/* ---------- Tailor: the odds, and which sport ---------- */
const T = { odds: 0, slip: null, shared: false };                      // nothing is chosen until you choose
const QUICK = [2, 3, 5, 10, 20, 50, 100, 500];
const made = (b) => (T.odds && sorts.any() ? blend(b.picks, sorts.get(), T.odds) : null), ready = (b) => { if (!T.slip) T.slip = made(b); };
export const slipKey = (s) => `${s.day}|${s.legs.map((l) => `${l.id}.${l.bet}`).sort().join()}`;
const same = (a, b) => slipKey(a) === slipKey(b);
const asSlip = (b) => ({ day: b.day, odds: T.slip.odds, legs: T.slip.legs.map(({ m, c }) => leg(m, c.bet)) });
export function slipHTML(b) {
  const s = T.slip; if (!s) return T.odds ? nothing("Which sport?", "Tap one or more, and Nod makes the slip.") : nothing("Pick your odds", "Tap a number or type your own, and Nod makes the slip.");
  if (!s.legs.length) return nothing(...(b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3) ? none() : ["All played", "New matches at midnight"]));
  const kept = store.get("slips", []).some((x) => same(x, asSlip(b)));
  return `<h2 class="head">${T.shared ? "Shared with you" : s.far ? "The closest it gets" : plural(s.legs.length, "match", "matches")}<b><number-flow id="total" data-value="${s.odds}"></number-flow></b></h2><ul class="panel list">${s.legs.map(({ m, c }) => line(m, { ...c, result: c.result ?? null }, mixed(s.legs.map((l) => l.m)))).join("")}</ul>
    <div class="acts three"><button class="btn" data-keep${kept ? " disabled" : ""}>${kept ? "Saved" : "Save"}</button><button class="btn quiet" data-do="send">${icon.send}Send</button><button class="btn quiet" data-do="share">${icon.share}Share</button></div>`;
}
export const quickHTML = () => QUICK.map((n) => `<button data-odds="${n}" aria-pressed="${T.odds === n}">${n}</button>`).join("");
function tailor(b) {
  ready(b);
  return `<div class="page duo-col"><div class="col stick"><div class="ask"><canvas data-orb="wait" aria-hidden="true"></canvas><label><span class="hide">The odds you want</span><input id="odds" inputmode="decimal" enterkeyhint="done" autocomplete="off" maxlength="7" placeholder="0.00" value="${T.shared ? odds(T.slip.odds) : T.odds || ""}"></label></div>
    <div class="quick" role="group" aria-label="Quick odds">${quickHTML()}</div>${kindHTML()}</div><div class="col" id="cut" aria-live="polite">${slipHTML(b)}</div></div>`;
}
export const tailorDoes = {
  odds(b, v) { const n = typeof v === "number" ? v : parseFloat(String(v).replace(/,/g, ".").replace(/[^\d.]/g, "")); if (!(n >= 1.3)) return false; T.odds = Math.min(n, 1e5); T.shared = false; T.slip = made(b); return true; },
  kind(b, k) { sorts.flip(k); if (!T.shared) T.slip = made(b); },           // a slip someone sent stays as it was sent
  value: () => T.odds, fresh() { if (!T.shared) T.slip = null; },
  has: () => !!T.slip?.legs.length, slip: (b) => asSlip(b),
  keep(b) { return keepSlip(asSlip(b)); },
  open(b, d, code) {                                       // a shared link
    if (d !== b.day) { toast("That slip was for another day"); return false; }
    const l = code.split(",").map((x) => { const [id, ...z] = x.split("."), bet = z.join("."), m = by(b).get(id), c = m?.claims?.find((y) => y.bet === bet); return c && { m, c }; }).filter(Boolean); if (l.length) { T.slip = { legs: l, odds: total(l), far: false }; T.shared = true; T.odds = 0; }
    return !!l.length;
  },
};

// slips are kept on this phone, and with the profile when there is one (js/me.js listens)
export const slips = { get: () => store.get("slips", []), set: (k) => store.set("slips", k.slice(0, 200)) };
export function keepSlip(x) { const s = { ...x, made: Date.now() }; const k = slips.get(), was = k.find((x) => same(x, s)); if (was) return was; if (!slips.set([s, ...k])) { toast("This browser won't let the app save"); return null; } toast("Saved to Slips"); slips.kept?.(s); return s; }

/* ---------- Full Card: every match of every sport, what is on first ---------- */
let sport = "all", league = "", seek = "";
const plain = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
function card(b) {
  const making = (b.made || "").slice(0, 10) < b.day;                  // the first minutes after midnight: the day's football isn't done yet
  if (!b.picks.length) return making ? nothing("Choosing today's picks", "Back in a few minutes") : nothing("Nothing on today", "Back at midnight");
  const have = Object.keys(SPORTS).filter((k) => b.picks.some((p) => p.sport === k)); if (sport !== "all" && !have.includes(sport)) sport = "all";
  const mine = b.picks.filter((p) => sport === "all" || p.sport === sport), all = [...new Set(mine.map((p) => p.league))].sort(); if (league && !all.includes(league)) league = "";
  const q = plain(seek), d = mine.filter((p) => (!league || p.league === league) && (!q || plain(`${p.home} ${p.away} ${names(p).join(" ")} ${p.league}`).includes(q))).map((p) => ({ p, s: stand(p) })), on = d.filter((x) => x.s.on), next = d.filter((x) => !x.s.on && !x.s.over), done = d.filter((x) => !x.s.on && x.s.over).reverse(), hours = [...new Set(next.map((x) => x.p.kickoff.slice(0, 16)))], many = sport === "all" && have.length > 1;
  const block = (name, x, timed) => (x.length ? `<section${timed ? ` class="timed${many ? "" : " one_"}"` : ""}><h2 class="head">${name}</h2><ul class="panel list">${x.map(({ p }) => line(p, {}, many, true)).join("")}</ul></section>` : ""), chip = (k, n) => `<button data-sport="${k}" aria-pressed="${k === sport}">${icon[k]}<span>${n}</span></button>`;
  return `<div class="page">${have.length > 1 ? `<div class="sports" role="group" aria-label="Sport">${chip("all", "All")}${have.map((k) => chip(k, SPORTS[k])).join("")}</div>` : ""}
    ${b.picks.length > 8 ? `<label class="search">${icon.find}<span class="hide">Find a team</span><input id="seek" type="search" enterkeyhint="search" autocomplete="off" placeholder="Find in ${plural(b.picks.length, "match", "matches")}" value="${esc(seek)}"></label>` : ""}
    <div id="found">${found()}</div>${law(b)}</div>`;
  function found() { const pick = sport !== "all" && all.length > 1 || have.length === 1 && all.length > 1; return `${pick || q ? `<div class="tools">${pick ? `<select data-league aria-label="League"><option value="">Every league</option>${all.map((l) => `<option${l === league ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>` : `<span></span>`}<span class="quiet">${plural(d.length, "match", "matches")}</span></div>` : ""}
    <div class="blocks">${block("Live", on)}${hours.map((h) => block(when({ kickoff: h }), next.filter((x) => x.p.kickoff.slice(0, 16) === h), true)).join("")}${block("Finished", done)}</div>${d.length ? "" : nothing("Nothing found", "Try another name")}`; }
}

/* ---------- History: your slips, and everything Nod ever said ---------- */
let tab = null, kind = "all"; const opened = new Set();
const KINDS = [["all", "Every pick"], ["six", "The Six"], ["fifty", "One Fifty"]];
const past = (d) => (kind === "six" ? [...d.picks, ...(d.more || [])].filter((p) => d.six.includes(p.id)) : kind === "fifty" ? (d.fifty ? d.fifty.legs.map((l) => ({ ...l, result: l.result ?? d.fifty.result })) : []) : d.picks);
const strip = (all) => `<span class="strip">${all.map((s) => `<i class="${s.tone}${s.on && !s.over ? " live" : ""}"></i>`).join("")}</span>`;
const fold = (key, head, body) => `<details class="panel fold" data-key="${esc(key)}"${opened.has(key) ? " open" : ""}><summary>${head}</summary>${body}</details>`;
const now = (b, l, d) => { const p = by(b).get(l.id); return p && p.kickoff.slice(0, 10) >= d ? p : { ...l, site_path: null, kickoff: l.kickoff || `${d}T00:00+01:00`, link: false }; };
export const legsOf = (b, s) => s.legs.map((l) => { const p = now(b, l, s.day), r = l.result || p.claims?.find((c) => c.bet === l.bet)?.result || null; return { p, l, r, s: stand(p, l.bet, r) }; });
export const stripOf = (legs) => strip(legs.map((x) => x.s));
export const linesOf = (legs) => `<ul class="list">${legs.map(({ p, l, r }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: r }, mixed(legs.map((x) => x.p)))).join("")}</ul>`;
function mine(b) {
  const k = slips.get(); if (!k.length) return `${nothing("No slips yet", "Tap prices under Matches to build one, or say the odds under Build")}<a class="btn" href="#/card" style="max-width:16rem;margin:-3rem auto 0">Build a slip</a>`;
  return unsafe(k.length) + k.map((s) => {
    const legs = legsOf(b, s), t = slipStand(legs.map((x) => x.s)), key = esc(slipKey(s));
    return fold(`m${slipKey(s)}`, `<span class="when">${t.on || t.over ? badge(t) : ""}<span class="grow"><b class="cut">${esc(legs[0].l.say)}</b><small class="quiet">${legs.length > 1 ? `and ${legs.length - 1} more, ` : ""}${esc(day(s.day))}${s.from ? `, from ${esc(s.from)}` : ""}</small></span></span><span class="price ${t.tone}">${odds(s.odds)}</span>${stripOf(legs)}`, `${linesOf(legs)}<div class="acts three"><button class="btn quiet" data-do="send" data-key="${key}">${icon.send}Send</button><button class="btn quiet" data-do="share" data-key="${key}">${icon.share}Share</button><button class="btn quiet" data-do="forget" data-key="${key}">Remove</button></div>`);
  }).join("");
}
const tell = (s) => { const done = s.filter((x) => x.over && x.tone !== "off").length; return done ? `${s.filter((x) => x.over && x.tone === "good").length} of ${done} landed` : s.every((x) => x.over) ? "All void" : `${s.length} to play`; };
function nods(b, r) {
  const days = r.days.map((d) => ({ d: d.day, x: past(d).map((l) => { const p = now(b, l, d.day); return { p, l, s: stand(p, l.bet, l.result) }; }) })).filter((d) => d.x.length), n = (t) => days.reduce((a, d) => a + d.x.filter((y) => y.s.over && y.s.tone === t).length, 0);
  return `<div class="tally"><p class="good"><b>${n("good")}</b>landed</p><p class="bad"><b>${n("bad")}</b>missed</p><p class="off"><b>${n("off")}</b>void</p></div><div class="quick small" role="group" aria-label="Which picks">${KINDS.map(([k, s]) => `<button data-which="${k}" aria-pressed="${k === kind}">${s}</button>`).join("")}</div>
    ${days.map((d, i) => fold(`d${d.d}`, `<span class="when"><b>${esc(day(d.d))}</b></span><span class="quiet">${tell(d.x.map((y) => y.s))}</span>${strip(d.x.map((y) => y.s))}`, `<ul class="list">${d.x.map(({ p, l }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: l.result ?? null }, mixed(d.x.map((y) => y.p)))).join("")}</ul>`)).join("")}`;
}
function history(b, r) {
  const on = tab ?? (slips.get().length ? "mine" : "nod");
  return `<div class="page thin"><div class="sides_" role="group" aria-label="Whose slips">${[["mine", "My slips"], ["nod", "Nod's picks"]].map(([k, s]) => `<button data-tab="${k}" aria-pressed="${k === on}">${s}</button>`).join("")}</div>${on === "mine" ? mine(b) : nods(b, r)}</div>`;
}
export const choose = { seek: (t) => { seek = t; }, league: (l) => { league = l; }, sport: (x) => { sport = x; league = ""; }, tab: (t) => { tab = t; }, which: (w) => { kind = w; }, fold: (k, on) => { on ? opened.add(k) : opened.delete(k); } };

// mark the slips and the climbs kept on this phone, for as long as the results are held. A game after midnight is marked under its own date.
export async function markKept() {
  const k = slips.get(), climbs = store.get("climbs", { at: 0, list: [] }), all = [...k, ...climbs.list.flatMap((c) => c.rungs)], on = (l, s) => (l.kickoff || s.day).slice(0, 10), open = [...new Set(all.flatMap((s) => s.legs.filter((l) => !l.result).map((l) => on(l, s))))].sort().slice(-10); let new_ = 0;
  for (const d of open) { let r = null; try { const x = await fetch(`/claims/${d}.json`); if (x.ok) r = await x.json(); } catch { /* offline, or nothing marked yet: next time */ }
    if (r) for (const s of all) for (const l of s.legs) if (!l.result && on(l, s) === d && r[l.id]?.claims?.[l.bet]) { l.result = r[l.id].claims[l.bet]; l.final ||= r[l.id].final || null; new_++; } }
  if (new_) { slips.set(k); store.set("climbs", climbs); }
}
// is anything on screen about corners before the break?
export const aboutHalfCorners = (p) => p.sport === "football" && /^h1_corners/.test(p.bet) || (p.sport === "football" && (p.claims || []).some((c) => /^h1_corners/.test(c.bet)));

export const SCREENS = [{ id: "today", name: "Today", draw: today }, { id: "tailor", name: "Tailor", draw: tailor }, { id: "climb", name: "Climb", draw: (b) => climb(b) }, { id: "card", name: "Matches", draw: card }, { id: "history", name: "Slips", draw: history }];
