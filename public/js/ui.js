// Small pieces every screen is made of.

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
const SAYS = { won: "Landed", lost: "Missed", void: "Called off", wait: "Waiting for the numbers", on: "Playing", before: "Not started" };
export const mark = (s) => `<i class="mark ${s}" role="img" aria-label="${SAYS[s]}"></i>`;

// a line in a list: how it stands, when, the pick, the match, the price. The same line everywhere.
export function line(p, c = {}, { open = false, inside = "", tools = "", lead = false } = {}) {
  const s = state({ kickoff: p.kickoff, result: c.result !== undefined ? c.result : p.result }), bet = c.bet || p.bet;
  const now = !c.say && p.late && !p.late.stands ? `<small class="now">Now ${esc(brief(p, p.late.now_says))}</small>` : "";
  return `<li class="row ${s}${open ? " open" : ""}${lead ? " lead" : ""}${tools ? " slim" : ""}"><div class="line"><button class="hit" data-row="${esc(p.id)}" data-bet="${esc(bet)}"${inside ? ` aria-expanded="${open}"` : ""}>
    ${mark(s)}<span class="t">${p.final ? esc(p.final) : time(p.kickoff)}</span><span class="p"><b>${esc(brief(p, c.say ?? p.pick))}</b>${now}<small>${names(p).map(esc).join(" v ")}${tools ? `, ${time(p.kickoff)}` : ""}</small></span><span class="o">${odds(c.odds ?? p.odds)}</span></button>${tools}</div>${inside ? `<div class="more"><div>${inside}</div></div>` : ""}</li>`;
}

const svg = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
export const icon = { get: svg("M12 4v11m-5-5 5 5 5-5M5 20h14"), swap: svg("M4 8h15m-4-4 4 4-4 4M20 16H5m4-4-4 4 4 4"), shut: svg("M6 6l12 12M18 6 6 18"), back: svg("M15 5l-7 7 7 7") };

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
