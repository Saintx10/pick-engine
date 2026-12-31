// THE MOMENT A SLIP LANDS: said once for each slip, the first time Nod is opened after it. The dots of the globe fly out and settle.
import { esc, icon, odds, plural, slipStand } from "./ui.js";
import { slips, slipKey, legsOf, stripOf } from "./screens.js";
import { word } from "./words.js";

// a slip that has landed and hasn't been cheered yet. Older than three days: only noted.
export function landed(b) {
  const k = slips.get(); let found = null, new_ = false;
  for (const s of k) { if (s.cheered) continue; const t = slipStand(legsOf(b, s).map((x) => x.s)); if (!t.over) continue; s.cheered = 1; new_ = true; if (t.tone === "good" && !found && Date.now() - Date.parse(`${s.day}T20:00Z`) < 3 * 864e5) found = s; }
  if (new_) slips.set(k); return found;
}
export const html = (b, s) => `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><canvas id="party" aria-hidden="true"></canvas><p class="state good">It landed</p><p class="word_">${esc(word("won"))}</p><p class="big">${odds(s.odds)}</p><p class="quiet">${s.legs.length === 1 ? esc(s.legs[0].say) : `All ${plural(s.legs.length, "match", "matches")}`}</p>${stripOf(legsOf(b, s))}<div class="acts"><button class="btn" data-do="share" data-key="${esc(slipKey(s))}">${icon.share}Show them</button><button class="btn quiet" data-do="shut">Nice</button></div>`;
export function burst(c, calm) {
  if (!c || calm) return; const r = c.getBoundingClientRect(), k = Math.min(2, devicePixelRatio || 1), x = c.getContext("2d"), W = (c.width = r.width * k), H = (c.height = r.height * k), css = getComputedStyle(document.documentElement), ink = [css.getPropertyValue("--good"), css.getPropertyValue("--ink"), css.getPropertyValue("--orb")];
  const dots = [...Array(150)].map((_, i) => { const a = Math.random() * 6.283, v = (.25 + Math.random()) * W * .013; return { x: W / 2, y: H * .42, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .8 - W * .004, r: (1 + Math.random() * 2.2) * k, c: ink[i % 3] }; }); let t = 0;
  (function draw() { if (!c.isConnected || t > 130) return; x.clearRect(0, 0, W, H); for (const d of dots) { d.x += d.vx; d.y += d.vy; d.vx *= .965; d.vy = d.vy * .965 + W * .00016; x.globalAlpha = Math.max(0, 1 - t / 130); x.fillStyle = d.c; x.beginPath(); x.arc(d.x, d.y, d.r, 0, 7); x.fill(); } t++; requestAnimationFrame(draw); })();
}
