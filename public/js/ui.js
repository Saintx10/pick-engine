// Small pieces every screen is made of.
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const time = (iso) => iso.slice(11, 16);                                    // every time is Lagos time, as written by the brain
export const money = (n) => "₦" + Math.round(n).toLocaleString("en-NG");
export const odds = (n) => (n ? n.toFixed(2) : "");
export const score = (f) => `<span class="score">${esc(f)}</span>`;
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const longDay = (d, year) => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", ...(year && { year: "numeric" }), timeZone: "UTC" });

export const state = (p, now = Date.now()) => {
  const t = Date.parse(p.kickoff);
  return p.result ? p.result : now < t ? "before" : now < t + 125 * 60e3 ? "on" : "wait";
};
const SAYS = { won: "Landed", lost: "Missed", void: "Called off", wait: "Not marked yet", on: "Being played", before: "Not started" };
export const dot = (r) => `<span class="dot ${["won", "void"].includes(r) ? r : r === "lost" ? "" : "wait"}" role="img" aria-label="${SAYS[r] || SAYS.wait}"></span>`;

// one line of a list: when, what, at what price, in which match
export function row(p, c = {}, extra = "") {
  const say = c.say ?? p.pick, result = c.result !== undefined ? c.result : p.result, s = state({ kickoff: p.kickoff, result });
  const when = s === "before" ? time(p.kickoff) : s === "on" ? "On now" : dot(s);
  const changed = !c.say && p.late && !p.late.stands ? `<span class="late">The line-ups changed its mind. It now says ${esc(p.late.now_says)}.</span>` : "";
  return `<li><button class="pick ${s}" data-match="${esc(p.id)}"><span class="when">${when}</span><span class="say">${esc(say)}</span><span class="odds">${odds(c.odds ?? p.odds)}</span>
    <span class="who">${esc(p.home)} v ${esc(p.away)}${p.final ? `, ${score(p.final)}` : ""}</span>${changed}</button>${extra}</li>`;
}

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
  try { await navigator.clipboard.writeText(`${text}\n${url}`); toast("Copied. Paste it anywhere."); } catch { toast("This browser won't let the app copy. Take a screenshot instead."); }
}
