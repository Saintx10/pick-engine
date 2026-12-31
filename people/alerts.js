// WHAT IS WORTH AN ALERT: someone follows you, someone sends you a slip, your slip moves or ends, the day's picks are ready.
// Also how a slip gets its results, because that is the moment to say so.
import { names, brief } from "../public/js/names.js";
import { drain } from "./push.js";
import { watchman } from "./desk.js";
import { OLD } from "./group.js";

const DAY = 864e5, HOUR = 36e5, now = () => Date.now(), lagos = (t = now()) => new Date(t + HOUR), odds = (n) => (n >= 1000 ? Math.round(n).toLocaleString("en-NG") : n.toFixed(2));
export const KINDS = ["slips", "people", "fifty", "six", "news"];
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
export const ping = (env, user, say) => env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE s.user = ? AND ${wants}`).bind(JSON.stringify(say), now(), user, "people").run();
export const told = async (env, user, ref, ms) => !!(await env.DB.prepare("SELECT 1 x FROM notes WHERE user = ? AND ref = ? AND made > ?").bind(user, ref, now() - ms).first());

// how a slip stands, in a line or two. `climb`: it is a step of a climb.
export function news(slip, fresh, climb = false) {
  const n = slip.legs.length, by = (r) => slip.legs.filter((l) => l.result === r), won = by("won").length, left = slip.legs.filter((l) => !l.result).length, price = odds(slip.odds), what = climb ? "step" : "slip";
  if (slip.state === "won") return { title: climb ? "Step landed" : "Your slip landed", body: climb ? `${n === 1 ? slip.legs[0].say : `All ${won}`} at ${price}. The next step is ready.` : `${n === 1 ? slip.legs[0].say : by("void").length ? `${won} landed, ${n - won} called off` : `All ${n}`} at ${price}. Well picked.` };
  if (slip.state === "lost") { const bad = by("lost")[0]; return { title: climb ? "The climb is over" : "Your slip missed", body: `${bad.say} didn't land (${bad.home} v ${bad.away}${bad.final ? `, ${bad.final}` : ""}).${won ? ` ${won} of ${n} did.` : ""}` }; }
  if (slip.state === "void") return { title: `Your ${what} was called off`, body: "Nothing won, nothing lost." };
  const l = fresh.at(-1); return { title: `${won} of ${n} landed`, body: `${l.say} is ${l.result === "void" ? "called off" : "in"}. ${left} to go at ${price}.` };
}

const verdict = (legs) => { const res = legs.map((l) => l.result); return res.includes("lost") ? "lost" : res.some((x) => !x) ? "open" : res.includes("won") ? "won" : "void"; };
// results for slips whose matches are over, whoever asks first. The one who writes them down is the one who says so.
export async function settle(env, rows) {
  const t = now(), read = rows.map((r) => ({ r, legs: JSON.parse(r.legs) })), open = read.filter((x) => x.legs.some((l) => !l.result && t - Date.parse(l.kickoff) > 90 * 60e3));
  // a slip that came from a phone with every result already on it only needs its verdict
  const known = read.filter((x) => x.r.state === "open" && x.legs.every((l) => l.result)); if (known.length) { for (const { r, legs } of known) r.state = verdict(legs); await env.DB.batch(known.map(({ r }) => env.DB.prepare("UPDATE slips SET state = ? WHERE id = ? AND state = 'open'").bind(r.state, r.id))); }
  if (!open.length) return rows;
  const days = new Set(open.flatMap(({ legs }) => legs.filter((l) => !l.result && t - Date.parse(l.kickoff) > 90 * 60e3).map((l) => l.kickoff.slice(0, 10)))), files = Object.fromEntries(await Promise.all([...days].sort().slice(-6).map(async (d) => [d, await file(env, `claims/${d}.json`)]))), done = [];
  for (const { r, legs } of open) {
    const fresh = []; for (const l of legs) if (!l.result) {
      const f = files[l.kickoff.slice(0, 10)]?.[l.id], got = f?.claims?.[l.bet] || (t - Date.parse(l.kickoff) > 9 * DAY ? "void" : null); if (got) { l.result = got; if (f?.final) l.final = f.final; fresh.push(l); }
    }
    if (!fresh.length) continue; const was = r.state, old = r.legs; r.legs = JSON.stringify(legs);
    r.state = verdict(legs); done.push({ r, legs, fresh, was, old });
  }
  if (!done.length) return rows;
  const wrote = await env.DB.batch(done.map(({ r, old }) => env.DB.prepare("UPDATE slips SET legs = ?, state = ? WHERE id = ? AND legs = ?").bind(r.legs, r.state, r.id, old)));
  for (const [i, { r, legs, fresh, was }] of done.entries()) {
    if (!wrote[i].meta.changes || was !== "open" || t - Date.parse(legs.at(-1).kickoff) > 2 * DAY) continue; const s = { ...r, legs }, url = `/#/s/${r.id}`, ref = `slip-${r.id}`;
    if (r.user != null) {
      await tell(env, r.user, "slips", { ref, url, ...news(s, fresh) }); const u = r.state === "won" && r.proved && await env.DB.prepare("SELECT name FROM users WHERE id = ? AND hidden = 0").bind(r.user).first();
      if (u) await tellAll(env, r.user, { ref: `landed-${r.id}`, url, title: `${u.name}'s slip landed`, body: `${legs.length === 1 ? legs[0].say : `${legs.length} matches`} at ${odds(r.odds)}. Give them a nod.` });
    }
    const w = (await env.DB.prepare(`SELECT w.sub, w.label FROM watch w JOIN subs s ON s.id = w.sub WHERE w.slip = ? AND ${wants}`).bind(r.id, "slips").all()).results;
    if (w.length) await env.DB.batch(w.map((x) => env.DB.prepare("INSERT INTO outbox (sub, say, made) VALUES (?, ?, ?)").bind(x.sub, JSON.stringify({ tag: ref, url: x.label === "climb" ? "/#/climb" : url, ...news(s, fresh, x.label === "climb") }), now())));
  }
  return rows;
}

// the day's picks, once, at eight in the morning (or as soon as they are there): both in one alert for whoever wants both
export function morning(b) {
  const by = new Map(b.picks.map((p) => [p.id, p])), f = b.features?.fifty, six = (b.features?.six || []).length, line = (l) => { const p = by.get(l.id); return p ? `${brief(p, l.say)} (${names(p).join(" v ")})` : l.say; };
  const one = f?.legs?.length ? `${f.legs.map(line).join(" and ")} at ${odds(f.odds)}` : "", many = six ? (six === 6 ? "The Six" : `${six} for The Six`) : "";
  return { fifty: one && { title: "One Fifty is ready", body: `${one}.` }, six: many && { title: "The Six is ready", body: six === 6 ? "Six picks for today. Tap to see them." : `Only ${six} good enough today.` }, both: one && many ? { title: "Today's picks are ready", body: `One Fifty: ${one}. ${six === 6 ? "The Six is in too." : `The Six has ${six} today.`}` } : null };
}
// THE DAY'S RHYTHM: up to four moments, each once a day and never between ten at night and eight in the morning.
//   picks: they are ready   soon: the first of The Six is about to start   night: what is still to play, and what people saved   done: how The Six ended
const once = async (env, k, day) => !!(await env.DB.prepare("INSERT INTO marks (k, v) VALUES (?, ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE marks.v != excluded.v").bind(k, day).run()).meta.changes;
const F = "instr(s.prefs, 'fifty') > 0", S = "instr(s.prefs, 'six') > 0", N = "instr(s.prefs, 'news') > 0", put = (env, say, where) => env.DB.prepare(`INSERT INTO outbox (sub, say, made) SELECT s.id, ?, ? FROM subs s WHERE ${where}`).bind(JSON.stringify({ tag: "today", url: "/#/today", ...say }), now());
// how a finished day of The Six went, said as it is
export function ended(r, day) {
  const d = r?.days?.find((x) => x.day === day), by = new Map([...(d?.picks || []), ...(d?.more || [])].map((p) => [p.id, p])), res = (d?.six || []).map((id) => by.get(id)?.result); if (!res.length || res.some((x) => !x)) return null;
  const real = res.filter((x) => x !== "void").length, won = res.filter((x) => x === "won").length; if (!real) return null;
  return { won, real, title: won === real ? `The Six: all ${real} landed` : `The Six: ${won} of ${real} landed`, body: won === real ? "A clean sheet. See how each one went." : "All finished. See how each one went." };
}
export async function daily(env, t = now()) {
  const at = lagos(t), h = at.getUTCHours(), day = at.toISOString().slice(0, 10), was = lagos(t - DAY).toISOString().slice(0, 10); if (h < 8 || h >= 22) return; const m = Object.fromEntries((await env.DB.prepare("SELECT k, v FROM marks WHERE k IN ('daily', 'soon', 'night', 'done')").all()).results.map((x) => [x.k, x.v]));
  if (m.daily === day && m.soon === day && m.night === day && m.done === day) return;
  const b = await file(env, "board.json"), on = b?.day === day && b.features && (b.features.fifty || b.features.six?.length); let last = null; if (m.done !== day) last = await file(env, "results.json");
  if (on && m.daily !== day) {
    if (!await once(env, "daily", day)) return; const x = morning(b), y = (!m.done || m.done < was) && ended(last, was); if (y) { await once(env, "done", was); for (const k of ["both", "six"]) if (x[k]) x[k].body = `Yesterday ${y.won} of ${y.real} landed. ${x[k].body}`; }
    return void await env.DB.batch(x.both ? [put(env, x.both, `${F} AND ${S}`), put(env, x.fifty, `${F} AND NOT ${S}`), put(env, x.six, `${S} AND NOT ${F}`)] : x.fifty ? [put(env, x.fifty, F)] : [put(env, x.six, S)]);
  }
  // an hour or less before the first of The Six, unless the day's picks were only just announced
  const by = new Map((b?.picks || []).map((p) => [p.id, p])), six = on ? (b.features.six || []).map((l) => ({ l, p: by.get(l.id) })).filter((x) => x.p).sort((x, y) => Date.parse(x.p.kickoff) - Date.parse(y.p.kickoff)) : [], left = six[0] ? (Date.parse(six[0].p.kickoff) - t) / 6e4 : 0;
  if (m.soon !== day && left > 10 && left <= 60 && h >= 9 && await once(env, "soon", day)) return void await put(env, { title: `First of The Six at ${six[0].p.kickoff.slice(11, 16)}`, body: `${brief(six[0].p, six[0].l.say)} (${names(six[0].p).join(" v ")}). ${six.length > 1 ? "Last look before it starts." : ""}`.trim() }, S).run();
  // the evening: what is still to come tonight, and what people are on
  if (m.night !== day && h >= 18 && h < 21 && await once(env, "night", day)) {
    const play = (b?.day === day ? b.picks : []).filter((p) => Date.parse(p.kickoff) > t + 20 * 6e4).length, slips = (await env.DB.prepare("SELECT count(*) n, count(DISTINCT s.user) u FROM slips s JOIN users u ON u.id = s.user WHERE u.hidden = 0 AND s.day = ? AND s.proved = 1").bind(day).first()) || {};
    if (play >= 3) return void await put(env, { tag: "night", title: `${play} matches still to play tonight`, body: slips.u > 1 ? `${slips.u} people have saved slips today. See what they're on, or say your odds and get one.` : "Say your odds and Nod makes you a slip.", url: slips.u > 1 ? "/#/people" : "/#/tailor" }, N).run();
  }
  // how it ended: as soon as it is known, today's or last night's
  if (h >= 9) for (const d of [day, was]) if (!m.done || m.done < d) { const x = ended(last, d); if (x && await once(env, "done", d)) return void await put(env, { tag: "done", title: x.title, body: x.body, url: "/#/today" }, S).run(); }
}

// Cloudflare's alarm knocks every five minutes (alarm/index.js). Anyone may knock; results are read at most once a minute; what is waiting
// goes out every time.
// The answer can ask the alarm for one thing: `wake`, the owner wants prices and results read now.
export async function tick(env) {
  const t = now(), w = await env.DB.prepare("SELECT v FROM marks WHERE k = 'wake'").first(), wake = !!w && t - w.v < 5.4 * 6e4, go = await env.DB.prepare("INSERT INTO marks (k, v) VALUES ('tick', ?1) ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE CAST(marks.v AS INTEGER) < ?2").bind(String(t), t - (env.TRY ? 0 : 55e3)).run(); if (!go.meta.changes) return { busy: true, wake, sent: await drain(env) };
  await settle(env, (await env.DB.prepare("SELECT id, user, day, made, odds, legs, proved, state FROM slips WHERE state = 'open' ORDER BY made DESC LIMIT 300").all()).results); await daily(env); await watchman(env).catch((e) => console.error(e)); const sent = await drain(env);
  if (lagos(t).getUTCMinutes() < 5) await env.DB.batch(["DELETE FROM notes WHERE made < ?1", "DELETE FROM watch WHERE slip IN (SELECT id FROM slips WHERE state != 'open' AND made < ?1 + 1728000000)", "DELETE FROM slips WHERE user IS NULL AND made < ?1 - 2592000000", "DELETE FROM msgs WHERE made < ?1 - 12960000000", OLD, "DELETE FROM feels WHERE (k = 'm' AND msg NOT IN (SELECT id FROM msgs)) OR (k = 'l' AND msg NOT IN (SELECT id FROM lines)) OR ?1 < 0", "DELETE FROM olds WHERE made < ?1 - 2592000000", "DELETE FROM nods WHERE slip NOT IN (SELECT id FROM slips) AND made < ?1", "DELETE FROM problems WHERE last < ?1"].map((q) => env.DB.prepare(q).bind(t - 30 * DAY)));
  return { sent, wake };
}
