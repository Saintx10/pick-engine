// Small pieces every screen is made of.
import { judge } from "./live.js";

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const time = (iso) => iso.slice(11, 16);                                    // every time is Lagos time, as written by the brain
export const odds = (n) => (n ? (n >= 1000 ? Math.round(n).toLocaleString("en-NG") : n.toFixed(2)) : "");
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const day = (d) => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

// the names people use: "Man City", not "Manchester City FC". The betting site writes them that way in its addresses.
const trim = (n) => n.replace(/\b(AFC|FC|CF|SC|MFC)\b/g, "").replace(/\s+/g, " ").trim();
export function names(p) {
  const s = p.site_path?.split("/").at(-2)?.split("_vs_").map((x) => trim(x.replace(/_/g, " ")));
  return s?.length === 2 && s[0] && s[1] ? s : [trim(p.home), trim(p.away)];
}
export const brief = (p, text) => { const [h, a] = names(p); return text.replaceAll(p.home, h).replaceAll(p.away, a); };

// HOW A PICK STANDS. The only place colours come from.
//   good: landed, or landing as it stands   bad: missed, or not landing   off: called off   wait: not started, or can't be said yet
export let live = {};
export const setLive = (x) => { live = x; };
export function stand(p, bet = p.bet, result = p.result, now = Date.now()) {
  const f = live[p.id], score = f && f.state !== "pre" && !f.off ? f.goals.join("-") : p.final || "";
  if (result === "void" || f?.off) return { tone: "off", word: "Void", over: true, score };
  if (result === "won" || result === "lost") return { tone: result === "won" ? "good" : "bad", word: result === "won" ? "Landed" : "Missed", over: true, score };
  if (now < Date.parse(p.kickoff) && f?.state !== "in") return { tone: "wait", word: time(p.kickoff), over: false, score: "" };
  if (!f || f.state === "pre") return { tone: "wait", word: now - Date.parse(p.kickoff) < 130 * 60e3 ? "Live" : "Marking", over: false, on: true, score };
  const j = judge(bet, f), tone = j.good == null ? "wait" : j.good ? "good" : "bad";
  return j.done ? { tone, word: j.good == null ? "Marking" : j.good ? "Landed" : "Missed", over: j.good != null, on: f.state === "in", score } : { tone, word: f.clock || "Live", over: false, on: true, score };
}
// a slip is lost with its first miss, landed with its last hit, and until then as good as its worst match
export function slipStand(all) {
  const real = all.filter((s) => s.tone !== "off" || !s.over); if (!real.length) return { tone: "off", word: "Void", over: true };
  if (real.some((s) => s.over && s.tone === "bad")) return { tone: "bad", word: "Missed", over: true };
  if (real.every((s) => s.over)) return { tone: "good", word: "Landed", over: true };
  const on = real.filter((s) => s.on || s.over), n = real.filter((s) => s.over).length;
  return { tone: !on.length ? "wait" : on.some((s) => s.tone === "bad") ? "bad" : on.some((s) => s.tone === "good") ? "good" : "wait", word: on.length ? `${n} of ${real.length}` : "Waiting", over: false, on: !!on.length };
}

const svg = (d, w = 1.75) => `<svg viewBox="0 0 24 24" aria-hidden="true" stroke-width="${w}"><path d="${d}"/></svg>`;
export const icon = {
  good: svg("M6 12.500l4 4 8-9", 2.5), bad: svg("M7.500 7.500l9 9m0-9l-9 9", 2.5), off: svg("M7 12h10", 2.5), back: svg("M15 5l-7 7 7 7"), get: svg("M12 4v11m-5-5 5 5 5-5M5 20h14"), shut: svg("M6 6l12 12M18 6 6 18"), more: svg("M9 5l7 7-7 7"),
  today: svg("M12 12m-8 0a8 8 0 1 0 16 0a8 8 0 1 0-16 0M12 12m-2.500 0a2.500 2.500 0 1 0 5 0a2.500 2.500 0 1 0-5 0"), tailor: svg("M4 8h9m5 0h2M4 16h2m5 0h9M13 8a2.500 2.500 0 1 0 5 0a2.500 2.500 0 1 0-5 0M6 16a2.500 2.500 0 1 0 5 0a2.500 2.500 0 1 0-5 0"), card: svg("M4 6h16M4 12h16M4 18h16"), history: svg("M4 12a8 8 0 1 0 2.600-5.900L4 8.500M4 4v4.500h4.500M12 8v4.500l3 2"),
};
export const badge = (s) => (s.over ? `<span class="badge ${s.tone}" role="img" aria-label="${s.word}">${icon[s.tone] || ""}</span>` : `<span class="clock ${s.tone}${s.on ? " on" : ""}">${esc(s.word)}</span>`);
export const versus = (p, s) => { const [h, a] = names(p); return s.score ? `${esc(h)} <b>${esc(s.score)}</b> ${esc(a)}` : `${esc(h)} v ${esc(a)}`; };

// a pick in a list. The same line everywhere: how it stands, the pick, the match, the price in its colour.
export function line(p, c = {}) {
  const bet = c.bet || p.bet, s = stand(p, bet, c.result !== undefined ? c.result : p.result), changed = !c.say && p.late && !p.late.stands && !s.over;
  return `<li><a class="line ${s.tone}" ${p.link === false ? "" : `href="#/match/${esc(p.id)}/${esc(bet)}"`}>${badge(s)}<span class="what"><b>${esc(brief(p, c.say ?? p.pick))}</b><small>${changed ? `Line-ups say ${esc(brief(p, p.late.now_says))}` : versus(p, s)}</small></span><span class="price">${odds(c.odds ?? p.odds)}</span></a></li>`;
}

let gone;
export function toast(t) { const e = document.getElementById("toast"); e.textContent = t; e.classList.add("on"); clearTimeout(gone); gone = setTimeout(() => e.classList.remove("on"), 2400); }

// things kept on this phone only; some browsers refuse, and the app goes on without
export const store = {
  get(k, or) { try { return JSON.parse(localStorage.getItem("nod." + k)) ?? or; } catch { return or; } },
  set(k, v) { try { localStorage.setItem("nod." + k, JSON.stringify(v)); return true; } catch { return false; } },
};
export async function share(title, text, url) {
  if (navigator.share) { try { await navigator.share({ title, text, url }); return; } catch (e) { if (e.name === "AbortError") return; } }
  try { await navigator.clipboard.writeText(`${text}\n${url}`); toast("Copied"); } catch { toast("Can't copy here. Take a screenshot."); }
}
