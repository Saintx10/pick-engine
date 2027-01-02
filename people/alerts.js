// WHAT IS WORTH AN ALERT: someone follows you, someone sends you a slip, your slip moves or ends, the day's picks are ready.
// Also how a slip gets its results, because that is the moment to say so.
import { names, brief } from "../public/js/names.js";
import { drain } from "./push.js";
import { watchman } from "./desk.js";
import { OLD } from "./group.js";
import * as Climbs from "./climbs.js";
import * as Calls from "./calls.js";
import { far, verdict } from "../public/js/ladder.js";
import { judge, pull } from "../public/js/live.js";
import { lines } from "../public/js/words.js";
import { tidy } from "./chat.js";
import { cheer, self } from "./nod.js";
import { did } from "./helpers.js";

const DAY = 864e5, HOUR = 36e5, now = () => Date.now(), lagos = (t = now()) => new Date(t + HOUR), odds = (n) => (n >= 1000 ? Math.round(n).toLocaleString("en-NG") : n.toFixed(2));
export const KINDS = ["slips", "people", "fifty", "six", "live", "news"];
export const file = async (env, name) => { try { const r = await env.SITE.fetch(`https://nod/${name}`); if (r.ok) return await r.json(); } catch { /* then the copy that came with the app */ } try { const r = await env.ASSETS.fetch(`https://nod/${name}`); return r.ok ? await r.json() : null; } catch { return null; } };

const wants = "instr(',' || s.prefs || ',', ',' || ? || ',') > 0";
// tell someone with a profile: a line in the app, and an alert on every phone of theirs that wants this kind
export async function tell(env, user, kind, { ref, title, body, url }) {
  const say = JSON.stringify({ title, body, url, tag: ref });
  await env.DB.batch([env.DB.prepare("INSERT INTO notes (user, ref, title, body, url, made) VALUES (?, ?, ?, ?, ?, ?)").bind(user, ref, title, body, url, now()), env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE s.user = ? AND ${wants}`).bind(say, now(), user, kind)]);
}
// the same to everybody who follows somebody
export async function tellAll(env, who, { ref, title, body, url }) {
  const say = JSON.stringify({ title, body, url, tag: ref });
  await env.DB.batch([env.DB.prepare("INSERT INTO notes (user, ref, title, body, url, made) SELECT a, ?, ?, ?, ?, ? FROM follows WHERE b = ?").bind(ref, title, body, url, now(), who), env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM follows f JOIN subs s ON s.user = f.a WHERE f.b = ? AND ${wants}`).bind(say, now(), who, "people")]);
}
// only an alert on their phones: a message is already waiting in the app
export const ping = (env, user, say, from = 0) => env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE s.user = ? AND ${wants} AND NOT EXISTS (SELECT 1 FROM ways w WHERE w.user = s.user AND w.chat = ? AND w.mute > ?)`).bind(JSON.stringify(say), now(), user, "people", `u${from}`, now()).run();
export const told = async (env, user, ref, ms) => !!(await env.DB.prepare("SELECT 1 x FROM notes WHERE user = ? AND ref = ? AND made > ?").bind(user, ref, now() - ms).first());

// how a slip stands, in a line or two. `climb`: it is a step of a climb.
export function news(slip, fresh, climb = false) {
  const n = slip.legs.length, by = (r) => slip.legs.filter((l) => l.result === r), won = by("won").length, left = slip.legs.filter((l) => !l.result).length, price = odds(slip.odds), what = climb ? "step" : "slip";
  if (slip.state === "won") return { title: climb ? "Step landed" : "Your slip landed", body: climb ? `${n === 1 ? slip.legs[0].say : `All ${won}`} at ${price}. The next step is ready.` : `${n === 1 ? slip.legs[0].say : by("void").length ? `${won} landed, ${n - won} called off` : `All ${n}`} at ${price}. Well picked.` };
  if (slip.state === "lost") { const bad = by("lost")[0]; return { title: climb ? "The climb is over" : "Your slip missed", body: `${bad.say} didn't land (${bad.home} v ${bad.away}${bad.final ? `, ${bad.final}` : ""}).${won ? ` ${won} of ${n} did.` : ""}` }; }
  if (slip.state === "void") return { title: `Your ${what} was called off`, body: "Nothing won, nothing lost." };
  const l = fresh.at(-1); return { title: `${won} of ${n} landed`, body: `${l.say} is ${l.result === "void" ? "called off" : "in"}. ${left} to go at ${price}.` };
}

// A match that has just ended is read straight from the public score page, so that nobody waits for the robot's next round. Only what the score itself decides:
// corners, cards and shots are still being counted then, and a tennis page is too heavy to read this often. Those wait for the robot, as does everything it can't be sure of.
const SURE = (sport, bet) => (sport === "football" ? !/corners|cards|shots|sot|fouls|first_/.test(bet) : true) && !/^([xpb]\d+|s)$/.test(bet);
export async function justOver(env, legs) {
  const t = now(), late = legs.filter((l) => !l.result && l.sport !== "tennis" && t - Date.parse(l.kickoff) > (l.sport === "football" ? 105 : 125) * 6e4 && t - Date.parse(l.kickoff) < 5 * HOUR); if (!late.length) return {};
  const b = await file(env, "board.json"), by = new Map((b?.picks || []).map((p) => [p.id, p])), ask = [...new Map(late.map((l) => [l.id, by.get(l.id)])).values()].filter((p) => p && !p.final), roads = [...new Set(ask.map((p) => p.slug))].slice(0, 6), f = await pull(ask.filter((p) => roads.includes(p.slug)), () => false), out = {};
  for (const l of late) { const x = f[l.id]; if (x?.state !== "post" || x.off || !SURE(l.sport, l.bet)) continue; const j = judge(l.bet, x); if (j.done && j.good != null) (out[l.id] ||= { final: x.goals.join("-"), claims: {} }).claims[l.bet] = j.good ? "won" : "lost"; }
  return out;
}

// results for slips whose matches are over, whoever asks first. The one who writes them down is the one who says so.
export async function settle(env, rows, quick = null) {
  const t = now(), read = rows.map((r) => ({ r, legs: JSON.parse(r.legs) })), open = read.filter((x) => x.legs.some((l) => !l.result && t - Date.parse(l.kickoff) > 90 * 60e3));
  // a slip that came from a phone with every result already on it only needs its verdict
  const known = read.filter((x) => x.r.state === "open" && x.legs.every((l) => l.result)); if (known.length) { for (const { r, legs } of known) r.state = verdict(legs); await env.DB.batch(known.map(({ r }) => env.DB.prepare("UPDATE slips SET state = ? WHERE id = ? AND state = 'open'").bind(r.state, r.id))); }
  if (!open.length) return rows;
  const days = new Set(open.flatMap(({ legs }) => legs.filter((l) => !l.result && t - Date.parse(l.kickoff) > 90 * 60e3).map((l) => l.kickoff.slice(0, 10)))), files = Object.fromEntries(await Promise.all([...days].sort().slice(-6).map(async (d) => [d, await file(env, `claims/${d}.json`)]))), done = [];
  for (const { r, legs } of open) {
    const fresh = []; for (const l of legs) if (!l.result) {
      const f = files[l.kickoff.slice(0, 10)]?.[l.id] || quick?.[l.id], got = f?.claims?.[l.bet] || quick?.[l.id]?.claims[l.bet] || (t - Date.parse(l.kickoff) > 9 * DAY ? "void" : null); if (got) { l.result = got; if (f?.final) l.final = f.final; if (f?.ht) l.ht = f.ht; fresh.push(l); }
    }
    if (!fresh.length) continue; const was = r.state, old = r.legs; r.legs = JSON.stringify(legs);
    r.state = verdict(legs); done.push({ r, legs, fresh, was, old });
  }
  if (!done.length) return rows;
  const wrote = await env.DB.batch(done.map(({ r, old }) => env.DB.prepare("UPDATE slips SET legs = ?, state = ? WHERE id = ? AND legs = ?").bind(r.legs, r.state, r.id, old)));
  const won = new Map(); for (const [i, { r, legs, fresh, was }] of done.entries()) {
    if (!wrote[i].meta.changes || was !== "open" || t - Date.parse(legs.at(-1).kickoff) > 2 * DAY) continue; const s = { ...r, legs }, url = `/#/s/${r.id}`, ref = `slip-${r.id}`;
    if (r.user != null) {
      await tell(env, r.user, "slips", { ref, url, ...news(s, fresh) }); const u = r.state === "won" && r.proved && await env.DB.prepare("SELECT name FROM users WHERE id = ? AND hidden = 0").bind(r.user).first();
      if (r.state === "won" && r.proved) won.set(r.user, [...(won.get(r.user) || []), { id: r.id, odds: r.odds, legs }]);
      if (u) await tellAll(env, r.user, { ref: `landed-${r.id}`, url, title: `${u.name}'s slip landed`, body: `${legs.length === 1 ? legs[0].say : `${legs.length} matches`} at ${odds(r.odds)}. Give them a nod.` });
    }
    const w = (await env.DB.prepare(`SELECT w.sub, w.label FROM watch w JOIN subs s ON s.id = w.sub WHERE w.slip = ? AND ${wants}`).bind(r.id, "slips").all()).results;
    if (w.length) await env.DB.batch(w.map((x) => env.DB.prepare("INSERT INTO outbox (sub, say, made) VALUES (?, ?, ?)").bind(x.sub, JSON.stringify({ tag: ref, url: x.label === "climb" ? "/#/climb" : url, ...news(s, fresh, x.label === "climb") }), now())));
  }
  if (won.size) { const n = await cheer(env.DB, won).catch((e) => (console.error(e), 0)); for (let i = 0; i < n; i++) await did(env.DB, "postman", "Congratulated somebody on a win").catch(() => {}); }
  return rows;
}

// the day's picks, once, at eight in the morning (or as soon as they are there): both in one alert for whoever wants both
export function morning(b) {
  const by = new Map(b.picks.map((p) => [p.id, p])), f = b.features?.fifty, six = (b.features?.six || []).length, line = (l) => { const p = by.get(l.id); return p ? `${brief(p, l.say)} (${names(p).join(" v ")})` : l.say; };
  const one = f?.legs?.length ? `${f.legs.map(line).join(" and ")} at ${odds(f.odds)}` : "", many = six ? (six === 6 ? "The Six" : `${six} for The Six`) : "";
  return { fifty: one && { title: "One Fifty is ready", body: `${one}.` }, six: many && { title: "The Six is ready", body: six === 6 ? "Six picks for today. Tap to see them." : `Only ${six} good enough today.` }, both: one && many ? { title: "Today's picks are ready", body: `One Fifty: ${one}. ${six === 6 ? "The Six is in too." : `The Six has ${six} today.`}` } : null };
}
// THE DAY'S RHYTHM: up to nine moments, each once a day, never two within fifty minutes and never between ten at night and eight in the morning.
//   daily: the picks are ready   look: somebody's slip   call: five scores to call   idea: something to do   soon: the first of The Six is about to start   crowd: what several people are on
//   night: what is still to play   done: how The Six ended   mine: a word for one person only (a step that waits, messages not read, days away)
const once = async (env, k, day) => !!(await env.DB.prepare("INSERT INTO marks (k, v) VALUES (?, ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE marks.v != excluded.v").bind(k, day).run()).meta.changes;
const F = "instr(s.prefs, 'fifty') > 0", S = "instr(s.prefs, 'six') > 0", N = "instr(s.prefs, 'news') > 0", putting = (env, say, where) => env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE ${where}`).bind(JSON.stringify({ tag: "today", url: "/#/today", ...say }), now());
export const noted = (env, id, x, phones, at = now(), kind = "day") => env.DB.prepare("INSERT INTO told (id, title, body, kind, at, phones) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET phones = phones + excluded.phones").bind(id, x.title, x.body, kind, at, phones);
// how a finished day of The Six went, said as it is
export function ended(r, day) {
  const d = r?.days?.find((x) => x.day === day), by = new Map([...(d?.picks || []), ...(d?.more || [])].map((p) => [p.id, p])), res = (d?.six || []).map((id) => by.get(id)?.result); if (!res.length || res.some((x) => !x)) return null;
  const real = res.filter((x) => x !== "void").length, won = res.filter((x) => x === "won").length; if (!real) return null;
  return { won, real, title: won === real ? `The Six: all ${real} landed` : `The Six: ${won} of ${real} landed`, body: won === real ? "A clean sheet. See how each one went." : "All finished. See how each one went." };
}
const IDEAS = [
  (b) => ({ title: "Got odds in mind?", body: `Type any number. Nod makes the slip from ${b.picks.length} matches.`, url: "/#/tailor" }),
  () => ({ title: "Climb with a friend", body: "One stake, step by step, and you both watch every step land.", url: "/#/climb" }),
  (b, u) => (u > 2 ? { title: "Say hello to someone", body: `${u} people saved a slip this week. Ask one what they like today.`, url: "/#/best" } : null),
  (b) => { const by = Object.entries(b.picks.reduce((o, p) => { o[p.sport] = (o[p.sport] || 0) + 1; return o; }, {})).filter(([k]) => k !== "football"); return by.length ? { title: "Not only football", body: `${by.slice(0, 3).map(([k, n]) => `${n} ${{ gridiron: "NFL and college" }[k] || k}`).join(", ")} picks on the card today.`, url: "/#/card" } : null; },
  (b, u) => (u > 2 ? { title: "Who picks best?", body: "Ratings move with every slip that ends. See who is on top now.", url: "/#/best" } : null),
];
const by2 = (b, l) => l.map((x) => ({ l: x, p: b.picks.find((p) => p.id === x.id) })).filter((x) => x.p).sort((x, y) => Date.parse(x.p.kickoff) - Date.parse(y.p.kickoff)), many = (n, a, z = `${a}s`) => `${n} ${n === 1 ? a : z}`;
const SHOWN = "FROM slips s JOIN users u ON u.id = s.user WHERE u.hidden = 0 AND s.gone = 0 AND s.proved = 1";
// EVERY MORNING NOD WRITES TO EVERYBODY: what is up today, and how yesterday went. One message a day; yesterday's goes if nobody opened it, and none stays longer than a week.
export async function letter(env, t = now()) {
  const at = lagos(t), day = at.toISOString().slice(0, 10), h = at.getUTCHours(); if (h < 8 || h >= 13 || (await env.DB.prepare("SELECT v FROM marks WHERE k = 'letter'").first())?.v === day) return 0;
  const b = await file(env, "board.json"); if (b?.day !== day || !b.features || !(b.features.fifty || b.features.six?.length) || b.before?.fifty || b.before?.six?.length || !await once(env, "letter", day)) return 0;
  const was = ended(await file(env, "results.json"), lagos(t - DAY).toISOString().slice(0, 10)), six = by2(b, b.features.six || []), f = b.features.fifty && by2(b, b.features.fifty.legs), left = b.picks.filter((p) => Date.parse(p.kickoff) > t).length, n = Math.floor(t / DAY), L = lines("day"), me = await self(env.DB);
  const hi = ["Morning, {name}.", "Hey {name}.", "{name}, good morning.", "Up already, {name}?", "New day, {name}."][n % 5], text = [`${hi} Today's picks are in: ${many(left, "match", "matches")} to choose from.`, f?.length ? `One Fifty: ${f.map((x) => `${brief(x.p, x.l.say)} (${names(x.p).join(" v ")})`).join(" and ")} at ${odds(b.features.fifty.odds)}.` : "", six.length && Date.parse(six[0].p.kickoff) > t ? `The Six starts at ${six[0].p.kickoff.slice(11, 16)}.` : "", was ? `Yesterday ${was.won} of ${was.real} landed.` : "", L[(n * 37) % L.length]].filter(Boolean).join("\n\n");
  await env.DB.batch([env.DB.prepare("DELETE FROM msgs WHERE a = ?1 AND extra LIKE '%\"day\":1%' AND (seen = 0 OR made < ?2)").bind(me, t - 7 * DAY),
    env.DB.prepare("INSERT INTO msgs (a, b, text, made, extra) SELECT ?1, u.id, replace(?2, '{name}', u.name), ?3, ?4 FROM users u WHERE u.id != ?1 AND NOT EXISTS (SELECT 1 FROM ways w WHERE w.user = u.id AND w.chat = ?5 AND w.mute > ?3)").bind(me, text, t, JSON.stringify({ day: 1, go: [["See today's picks", "#/today"], ["Make a slip", "#/tailor"]] }), `u${me}`),
    env.DB.prepare("INSERT INTO stirs (chat, v) SELECT 'd' || min(u.id, CAST(?1 AS INTEGER)) || '-' || max(u.id, CAST(?1 AS INTEGER)), 1 FROM users u WHERE u.id != ?1 ON CONFLICT (chat) DO UPDATE SET v = v + 1").bind(me)]); return 1;
}
export async function daily(env, t = now()) {
  const at = lagos(t), h = at.getUTCHours(), day = at.toISOString().slice(0, 10), was = lagos(t - DAY).toISOString().slice(0, 10); if (h < 8 || h >= 22) return; const m = Object.fromEntries((await env.DB.prepare("SELECT k, v FROM marks WHERE k IN ('daily', 'look', 'call', 'idea', 'soon', 'crowd', 'night', 'done', 'mine', 'spoke')").all()).results.map((x) => [x.k, x.v]));
  if (h >= 12 && h < 21 && m.mine !== day && await once(env, "mine", day)) await yours(env, t);
  if (["daily", "look", "call", "idea", "soon", "crowd", "night", "done"].every((k) => m[k] === day) || t - (+m.spoke || 0) < 50 * 6e4) return;
  const b = await file(env, "board.json"), here = b?.day === day, on = here && b.features && (b.features.fifty || b.features.six?.length) && !(b.before?.fifty || b.before?.six?.length); let last = null; if (m.done !== day) last = await file(env, "results.json");
  // each is written down with how many phones it went to; a tap on it is counted (sw.js, "POST tap"): the owner sees which words bring people back
  const put = (_, x, where) => [x, where], say = async (...l) => { const id = `${l[0][0].tag || "picks"}-${day}`, r = await env.DB.batch(l.map(([x, w]) => putting(env, { ...x, i: id }, w))); await env.DB.batch([noted(env, id, l[0][0], r.reduce((a, x) => a + (x?.meta?.changes || 0), 0), t), env.DB.prepare("INSERT INTO marks (k, v) VALUES ('spoke', ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v").bind(String(t))]); };
  if (on && m.daily !== day) {
    if (!await once(env, "daily", day)) return; const x = morning(b), y = (!m.done || m.done < was) && ended(last, was); if (y) { await once(env, "done", was); for (const k of ["both", "six"]) if (x[k]) x[k].body = `Yesterday ${y.won} of ${y.real} landed. ${x[k].body}`; }
    return say(...(x.both ? [put(env, x.both, `${F} AND ${S}`), put(env, x.fifty, `${F} AND NOT ${S}`), put(env, x.six, `${S} AND NOT ${F}`)] : x.fifty ? [put(env, x.fifty, F)] : [put(env, x.six, S)]));
  }
  // an hour or less before the first of The Six
  const six = on ? by2(b, b.features.six || []) : [], left = six[0] ? (Date.parse(six[0].p.kickoff) - t) / 6e4 : 0;
  if (m.soon !== day && left > 10 && left <= 60 && h >= 9 && await once(env, "soon", day)) return say(put(env, { title: `First of The Six at ${six[0].p.kickoff.slice(11, 16)}`, body: `${brief(six[0].p, six[0].l.say)} (${names(six[0].p).join(" v ")}). ${six.length > 1 ? "Last look before it starts." : ""}`.trim() }, S));
  // how it ended: as soon as it is known, today's or last night's
  if (h >= 9) for (const d of [day, was]) if (!m.done || m.done < d) { const x = ended(last, d); if (x && await once(env, "done", d)) return say(put(env, { tag: "done", title: x.title, body: x.body, url: "/#/today" }, S)); }
  // somebody's slip that hasn't started: the one with the most nods, then the best rated price
  if (m.look !== day && h >= 10 && h < 13) {
    const l = (await env.DB.prepare(`SELECT s.id, s.odds, s.legs, s.user, u.name, (SELECT count(*) FROM nods n WHERE n.slip = s.id) n ${SHOWN} AND s.state = 'open' AND s.made > ? ORDER BY n DESC, s.made DESC LIMIT 30`).bind(t - DAY).all()).results.find((s) => JSON.parse(s.legs).every((x) => Date.parse(x.kickoff) > t + 30 * 6e4));
    if (l && await once(env, "look", day)) { const n = JSON.parse(l.legs); return say(put(env, { tag: "look", title: `Look at what ${l.name} is on`, body: `${n.length === 1 ? n[0].say : many(n.length, "match", "matches")} at ${odds(l.odds)}. Not started yet.`, url: `/#/s/${l.id}` }, `${N} AND coalesce(s.user, 0) != ${+l.user}`)); }
  }
  // five scores to call: before the first of them begins
  if (m.call !== day && h >= 11 && h < 19 && here) {
    const g = (await Calls.five(env, day)).filter((x) => Date.parse(x.ko) > t + 25 * 6e4); if (g.length >= 2 && await once(env, "call", day)) return say(put(env, { tag: "call", title: "You against Nod", body: `Call the score of ${g[0].home} v ${g[0].away} and ${many(g.length - 1, "more", "more")}. Nod has called them too.`, url: "/#/calls" }, N));
  }
  // something to do, another one each day; every third day whoever has no profile is asked to make one instead
  if (m.idea !== day && h >= 13 && h < 16 && here && b.picks.length) {
    const n = Math.floor(t / DAY), u = (await env.DB.prepare(`SELECT count(DISTINCT s.user) n ${SHOWN} AND s.made > ?`).bind(t - 7 * DAY).first()).n, x = IDEAS.map((_, i) => IDEAS[(n + i) % IDEAS.length](b, u)).find(Boolean);
    if (x && await once(env, "idea", day)) return n % 3 ? say(put(env, { tag: "idea", ...x }, N)) : say(put(env, { tag: "idea", ...x }, `${N} AND s.user IS NOT NULL`), put(env, { tag: "idea", title: "Put your name on it", body: "A profile keeps your slips safe, gets you a rating, and lets you climb with friends. No email needed.", url: "/#/you" }, `${N} AND s.user IS NULL`));
  }
  // one match that several people are on, or else the next of The Six
  if (m.crowd !== day && h >= 16 && h < 18) {
    const c = new Map(); for (const s of (await env.DB.prepare(`SELECT s.user, s.legs ${SHOWN} AND s.day = ?`).bind(day).all()).results) for (const l of JSON.parse(s.legs)) if (Date.parse(l.kickoff) > t + 20 * 6e4) { const k = `${l.id}/${l.bet}`, x = c.get(k) || { l, who: new Set() }; x.who.add(s.user); c.set(k, x); }
    const top = [...c.entries()].filter(([, x]) => x.who.size > 1).sort((x, y) => y[1].who.size - x[1].who.size)[0], next = six.find((x) => Date.parse(x.p.kickoff) > t + 20 * 6e4);
    if ((top || next) && await once(env, "crowd", day)) return top ? say(put(env, { tag: "crowd", title: `${top[1].who.size} people are on this one`, body: `${top[1].l.say} (${top[1].l.home} v ${top[1].l.away}), ${top[1].l.kickoff.slice(11, 16)}.`, url: `/#/match/${top[0]}` }, N)) : say(put(env, { tag: "crowd", title: `Coming up at ${next.p.kickoff.slice(11, 16)}`, body: `${brief(next.p, next.l.say)} (${names(next.p).join(" v ")}).`, url: `/#/match/${next.l.id}/${next.l.bet}` }, N));
  }
  // the evening: what is still to come tonight, and what people are on
  if (m.night !== day && h >= 18 && h < 21) {
    const play = (here ? b.picks : []).filter((p) => Date.parse(p.kickoff) > t + 20 * 6e4).length, slips = (await env.DB.prepare(`SELECT count(DISTINCT s.user) u ${SHOWN} AND s.day = ?`).bind(day).first()) || {};
    if (await once(env, "night", day) && play >= 3) return say(put(env, { tag: "night", title: `${play} matches still to play tonight`, body: slips.u > 1 ? `${slips.u} people have saved slips today. See what they're on, or say your odds and get one.` : "Say your odds and Nod makes you a slip.", url: slips.u > 1 ? "/#/people" : "/#/tailor" }, N));
  }
}
// one word a day at most for one person: an invite not answered, a step that waits, messages not read, or a few days away. Only phones that take word from Nod.
async function yours(env, t) {
  const l = (await env.DB.prepare(`SELECT DISTINCT u.id, u.name, u.state, (SELECT max(seen) FROM sessions x WHERE x.user = u.id) seen, (SELECT count(*) FROM msgs m WHERE m.b = u.id AND m.seen = 0 AND m.made < ?1 - 7200000) mail FROM users u JOIN subs s ON s.user = u.id WHERE ${N} LIMIT 2000`).bind(t).all()).results; if (!l.length) return;
  const on = new Map(); for (const r of (await env.DB.prepare("SELECT m.user, m.state, c.id, c.lead, c.data, u.name FROM mates m JOIN climbs c ON c.id = m.climb JOIN users u ON u.id = c.lead WHERE m.shut = 0 AND m.state IN ('in', 'asked')").all()).results) { const d = JSON.parse(r.data); if (!d.end && far(d).state === "next") (on.get(r.user) || on.set(r.user, []).get(r.user)).push({ ...r, d, step: far(d).won + 1 }); }
  const out = [], said = []; for (const u of l) {
    const c = on.get(u.id) || [], asked = c.find((x) => x.state === "asked"), next = c.find((x) => x.state === "in" && x.lead === u.id && x.step > 1); let own = 0; try { own = JSON.parse(u.state)?.climbs?.list?.map((x) => (x.end ? null : far(x))).find((x) => x?.state === "next" && x.won)?.won || 0; } catch { /* none */ }
    const away = Math.floor((t - (u.seen || t)) / DAY), x = asked ? { title: `${asked.name} is waiting for you`, body: "They want to climb with you. Yes or no?", url: `/#/climb/${asked.id}` } : next ? { title: `Step ${next.step} is waiting`, body: "The last one landed. Pick the next one, and everybody on it sees it.", url: `/#/climb/${next.id}` } : own ? { title: `Step ${own + 1} is waiting`, body: "The last one landed. Your next slip is ready.", url: "/#/climb" } : u.mail ? { title: `${many(u.mail, "message")} waiting`, body: "Somebody wrote to you on Nod.", url: "/#/chats" } : away >= 2 && away % 2 === 0 ? { title: `Still here, ${u.name}?`, body: "New picks came in while you were away. Have a look at today's.", url: "/#/today" } : null;
    if (x) said.push(x); if (x) out.push(env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE s.user = ? AND ${N}`).bind(JSON.stringify({ tag: "mine", i: `mine-${lagos(t).toISOString().slice(0, 10)}`, ...x }), t, u.id));
  }
  for (let i = 0; i < out.length; i += 50) await env.DB.batch(out.slice(i, i + 50)); if (out.length) await noted(env, `mine-${lagos(t).toISOString().slice(0, 10)}`, { title: "A word for one person", body: `Such as: ${said[0].title}` }, out.length, t).run();
}

// Cloudflare's alarm knocks every two minutes (alarm/index.js). Anyone may knock; results are read at most once a minute; what is waiting
// goes out every time.
// The answer can ask the alarm for one thing: `wake`, the owner wants prices and results read now.
export async function tick(env) {
  const t = now(), w = await env.DB.prepare("SELECT v FROM marks WHERE k = 'wake'").first(), wake = !!w && t - w.v < 2.3 * 6e4, go = await env.DB.prepare("INSERT INTO marks (k, v) VALUES ('tick', ?1) ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE CAST(marks.v AS INTEGER) < ?2").bind(String(t), t - (env.TRY ? 0 : 55e3)).run(); if (!go.meta.changes) return { busy: true, wake, sent: await drain(env) };
  const open = (await env.DB.prepare("SELECT id, user, day, made, odds, legs, proved, state FROM slips WHERE state = 'open' ORDER BY made DESC LIMIT 300").all()).results, quick = await justOver(env, open.flatMap((r) => JSON.parse(r.legs))).catch((e) => (console.error(e), null)); await settle(env, open, quick); await letter(env).catch((e) => console.error(e)); await tidy(env.DB).catch((e) => console.error(e)); await Climbs.settleClimbs(env, await Climbs.open(env.DB)).catch((e) => console.error(e)); await Calls.settleCalls(env).catch((e) => console.error(e)); await daily(env); await watchman(env).catch((e) => console.error(e)); const sent = await drain(env);
  if (lagos(t).getUTCMinutes() < 5) await env.DB.batch(["DELETE FROM notes WHERE made < ?1", "DELETE FROM watch WHERE slip IN (SELECT id FROM slips WHERE state != 'open' AND made < ?1 + 1728000000)", "DELETE FROM slips WHERE user IS NULL AND made < ?1 - 2592000000", "DELETE FROM msgs WHERE made < ?1 - 12960000000", OLD, ...Climbs.OLD, ...Calls.OLD, "DELETE FROM told WHERE at < ?1 - 2592000000", "DELETE FROM feels WHERE (k = 'm' AND msg NOT IN (SELECT id FROM msgs)) OR (k = 'l' AND msg NOT IN (SELECT id FROM lines)) OR ?1 < 0", "DELETE FROM olds WHERE made < ?1 - 2592000000", "DELETE FROM nods WHERE slip NOT IN (SELECT id FROM slips) AND made < ?1", "DELETE FROM problems WHERE last < ?1"].map((q) => env.DB.prepare(q).bind(t - 30 * DAY)));
  return { sent, wake };
}
