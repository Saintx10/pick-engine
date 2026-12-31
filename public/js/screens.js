// THE SCREENS. Each is a name, an icon and a function that draws it. To add a feature: write one, add it to the list at the bottom.
import { esc, line, crest, odds, plural, day, stand, slipStand, badge, versus, store, toast, names, brief, icon, mixed, when, SPORTS, phoneOS } from "./ui.js";
import { blend, total, sorts, kindHTML, none, about, cloth, only } from "./tailor.js";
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
function today(b, r) {
  const making = (b.made || "").slice(0, 10) < b.day;                  // the first minutes after midnight: the day's football isn't done yet
  if (!b.picks.length) return making ? nothing("Choosing today's picks", "Back in a few minutes") : nothing("Nothing on today", "Back at midnight");
  const { fifty, six } = daily(b), s = fifty.length ? slipStand(fifty.map(how)) : null, one = fifty.length === 1 ? how(fifty[0]) : null, tone = (one || s)?.tone || "off", price = total(fifty), was = b.features.fifty?.odds, cost = `<p class="big">${odds(price)}</p>${was && Math.abs(price - was) >= .03 ? `<p class="was">It was ${odds(was)} when Nod chose it</p>` : ""}`;
  const top = one ? `<a class="hero ${tone}" href="#/match/${esc(fifty[0].p.id)}/${esc(fifty[0].c.bet)}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${one.on && !one.over ? " on" : ""}">${esc(!one.on && !one.over ? `${when(fifty[0].p)}${until(fifty[0].p)}` : one.word)}</p><h1>${esc(brief(fifty[0].p, fifty[0].c.say))}</h1><p class="quiet match-line">${versus(fifty[0].p, one)}</p>${cost}</a>`
    : s ? `<section class="hero ${tone}"><canvas data-orb="${tone}" aria-hidden="true"></canvas><p class="label">One Fifty</p><p class="state ${tone}${s.on && !s.over ? " on" : ""}">${esc(s.word)}</p><ul class="duo">${fifty.map(({ p, c }) => line(p, c, true, true)).join("")}</ul>${cost}</section>`
    : `<section class="hero off"><canvas data-orb="off" aria-hidden="true"></canvas><p class="label">One Fifty</p><h1>${making ? "Being chosen" : "None today"}</h1><p class="quiet">${making ? "Back in a few minutes" : "Nothing was good enough"}</p></section>`;
  return `<div class="page duo-col"><div class="col stick"><div class="hello"><h1>${greet()}</h1><p><span>${pulse(b)}</span></p></div>${more.asks()}${top}${yours(b)}${tip()}</div><div class="col"><h2 class="head">The Six<span class="pips">${[0, 1, 2, 3, 4, 5].map((i) => `<i class="${six[i] ? how(six[i]).tone : "none"}"></i>`).join("")}</span></h2>
    ${six.length < 6 ? `<p class="quiet note">${making ? "Being chosen now." : `${six.length ? `Only ${six.length} today. ` : ""}Nothing else was good enough.`}</p>` : ""}${six.length ? `<ul class="panel list">${six.map(({ p, c }) => line(p, c, mixed(six.map((x) => x.p)), true)).join("")}</ul>` : ""}${quick(b)}${more.today(b)}${week(b, r)}${law(b)}${phone()}</div></div>`;
}
// what the day is doing: playing now, or when it starts
const pulse = (b) => { const on = b.picks.filter((p) => stand(p).on).length, next = b.picks.filter((p) => stand(p).tone === "wait" && !stand(p).on && Date.parse(p.kickoff) > Date.now()).sort((x, y) => Date.parse(x.kickoff) - Date.parse(y.kickoff))[0], n = plural(b.picks.length, "match", "matches"); return on ? `<i class="live_"></i>${on} playing now` : next ? `${n}, next at ${esc(when(next))}` : n; };
// good morning, by name if there is one
const greet = () => { const h = new Date(Date.now() + 36e5).getUTCHours(), n = more.me(); return `Good ${h >= 5 && h < 12 ? "morning" : h >= 12 && h < 17 ? "afternoon" : "evening"}${n ? `,<br>${esc(n)}` : ""}`; };
// how long until it starts, when that is worth knowing
const until = (p) => { const m = Math.round((Date.parse(p.kickoff) - Date.now()) / 6e4); return m <= 0 || m > 720 ? "" : m < 60 ? `, in ${m} min` : `, in ${plural(Math.round(m / 60), "hour")}`; };
// a slip in one tap, from the odds
const quick = (b) => (b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 6e4) ? `<h2 class="head">Make me a slip at</h2><div class="quick six_" role="group" aria-label="Odds">${[2, 5, 10, 20, 50, 100].map((n) => `<button data-do="quick-slip" data-v="${n}">${n}</button>`).join("")}</div>` : "");
// The Six, day by day: a column a day, a dot a pick. The past is one tap away
function week(b, r) {
  const l = (r?.days || []).filter((d) => d.day < b.day).slice(0, 7).reverse().map((d) => { const by = new Map([...(d.picks || []), ...(d.more || [])].map((p) => [p.id, p])); return { d: d.day, x: (d.six || []).map((id) => by.get(id)?.result) }; }).filter((d) => d.x.length), all = l.flatMap((d) => d.x), n = (k) => all.filter((x) => x === k).length; if (l.length < 2 || !n("won")) return "";
  return `<h2 class="head">The Six lately<span class="quiet">${n("won")} landed, ${n("lost")} missed</span></h2><a class="panel week_" href="#/history" data-tab="nod" aria-label="See every past pick">${l.map((d) => `<span>${d.x.map((x) => `<i class="${{ won: "good", lost: "bad", void: "off" }[x] || "none"}"></i>`).join("")}<small>${esc(day(d.d).slice(0, 3))}</small></span>`).join("")}</a>`;
}
export const more = { today: () => "", climbs: () => [], asks: () => "", me: () => "" };                         // what people have on, your climbs, who asks you on theirs: filled in by app.js
// your own slips that are still in play, the nearest to its end first
function riding(b) {
  const l = slips.get().filter((s) => s.day <= b.day).slice(0, 20).map((s) => { const legs = legsOf(b, s); return { s, legs, t: slipStand(legs.map((x) => x.s)) }; }).filter((x) => !x.t.over && x.legs.some((z) => !z.s.over)).sort((x, y) => y.t.on - x.t.on).slice(0, 3);
  return l.length ? `<ul class="panel rows">${l.map(({ s, legs, t }) => { const done = legs.filter((x) => x.s.over && x.s.tone === "good").length, next = legs.filter((x) => !x.s.over && !x.s.on)[0]; return `<li><a class="row ride" href="${s.sid ? `#/s/${esc(s.sid)}` : "#/history"}"><span class="grow"><b class="${t.on ? t.tone : ""}">${t.on ? `${done} of ${legs.length} landed` : plural(legs.length, "match", "matches")}</b><small>${legs.some((x) => x.s.on && !x.s.over) ? "Playing now" : next ? `Next at ${when(next.p)}` : "Waiting for the result"}</small></span><span class="price ${t.on ? t.tone : ""}">${odds(s.odds)}</span>${stripOf(legs)}</a></li>`; }).join("")}</ul>` : "";
}
const yours = (b) => { const c = more.climbs(b), s = riding(b); return c.length || s ? `<h2 class="head">Yours</h2>${c.length ? `<div class="mounts">${c.join("")}</div>` : ""}${s}` : ""; };
// on the website only: where to get the app
const phone = () => (who.site ? `<section class="panel getbox"><img src="/icon.svg" alt="" width="48" height="48"><p><b>Nod on your phone</b><small>${phoneOS === "ios" ? "On your Home Screen, in one tap" : "Free, for Android"}</small></p><button class="mini" data-do="get">Get it</button></section>` : "");

/* ---------- Tailor: the odds, and which sport ---------- */
const T = { odds: 0, slip: null, shared: false, by: "", legs: 5, each: 1.5 };                      // nothing is chosen until you choose
const asked = () => (T.by === "legs" ? { legs: T.legs } : T.by === "each" ? { each: T.each } : {}), EACH = [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2];
const QUICK = [2, 3, 5, 10, 20, 50, 100, 500];
const made = (b) => (T.odds && sorts.any() ? blend(b.picks, sorts.get(), T.odds, Date.now(), asked()) : null), ready = (b) => { if (!T.slip) T.slip = made(b); };
export const slipKey = (s) => `${s.day}|${s.legs.map((l) => `${l.id}.${l.bet}`).sort().join()}`;
const same = (a, b) => slipKey(a) === slipKey(b);
const asSlip = (b) => ({ day: b.day, odds: T.slip.odds, legs: T.slip.legs.map(({ m, c }) => leg(m, c.bet)) });
export function slipHTML(b) {
  const s = T.slip; if (!s) return T.odds ? nothing("Which sport?", "Tap one or more, and Nod makes the slip.") : nothing("Say your odds", "Type any number in the globe, or tap one. Nod makes the slip.");
  if (!s.legs.length) return nothing(...(b.picks.some((p) => Date.parse(p.kickoff) > Date.now() + 5 * 60e3) ? none() : ["All played", "New matches at midnight"]));
  const kept = store.get("slips", []).some((x) => same(x, asSlip(b)));
  return `<h2 class="head">${T.shared ? "Shared with you" : s.far ? "The closest it gets" : plural(s.legs.length, "match", "matches")}<b><number-flow id="total" data-value="${s.odds}"></number-flow></b></h2>${T.shared ? "" : truth(b, s)}<ul class="panel list">${s.legs.map(({ m, c }) => line(m, { ...c, result: c.result ?? null }, mixed(s.legs.map((l) => l.m)))).join("")}</ul>
    <div class="acts three"><button class="btn" data-keep${kept ? " disabled" : ""}>${kept ? "Saved" : "Save"}</button><button class="btn quiet" data-do="send">${icon.send}Send</button><button class="btn quiet" data-do="share">${icon.share}Share</button></div>`;
}
// what the choice of matches means, said when it matters
function truth(b, s) {
  const n = s.legs.length, near = T.by === "each" && s.far ? cloth(only(b.picks, sorts.get()), Date.now(), asked()).length : 0;
  return T.by === "each" && s.far ? `<p class="quiet note">${near === 1 ? "Only 1 match has" : `Only ${near} matches have`} a pick near ${T.each.toFixed(2)} left today. Add a sport, or allow bigger odds each.</p>` : T.by === "legs" && s.far && n < T.legs ? `<p class="quiet note">Only ${plural(n, "match", "matches")} left to use. Add a sport for more.</p>` : n > 8 ? `<p class="quiet note">All ${n} have to land. More matches doesn't make the same odds safer.</p>` : "";
}
// a say in how it's cut. Closed until wanted: without it Nod decides
export function fineHTML() {
  const tabs = [["", "Nod decides"], ["legs", "How many"], ["each", "Odds each"]], now = T.by === "legs" ? plural(T.legs, "match", "matches") : T.by === "each" ? `${T.each.toFixed(2)} a match` : "Nod decides";
  return `<summary><b>Matches on it</b><span class="quiet">${now}</span></summary><div class="fine_"><div class="tabs three" role="group" aria-label="Who decides the matches">${tabs.map(([k, n]) => `<button data-do="fine" data-v="${k}" aria-pressed="${T.by === k}">${n}</button>`).join("")}</div>
    ${T.by === "legs" ? `<div class="many_"><span>Exactly</span><span class="count"><button data-do="fine-n" data-v="-1" aria-label="One match fewer"${T.legs <= 1 ? " disabled" : ""}>${icon.less}</button><output>${T.legs}</output><button data-do="fine-n" data-v="1" aria-label="One more match"${T.legs >= 30 ? " disabled" : ""}>${icon.plus}</button></span></div>`
    : T.by === "each" ? `<div class="quick">${EACH.map((n) => `<button data-do="fine-each" data-v="${n}" aria-pressed="${T.each === n}">${n.toFixed(2)}</button>`).join("")}</div>${T.odds ? `<p class="quiet">${T.odds} from ${T.each.toFixed(2)} a match is about ${plural(about(T.odds, T.each), "match", "matches")}.</p>` : ""}` : `<p class="quiet">The surest slip that comes to your odds, however many matches that takes.</p>`}</div>`;
}
export const quickHTML = () => QUICK.map((n) => `<button data-odds="${n}" aria-pressed="${T.odds === n}">${n}</button>`).join("");
function tailor(b) {
  ready(b);
  return `<div class="page duo-col"><div class="col stick"><div class="ask"><canvas data-orb="wait" aria-hidden="true"></canvas><label><span class="hide">The odds you want</span><input id="odds" inputmode="decimal" enterkeyhint="done" autocomplete="off" maxlength="7" placeholder="7.5" value="${T.shared ? odds(T.slip.odds) : T.odds || ""}"><span class="pen_">${icon.pen}Type any odds</span></label></div>
    <div class="quick" role="group" aria-label="Quick odds">${quickHTML()}</div>${kindHTML()}<details class="panel fold" id="fine" data-key="fine"${opened.has("fine") ? " open" : ""}>${fineHTML()}</details></div><div class="col" id="cut" aria-live="polite">${slipHTML(b)}</div></div>`;
}
export const tailorDoes = {
  odds(b, v) { const n = typeof v === "number" ? v : parseFloat(String(v).replace(/,/g, ".").replace(/[^\d.]/g, "")); if (!(n >= 1.3)) return false; T.odds = Math.min(n, 1e5); T.shared = false; T.slip = made(b); return true; },
  fine(b, by, d) { if (by === "legs" && d) T.legs = Math.min(30, Math.max(1, T.legs + d)); else if (by === "each" && d) T.each = d; T.by = by; T.shared = false; if (T.odds) T.slip = made(b); },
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
  const spot = (name) => `h-${name.replace(/\W/g, "")}`, block = (name, x, timed) => (x.length ? `<section id="${spot(name)}"${timed ? ` class="timed${many ? "" : " one_"}"` : ""}><h2 class="head">${name}</h2><ul class="panel list">${x.map(({ p }) => line(p, {}, many, true)).join("")}</ul></section>` : ""), chip = (k, n) => `<button data-sport="${k}" aria-pressed="${k === sport}">${icon[k]}<span>${n}</span></button>`;
  return `<div class="page">${have.length > 1 ? `<div class="sports" role="group" aria-label="Sport">${chip("all", "All")}${have.map((k) => chip(k, SPORTS[k])).join("")}</div>` : ""}
    ${b.picks.length > 8 ? `<label class="search">${icon.find}<span class="hide">Find a team</span><input id="seek" type="search" enterkeyhint="search" autocomplete="off" placeholder="Find in ${plural(b.picks.length, "match", "matches")}" value="${esc(seek)}"></label>` : ""}
    <div id="found">${found()}</div>${law(b)}</div>`;
  function found() { const pick = sport !== "all" && all.length > 1 || have.length === 1 && all.length > 1; return `${pick || q ? `<div class="tools">${pick ? `<select data-league aria-label="League"><option value="">Every league</option>${all.map((l) => `<option${l === league ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>` : `<span></span>`}<span class="quiet">${plural(d.length, "match", "matches")}</span></div>` : ""}
    ${[on.length, ...hours, done.length].filter(Boolean).length > 3 && !q ? `<div class="rail" role="group" aria-label="Jump to">${on.length ? `<button data-do="jump" data-v="h-Live"><i class="live_"></i>Live</button>` : ""}${hours.map((h) => { const n = when({ kickoff: h }); return `<button data-do="jump" data-v="${spot(n)}">${n}</button>`; }).join("")}${done.length ? `<button data-do="jump" data-v="h-Finished">Finished</button>` : ""}</div>` : ""}<div class="blocks">${block("Live", on)}${hours.map((h) => block(when({ kickoff: h }), next.filter((x) => x.p.kickoff.slice(0, 16) === h), true)).join("")}${block("Finished", done)}</div>${d.length ? "" : nothing("Nothing found", "Try another name")}`; }
}

/* ---------- History: your slips, and everything Nod ever said ---------- */
let tab = null, kind = "all"; const opened = new Set();
const KINDS = [["all", "Every pick"], ["six", "The Six"], ["fifty", "One Fifty"]];
const past = (d) => (kind === "six" ? [...d.picks, ...(d.more || [])].filter((p) => d.six.includes(p.id)) : kind === "fifty" ? (d.fifty ? d.fifty.legs.map((l) => ({ ...l, result: l.result ?? d.fifty.result })) : []) : d.picks);
const strip = (all) => `<span class="strip">${all.map((s) => `<i class="${s.tone}${s.on && !s.over ? " live" : ""}"></i>`).join("")}</span>`;
const fold = (key, head, body) => `<details class="panel fold${key[0] === "m" ? " mine_" : ""}" data-key="${esc(key)}"${opened.has(key) ? " open" : ""}><summary>${head}</summary>${body}</details>`;
const now = (b, l, d) => { const p = by(b).get(l.id); return p && p.kickoff.slice(0, 10) >= d ? p : { ...l, site_path: null, kickoff: l.kickoff || `${d}T00:00+01:00`, link: false }; };
export const legsOf = (b, s) => s.legs.map((l) => { const p = now(b, l, s.day), r = l.result || p.claims?.find((c) => c.bet === l.bet)?.result || null; return { p, l, r, s: stand(p, l.bet, r) }; });
export const stripOf = (legs) => strip(legs.map((x) => x.s));
// the matches on a slip in short: how each stands, the pick, who is playing
export const legRows = (legs, most = 3) => `<span class="legs_">${legs.slice(0, legs.length === most + 1 ? most + 1 : most).map(({ p, l, s }) => `<span class="${s.tone}${s.on && !s.over ? " on" : ""}">${crest(p, "h")}<b>${esc(brief(p, l.say))}</b><em>${esc(names(p).join(" v "))}</em><i>${s.over ? icon[s.tone] : ""}</i></span>`).join("")}${legs.length > most + 1 ? `<span><em>and ${legs.length - most} more</em></span>` : ""}</span>`;
export const linesOf = (legs) => `<ul class="list">${legs.map(({ p, l, r }) => line(p, { bet: l.bet, say: l.say, odds: l.odds, result: r }, mixed(legs.map((x) => x.p)))).join("")}</ul>`;
function mine(b) {
  const k = slips.get(); if (!k.length) return `${nothing("No slips yet", "Tap prices under Matches to build one, or say the odds under Build")}<a class="btn" href="#/card" style="max-width:16rem;margin:-3rem auto 0">Build a slip</a>`;
  const all = k.map((s) => { const legs = legsOf(b, s); return { s, legs, t: slipStand(legs.map((x) => x.s)) }; }), part = (name, l) => (l.length ? `<h2 class="head">${name}<span class="quiet">${l.length}</span></h2>${l.map(one).join("")}` : "");
  return form(all) + unsafe(k.length) + part("Playing", all.filter((x) => x.t.on && !x.t.over)) + part("Waiting", all.filter((x) => !x.t.on && !x.t.over)) + part("Finished", all.filter((x) => x.t.over));
  function one({ s, legs, t }) {
    const key = esc(slipKey(s));
    return fold(`m${slipKey(s)}`, `<span class="when">${t.on || t.over ? badge(t) : ""}<span class="grow"><b>${plural(legs.length, "match", "matches")}</b><small class="quiet">${esc(day(s.day))}${s.from ? `, from ${esc(s.from)}` : ""}</small></span></span><span class="price ${t.tone}">${odds(s.odds)}</span>${legRows(legs, 3)}`, `${linesOf(legs)}<div class="acts three"><button class="btn quiet" data-do="send" data-key="${key}">${icon.send}Send</button><button class="btn quiet" data-do="share" data-key="${key}">${icon.share}Share</button><button class="btn quiet" data-do="forget" data-key="${key}">Remove</button></div>`);
  }
}
// how your slips have been going: the last ones in a row, newest at the end, and the best of them
function form(all) {
  const done = all.filter((x) => x.t.over && x.t.tone !== "off"), won = done.filter((x) => x.t.tone === "good"), best = Math.max(0, ...won.map((x) => x.s.odds)); if (!done.length) return "";
  let run = 0; for (const x of done) { if (x.t.tone !== "good") break; run++; }
  return `<section class="panel form_"><p><b>${won.length}</b><span>of ${plural(done.length, "slip")} landed</span></p><span class="ticks">${done.slice(0, 24).reverse().map((x) => `<i class="${x.t.tone}"></i>`).join("")}</span>${best ? `<p class="quiet">Biggest ${odds(best)}${run > 1 ? `, and ${run} in a row now` : ""}</p>` : ""}</section>`;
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
