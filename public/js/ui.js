// Small pieces every screen is made of.
import { judge } from "./live.js";
import { icon } from "./icons.js";
import { names, brief } from "./names.js";
export { icon, names, brief };

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const time = (iso) => iso.slice(11, 16);                                    // every time is Lagos time, as written by the brain
export const odds = (n) => (n ? (n >= 1000 ? Math.round(n).toLocaleString("en-NG") : n.toFixed(2)) : "");
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const day = (d) => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

export const SPORTS = { football: "Football", basketball: "Basketball", hockey: "Hockey", gridiron: "NFL & College", tennis: "Tennis", rugby: "Rugby" };
// is the screen light just now? (js/look.js decides)
export const lit = () => document.documentElement.dataset.mode === "light";
// a club's badge (a flag in tennis). Where there is none, its first letters.
export const crest = (p, k, cls = "") => { const u = lit() ? p[`logo_${k}`]?.replace("500-dark", "500") : p[`logo_${k}`], n = names(p)[k === "h" ? 0 : 1] || "?"; return u ? `<img class="crest ${cls}" src="${esc(u)}" alt="" width="40" height="40" loading="lazy" decoding="async" data-initial="${esc(n.slice(0, 1))}">` : `<i class="crest none ${cls}">${esc(n.slice(0, 1))}</i>`; };
let today = ""; export const setDay = (d) => { today = d; };
// the day's name in front of a time that isn't today's: "Wed 04:00"
export const when = (p) => `${night(p) ? `${day(p.kickoff.slice(0, 10)).slice(0, 3)} ` : ""}${time(p.kickoff)}`;
export const night = (p) => !!today && p.kickoff.slice(0, 10) > today;      // after midnight: tonight, by the board's day

// HOW A PICK STANDS. The only place colours come from.
//   play: on now, nothing decided (yellow)   good: landed   bad: missed   off: called off   wait: not started, or can't be said yet
export let live = {};
export const setLive = (x) => { live = x; };
export function stand(p, bet = p.bet, result = p.result, now = Date.now()) {
  const f = live[p.id], score = f && f.state !== "pre" && !f.off ? f.goals.join("-") : p.final || "";
  if (result === "void" || f?.off) return { tone: "off", word: "Void", over: true, score };
  if (result === "won" || result === "lost") return { tone: result === "won" ? "good" : "bad", word: result === "won" ? "Landed" : "Missed", over: true, score };
  if (now < Date.parse(p.kickoff) && f?.state !== "in") return { tone: "wait", word: time(p.kickoff), over: false, score: "" };
  if (!f || f.state === "pre") { const on = now - Date.parse(p.kickoff) < (p.sport && p.sport !== "football" ? 210 : 130) * 60e3; return { tone: on ? "play" : "wait", word: on ? "Live" : "Marking", over: false, on: true, score }; }
  const j = judge(bet, f), tone = !j.done ? "play" : j.good == null ? "wait" : j.good ? "good" : "bad";
  return j.done ? { tone, word: j.good == null ? "Marking" : j.good ? "Landed" : "Missed", over: j.good != null, on: f.state === "in", score } : { tone, word: f.clock || "Live", over: false, on: true, score };
}
// THE SWITCH between the pages of one place: the words hang over an orbit, and a planet rolls along it to where you are. `items`: { name, on, href or does, badge }
const seat = {}; export function orbit(items, label) {
  const i = Math.max(0, items.findIndex((x) => x.on)), n = items.length;
  return `<div class="orbit_" role="group" aria-label="${label}" data-orbit="${label}" style="--n:${n};--i:${i}"><svg viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true"><path d="M-4 19Q50 -9 104 19"/></svg><i class="planet"></i>${items.map((x) => (x.href ? `<a href="${x.href}"${x.on ? ' aria-current="true"' : ""}>${x.name}${x.badge ? `<b>${x.badge}</b>` : ""}</a>` : `<button ${x.does} aria-pressed="${!!x.on}">${x.name}</button>`)).join("")}</div>`;
}
const height = (x) => { const t = (x + 4) / 108; return (1 - t) ** 2 * 19 + 2 * t * (1 - t) * -9 + t * t * 19; };           // where the orbit is at x, both out of a hundred across and twenty down
export function roll_(calm) {
  for (const e of document.querySelectorAll(".orbit_")) { const k = e.dataset.orbit, n = +e.style.getPropertyValue("--n"), i = +e.style.getPropertyValue("--i"), p = e.querySelector(".planet"), at = (j) => { const x = (j + .5) * 100 / n; return { left: `${x}%`, top: `calc(100% - 1.25rem + ${(height(x) / 20 * 1.25).toFixed(3)}rem)` }; }, was = seat[k]; Object.assign(p.style, at(i)); seat[k] = i; if (was != null && was !== i && !calm) p.animate([0, .25, .5, .75, 1].map((t) => at(was + (i - was) * t)), { duration: 420, easing: "cubic-bezier(.3, 1.2, .4, 1)" }); }
}

// a slip is lost with its first miss and landed with its last hit. In between it is still going
export function slipStand(all) {
  const real = all.filter((s) => s.tone !== "off" || !s.over); if (!real.length) return { tone: "off", word: "Void", over: true };
  if (real.some((s) => s.over && s.tone === "bad")) return { tone: "bad", word: "Missed", over: true };
  if (real.every((s) => s.over)) return { tone: "good", word: "Landed", over: true };
  const on = real.filter((s) => s.on || s.over), n = real.filter((s) => s.over).length;
  return { tone: on.length ? "play" : "wait", word: on.length ? `${n} of ${real.length}` : "Waiting", over: false, on: !!on.length };
}

export const badge = (s, sport, late) => (s.over ? `<span class="badge ${s.tone}" role="img" aria-label="${s.word}">${icon[s.tone] || ""}</span>` : `<span class="clock ${s.tone}${s.on ? " on" : ""}${s.word.length > 6 ? " long" : ""}">${esc(s.word)}${late && !s.on ? `<small>${late}</small>` : ""}${sport && !s.on ? `<span role="img" aria-label="${SPORTS[sport]}">${icon[sport]}</span>` : ""}</span>`);
export const versus = (p, s) => { const [h, a] = names(p); return `<span class="vs"><span>${crest(p, "h")}${esc(h)}</span>${s.score ? `<b>${esc(s.score)}</b>` : `<i>v</i>`}<span>${crest(p, "a")}${esc(a)}</span></span>`; };

// in a list: the two badges inside a ring that says how the pick stands, and under the pick who plays and the score. A pick on one half also says how it stood at the break
const ring = (p, s) => `<span class="ring_${s.on && !s.over ? " on" : ""}" role="img" aria-label="${esc(s.word)}">${crest(p, "h")}${crest(p, "a")}${s.over ? `<i>${icon[s.tone] || ""}</i>` : ""}</span>`;
const pair = (p, s, mixed, say = "", ht = "") => { const n = names(p), late = night(p) && `${day(p.kickoff.slice(0, 10)).slice(0, 3)} `; return `${s.over ? "" : `<span class="clock ${s.tone}${s.on ? " on" : ""}">${late && !s.on ? late : ""}${esc(s.word)}</span>`}${mixed ? `<span class="sort_" role="img" aria-label="${SPORTS[p.sport]}">${icon[p.sport]}</span>` : ""}${esc(n[0])} ${s.score ? `<b>${esc(s.score)}</b>` : "v"} ${esc(n[1])}${ht && s.over && /half|quarter/i.test(say) ? `, ${esc(ht)} at half-time` : ""}`; };

// a price you can tap: it puts the pick on your own slip (js/build.js), or takes it off
let on = new Set(); export const setOn = (l) => { on = new Set(l); };
export const tapped = (p, bet) => on.has(`${p.id}.${bet}`);
const fairly = (f) => (f ? `<em>fair ${f.toFixed(2)}</em>` : "");               // what a pick of Boom's should pay
const put = (p, bet, say, n, f) => { const y = tapped(p, bet); return `<button class="price add" data-do="add" data-id="${esc(p.id)}" data-v="${esc(`${p.id}.${bet}`)}" data-bet="${esc(bet)}" aria-pressed="${y}" aria-label="${esc(brief(p, say))}, ${odds(n)}: ${y ? "on your slip" : "put it on your slip"}">${odds(n)}${fairly(f)}</button>`; };
export const canAdd = (p, s) => p.link !== false && s.tone === "wait" && !s.on && !s.over;

// a pick in a list. The same line everywhere: how it stands, the pick, the match, the price in its colour. `mixed`: more than one sport in this list.
// `add`: the price can be tapped.
export function line(p, c = {}, mixed = false, add = false) {
  const bet = c.bet || p.bet, s = stand(p, bet, c.result !== undefined ? c.result : p.result), n = c.odds ?? p.odds, tap = add && canAdd(p, s), changed = !c.say && p.late && !p.late.stands && !s.over;
  return `<li><a class="line ${s.tone}" ${p.link === false ? "" : `href="#/match/${esc(p.id)}/${esc(bet)}"`}>${ring(p, s)}<span class="what"><b>${esc(brief(p, c.say ?? p.pick))}</b><small>${changed ? `Line-ups say ${esc(brief(p, p.late.now_says))}` : pair(p, s, mixed, c.say ?? p.pick, c.ht || p.ht)}</small></span><span class="price"${tap ? ' aria-hidden="true"' : ""}>${odds(n)}${fairly(c.fair)}</span></a>${tap ? put(p, bet, c.say ?? p.pick, n, c.fair) : ""}</li>`;
}
export const mixed = (picks) => new Set(picks.map((p) => p.sport)).size > 1;

// another good pick in the same match: nothing to open, you are already there
export const still = (p, x) => { const s = stand(p, x.bet, x.result ?? null); return `<li class="line still ${s.tone}">${s.over ? badge(s) : ""}<span class="what"><b>${esc(brief(p, x.say))}</b></span>${canAdd(p, s) ? put(p, x.bet, x.say, x.odds) : `<span class="price">${odds(x.odds)}</span>`}</li>`; };

// money, the way it is written here, and read however it is typed: 1000, 1,000, 1k, 1.5m
export const naira = (n) => "₦" + Math.round(n).toLocaleString("en-NG");
export const nairaHTML = (n) => `<span class="n" aria-hidden="true">N</span><span class="hide">₦</span>${n == null ? "" : Math.round(n).toLocaleString("en-NG")}`;      // the font has no naira sign: its own N, crossed twice
export const money = (t) => { const g = String(t).replace(/[₦,\s]/g, "").match(/^(\d*\.?\d+)([kmb]?)$/i); return g ? +g[1] * { k: 1e3, m: 1e6, b: 1e9 }[g[2].toLowerCase()] || +g[1] : NaN; };
export const ago = (t) => { const m = (Date.now() - t) / 60e3; return m < 1 ? "now" : m < 60 ? `${m | 0} min ago` : m < 1440 ? `${(m / 60) | 0} h ago` : m < 2880 ? "yesterday" : new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short" }); };
// a face for a name: their picture if they have one (which name, and since when, comes from the server), or dots, always the same for the same person
let pics = {}; export const setPics = (x) => { pics = x; store.set("pics", x); }, pic = (name) => pics[String(name).toLowerCase()] || 0, newestPic = () => Math.max(0, ...Object.values(pics));
export const face = (name, cls = "") => (name === "nod" ? `<img class="face ${cls}" src="/icon.svg" alt="" width="48" height="48">` : pic(name) ? `<img class="face ${cls}" src="/api/pic/${encodeURIComponent(name)}?v=${pic(name)}" alt="" width="48" height="48" decoding="async" data-face="${esc(name)}">` : dots(name, cls));
export function dots(name, cls = "") {
  let h = 2166136261, on = []; const next = () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return h >>> 0; }; for (const c of name.toLowerCase()) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  for (let t = 0; t < 40 && !(on.length >= 11 && on.length <= 17); t++) { on = []; for (let y = 0; y < 5; y++) for (let x = 0; x < 3; x++) if (next() % 9 < 5) for (const i of new Set([x, 4 - x])) on.push([i, y]); }      // never empty, never full
  return `<svg class="face ${cls}" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="24" class="disc"/>${on.map(([x, y]) => `<circle cx="${12 + x * 6}" cy="${12 + y * 6}" r="2.3"/>`).join("")}</svg>`;
}

let gone;
export function toast(t, does) {                            // `does`: [what the button says, what it does]
  const e = document.getElementById("toast"); e.textContent = t; if (does) { const k = document.createElement("button"); k.textContent = does[0]; k.onclick = () => { e.classList.remove("on"); does[1](); }; e.append(k); }
  e.classList.add("on"); clearTimeout(gone); gone = setTimeout(() => e.classList.remove("on"), does ? 5e3 : 2600);
}

const UA = navigator.userAgent; export const phoneOS = /iphone|ipad|ipod/i.test(UA) || (/Macintosh/.test(UA) && navigator.maxTouchPoints > 1) ? "ios" : /android/i.test(UA) ? "android" : "other";
// things kept on this phone only; some browsers refuse, and the app goes on without
export const store = {
  get(k, or) { try { return JSON.parse(localStorage.getItem("nod." + k)) ?? or; } catch { return or; } },
  set(k, v) { try { localStorage.setItem("nod." + k, JSON.stringify(v)); return true; } catch { return false; } },
};
pics = store.get("pics", {});
export async function share(title, text, url) {
  if (window.NodApp) return window.NodApp.postMessage(JSON.stringify({ do: "share", text: `${text}\n${url}` }));
  if (navigator.share) { try { await navigator.share({ title, text, url }); return; } catch (e) { if (e.name === "AbortError") return; } }
  try { await navigator.clipboard.writeText(`${text}\n${url}`); toast("Copied"); } catch { toast("Can't copy here. Take a screenshot."); }
}
