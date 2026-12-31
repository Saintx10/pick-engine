// NEW YEAR: on the first two days of January, the first time Nod is opened each day. The dots of the globe write the year that has gone, go up as fireworks,
// and come down as the new one. Seven seconds, a tap ends it, and the page is ready behind it. It reads the year off the phone, so it comes back by itself.
import { store, share } from "./ui.js";
import { play } from "./sound.js";

const DAYS = 2, key = () => { const d = new Date(); return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`; }, year = () => new Date().getFullYear();
export const season = () => { const d = new Date(); return d.getMonth() === 0 && d.getDate() <= DAYS; };
export const due = () => season() && !["off", key()].includes(store.get("year", "")) && !document.getElementById("year");
const LINES = ["Same you. Better slips.", "New year. The bookmaker is already nervous.", "Last year's slips can't hurt you now.", "Twelve months. Not one of them has seen you coming.", "Resolution: no more nine-leg heartbreaks.", "The ball is round, and so is the calendar.", "Whatever missed, stays back there.", "Start small. Finish loud."];
export const wish = () => share("Nod", `Happy new year! ${year()} starts with better picks. Come and try to beat Nod`, location.origin);

const rnd = (a, b) => a + Math.random() * (b - a), GOLD = Math.PI * (3 - Math.sqrt(5));
// where the dots go to write a word: read off the word itself, drawn once out of sight
function written(text, W, H) {
  const c = document.createElement("canvas"), x = c.getContext("2d", { willReadFrequently: true }); c.width = W; c.height = Math.round(W * .5); const font = (s) => { x.font = `500 ${s}px Wide, sans-serif`; }; let size = W * .4; font(size); size *= Math.min(1, W * .82 / x.measureText(text).width); size = Math.min(size, H * .3); font(size);
  x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(text, W / 2, c.height / 2); const d = x.getImageData(0, 0, W, c.height).data, out = [], gap = Math.max(3, size / 21); for (let j = 0; j < c.height; j += gap) for (let i = 0; i < W; i += gap) if (d[(Math.round(j) * W + Math.round(i)) * 4 + 3] > 120) out.push([i, j - c.height / 2 + H * .42]);
  return { at: out, dot: gap * .36 };
}
export async function show(name, then = () => {}, calm = false) {
  const e = document.createElement("div"), y = year(); e.id = "year"; e.tabIndex = -1; e.setAttribute("role", "dialog"); e.setAttribute("aria-label", `Happy new year. Welcome to ${y}`);
  e.innerHTML = `<canvas aria-hidden="true"></canvas><p><b>Happy new year</b><span></span></p><button class="link">Skip</button>`; document.body.append(e); e.focus({ preventScroll: true });
  let over = false, timer = 0; const end = () => { if (over) return; over = true; store.set("year", key()); clearTimeout(timer); removeEventListener("keydown", esc_); e.classList.add("gone"); setTimeout(() => { e.remove(); then(); }, calm ? 0 : 420); }, esc_ = (k) => { if (["Escape", "Enter", " "].includes(k.key)) { k.preventDefault(); end(); } }; e.addEventListener("click", end); addEventListener("keydown", esc_);
  const say = () => { store.set("year", key()); const n = name(); e.querySelector("b").textContent = n ? `Happy new year, ${n}` : "Happy new year"; e.querySelector("span").textContent = LINES[Math.floor(Math.random() * LINES.length)]; e.classList.add("said_"); };
  await Promise.race([document.fonts.load("500 100px Wide", String(y)).catch(() => {}), new Promise((r) => setTimeout(r, 700))]); if (over) return;
  const c = e.firstChild, x = c.getContext("2d"), k = Math.min(2, devicePixelRatio || 1), W = (c.width = Math.round(innerWidth * k)), H = (c.height = Math.round(innerHeight * k)), css = getComputedStyle(document.documentElement), ink = ["--ink", "--orb", "--orb2"].map((v) => css.getPropertyValue(v).trim()), old = written(String(y - 1), W, H), now = written(String(y), W, H), far = Math.min(W, H);
  const n = Math.max(old.at.length, now.at.length), mix = (l) => l.map((p) => [Math.random(), p]).sort((a, b) => a[0] - b[0]).map((p) => p[1]), a = mix(old.at), b = mix(now.at), mid = [W / 2, H * .42];
  if (calm) { x.fillStyle = ink[0]; for (const p of b) { x.beginPath(); x.arc(p[0], p[1], now.dot, 0, 7); x.fill(); } say(); timer = setTimeout(end, 4500); return; }
  // five rockets out of the old year, each with its share of the dots
  const sky = [[.5, .3], [.2, .24], [.8, .26], [.3, .52], [.72, .5]].map(([u, v], i) => ({ x: W * u, y: H * v, at: 1.95 + i * .16 }));
  const dots = Array.from({ length: n }, (_, i) => { const q = 1 - 2 * (i + .5) / n, s = Math.sqrt(1 - q * q), r = far * .3; return { x: mid[0] + Math.cos(i * GOLD) * s * r, y: mid[1] + q * r, vx: 0, vy: 0, z: Math.sin(i * GOLD) * s, a: a[i % a.length], b: b[i % b.length], s: sky[i % 5], w: rnd(.7, 1.15), late: rnd(0, .45), c: ink[i % 5 === 0 ? 2 : i % 3 === 0 ? 1 : 0], tw: rnd(0, 6.3) }; });
  const far_ = []; let t0 = 0, was = 0, blown = 0, told = false, shot = 4.9;
  const spark = (u, v, m) => { for (let i = 0; i < m; i++) { const z = rnd(0, 6.283), f = far * rnd(.12, .5); far_.push({ x: u, y: v, vx: Math.cos(z) * f, vy: Math.sin(z) * f, life: rnd(.7, 1.3), age: 0, c: ink[i % 3] }); } };
  requestAnimationFrame(function draw(ms) {
    if (!e.isConnected) return; t0 ||= ms; const t = (ms - t0) / 1e3, dt = Math.min(.034, Math.max(.001, t - was)); was = t; const flying = t > 1.95 && t < 3.6;
    if (flying) { x.globalCompositeOperation = "destination-out"; x.globalAlpha = 1; x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(0, 0, W, H); x.globalCompositeOperation = "source-over"; } else x.clearRect(0, 0, W, H);           // a tail behind each dot while they fly
    for (const s of sky) if (!s.gone && t >= s.at) { s.gone = true; blown++; play(blown === 1 ? "open" : "tap"); }
    for (const d of dots) {
      let to = null, pull = 0;
      if (t < .55) { const g = t * 2.2, X = d.x - mid[0]; d.vx = 0; d.vy = 0; d.show = Math.min(1, t * 3); d.px = mid[0] + X * Math.cos(g) - d.z * far * .3 * Math.sin(g); }
      else if (t < d.s.at) { if (d.px != null) { d.x = d.px; d.px = null; } to = d.a; pull = 60; }
      else if (t < 3.15 + d.late) { if (!d.free) { d.free = true; const z = rnd(0, 6.283), f = far * rnd(.35, 1.25) * (Math.random() < .3 ? .6 : 1); d.vx = (d.s.x - d.x) * 3.2 + Math.cos(z) * f; d.vy = (d.s.y - d.y) * 3.2 + Math.sin(z) * f; } d.vx *= .955 ** (dt * 60); d.vy = d.vy * .955 ** (dt * 60) + far * .42 * dt; }
      else { to = d.b; pull = 46; }
      if (to) { const drag = 2 * Math.sqrt(pull) * .82; d.vx += ((to[0] - d.x) * pull * d.w - d.vx * drag) * dt; d.vy += ((to[1] - d.y) * pull * d.w - d.vy * drag) * dt; }
      d.x += d.vx * dt; d.y += d.vy * dt; const near = d.px != null, size = near ? old.dot * (.55 + .45 * (d.z + 1) / 2) : t > 3.6 ? now.dot : old.dot;
      x.globalAlpha = near ? d.show * (.25 + .75 * (d.z + 1) / 2) : t > 4.4 ? .78 + .22 * Math.sin(t * 5 + d.tw) : 1; x.fillStyle = d.c; x.beginPath(); x.arc(near ? d.px : d.x, d.y, size, 0, 7); x.fill();
    }
    if (t > shot && t < 7) { shot = t + rnd(.35, .6); spark(W * rnd(.12, .88), H * (Math.random() < .6 ? rnd(.08, .24) : rnd(.72, .86)), 34); play("tap"); }
    for (const p of far_) { p.age += dt; if (p.age > p.life) continue; p.vx *= .96 ** (dt * 60); p.vy = p.vy * .96 ** (dt * 60) + far * .3 * dt; p.x += p.vx * dt; p.y += p.vy * dt; x.globalAlpha = (1 - p.age / p.life) * .8; x.fillStyle = p.c; x.beginPath(); x.arc(p.x, p.y, 1.5 * k, 0, 7); x.fill(); }
    if (!told && t > 4.05) { told = true; say(); play("win"); timer = setTimeout(end, 3600); }
    requestAnimationFrame(draw);
  });
}
