// WHAT JUST HAPPENED, dropped from the top of the screen while Nod is open: a message (answer it right there), a slip that moved, the day's picks.
// It leaves by itself, or goes with a flick upwards. One at a time; it waits while a sheet is open or somebody is typing in it.
import { esc, icon, face, toast } from "./ui.js";
import { api } from "./me.js";
import { play } from "./sound.js";

const e = document.getElementById("island"), line = []; let on = null, timer = 0, done = 0;
const free = () => !document.querySelector("dialog[open]"), stay = (ms) => { clearTimeout(timer); timer = setTimeout(lift, ms); };
// x: { key, title, body, url, from (a name: their face), icon, to (a name) or room: it can be answered }
export function drop(x) { if (on?.key === x.key || line.some((y) => y.key === x.key)) return; line.push(x); if (!on) next(); }
export const lift = () => { if (!on) return; clearTimeout(timer); on = null; e.classList.remove("on", "wide"); e.style.translate = ""; clearTimeout(done); done = setTimeout(() => { if (!on) { e.hidden = true; e.innerHTML = ""; next(); } }, 340); };
export const about = (url) => on?.url === url && lift();              // they went there: nothing left to say
function next() {
  if (on || !line.length) return; if (document.hidden || !free()) { clearTimeout(timer); timer = setTimeout(next, 1200); return; }
  on = line.shift(); clearTimeout(done); const can = on.to || on.room;
  e.innerHTML = `<div class="isle"><a href="${esc(on.url)}">${on.from ? face(on.from) : `<i class="glyph">${icon[on.icon || "bell"]}</i>`}<span><b>${esc(on.title)}</b><small>${esc(on.body)}</small></span></a>${can ? `<button data-isle="answer" aria-label="Answer ${esc(on.title)}">${icon.reply}</button>` : ""}</div>${can ? `<form hidden><input maxlength="500" autocomplete="off" enterkeyhint="send" aria-label="Your answer" placeholder="Answer ${esc(on.from)}"><button aria-label="Send">${icon.send}</button></form>` : ""}`;
  e.hidden = false; void e.offsetWidth; e.classList.add("on"); play("got"); stay(can ? 7000 : 5500);
}
e.addEventListener("click", (v) => { if (v.target.closest("a")) return moved ? v.preventDefault() : void setTimeout(lift); if (v.target.closest("[data-isle]")) { clearTimeout(timer); e.classList.add("wide"); const f = e.querySelector("form"); f.hidden = false; f.firstElementChild.focus(); } });
e.addEventListener("submit", async (v) => {
  v.preventDefault(); v.stopPropagation(); const i = e.querySelector("input"), text = i.value.trim(), x = on; if (!text || !x) return; i.disabled = true;
  try { await (x.room ? api("say", { id: x.room, text }) : api("write", { to: x.to, text })); play("sent"); lift(); sent(x); } catch (z) { i.disabled = false; toast(z.message); }
});
let sent = () => {}; export const after = (f) => { sent = f; };
e.addEventListener("keydown", (v) => { if (v.key === "Escape") { v.stopPropagation(); lift(); } });
e.addEventListener("focusout", () => { if (on) stay(9000); });
// a flick upwards sends it away
let y = null, moved = false;
e.addEventListener("pointerdown", (v) => { if (v.target.matches("input")) return; y = v.clientY; moved = false; });
addEventListener("pointermove", (v) => { if (y == null) return; const d = Math.min(8, v.clientY - y); if (Math.abs(d) > 5) moved = true; e.style.translate = `0 ${d}px`; }, { passive: true });
for (const k of ["pointerup", "pointercancel"]) addEventListener(k, (v) => { if (y == null) return; const d = v.clientY - y; y = null; if (d < -22) lift(); else e.style.translate = ""; });
e.addEventListener("dragstart", (v) => v.preventDefault());
