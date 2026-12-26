// Small pieces every screen is made of.
import { shape } from "./shape.js";

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const time = (iso) => iso.slice(11, 16);                                    // every time is Lagos time, as written by the brain
export const money = (n) => "₦" + Math.round(n).toLocaleString("en-NG");
export const odds = (n) => (n ? (n >= 1000 ? Math.round(n).toLocaleString("en-NG") : n.toFixed(2)) : "");
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const day = (d, long) => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { weekday: long ? "long" : "short", day: "numeric", month: long ? "long" : "short", timeZone: "UTC" });

// the names people use: "Man City", not "Manchester City FC". The betting site writes them that way in its addresses.
const trim = (n) => n.replace(/\b(AFC|FC|CF|SC|MFC)\b/g, "").replace(/\s+/g, " ").trim();
export function names(p) {
  const s = p.site_path?.split("/").at(-2)?.split("_vs_").map((x) => trim(x.replace(/_/g, " ")));
  return s?.length === 2 && s[0] && s[1] ? s : [trim(p.home), trim(p.away)];
}
export function brief(p, text) {
  const [h, a] = names(p);
  return text.replaceAll(p.home, h).replaceAll(p.away, a);
}

export const state = (p, now = Date.now()) => {
  const t = Date.parse(p.kickoff);
  return p.result ? p.result : now < t ? "before" : now < t + 125 * 60e3 ? "on" : "wait";
};
const SAYS = { won: "Landed", lost: "Missed", void: "Called off", wait: "Not marked yet", on: "Being played", before: "Not started" };
export const dot = (r) => `<i class="dot ${["won", "lost", "void"].includes(r) ? r : "wait"}" role="img" aria-label="${SAYS[r] || SAYS.wait}"></i>`;

// a pick, at any size: the drawing, the words, the match, when, and the price. Its container decides how big.
export function pick(p, c = {}, cls = "") {
  const result = c.result !== undefined ? c.result : p.result, s = state({ kickoff: p.kickoff, result }), bet = c.bet || p.bet;
  const when = p.final ? esc(p.final) : s === "on" ? `<i class="live" aria-label="Being played"></i>${time(p.kickoff)}` : time(p.kickoff);
  const now = !c.say && p.late && !p.late.stands ? `<span class="now">Now ${esc(brief(p, p.late.now_says))}</span>` : "";
  return `<button class="pick ${s} ${cls}" data-match="${esc(p.id)}" data-bet="${esc(bet)}">
    <span class="art">${shape(bet, s === "lost")}</span><span class="say">${esc(brief(p, c.say ?? p.pick))}</span>${now}
    <span class="who">${names(p).map(esc).join(" <span class='v'>v</span> ")}</span><span class="when">${when}</span><b class="odds">${odds(c.odds ?? p.odds)}</b></button>`;
}

export const icon = {
  today: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/></svg>`,
  tailor: `<svg viewBox="0 0 24 24"><path d="M1 11h22v2H1z"/><circle cx="8" cy="12" r="5"/></svg>`,
  card: `<svg viewBox="0 0 24 24"><path d="M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z"/></svg>`,
  results: `<svg viewBox="0 0 24 24"><circle cx="7" cy="12" r="5.5"/><circle cx="18" cy="12" r="4.6" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>`,
  get: `<svg viewBox="0 0 24 24"><path d="M11 3h2v10l3.6-3.6L18 10.800l-6 6-6-6 1.400-1.400L11 13zM4 19h16v2H4z"/></svg>`,
  swap: `<svg viewBox="0 0 24 24"><path d="M7 4l-4 4 4 4V9h10V7H7zM17 12v3H7v2h10v3l4-4z"/></svg>`,
  shut: `<svg viewBox="0 0 24 24"><path d="M5.600 4.200L12 10.600l6.400-6.400 1.400 1.400L13.400 12l6.400 6.400-1.400 1.400L12 13.400l-6.400 6.400-1.400-1.400L10.600 12 4.200 5.600z"/></svg>`,
};

let gone;
export function toast(t) {
  const e = document.getElementById("toast"); e.textContent = t; e.classList.add("on"); clearTimeout(gone); gone = setTimeout(() => e.classList.remove("on"), 2600);
}

// things kept on this phone only; some browsers refuse, and the app goes on without
export const store = {
  get(k, or) { try { return JSON.parse(localStorage.getItem("nod." + k)) ?? or; } catch { return or; } },
  set(k, v) { try { localStorage.setItem("nod." + k, JSON.stringify(v)); return true; } catch { return false; } },
};

export async function share(title, text, url) {
  if (navigator.share) { try { await navigator.share({ title, text, url }); return; } catch (e) { if (e.name === "AbortError") return; } }
  try { await navigator.clipboard.writeText(`${text}\n${url}`); toast("Copied"); } catch { toast("Can't copy here. Take a screenshot."); }
}
