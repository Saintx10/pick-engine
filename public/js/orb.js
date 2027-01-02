// THE ORB: the brain, as a small living light. In its world's own colours while it waits, yellow while the match is on, green when the pick has landed, red when it missed, grey when it's off.
// A moon goes round it and comes to the front at kickoff (data-kick). Every world has a shape for it. It nods when you touch it. Plain canvas; it stops when it's out of sight and never gets in the way of scrolling.
const VAR = { play: "--play", good: "--good", bad: "--bad", off: "--off", wait: "--orb", two: "--orb2" }, pen = document.createElement("canvas").getContext("2d", { willReadFrequently: true }), GOLD = Math.PI * (3 - Math.sqrt(5)), TAU = Math.PI * 2;

// the world's own colours, as numbers
const tones = () => { const c = getComputedStyle(document.documentElement); return Object.fromEntries(Object.entries(VAR).map(([k, v]) => { pen.fillStyle = "#888"; pen.fillStyle = c.getPropertyValue(v).trim(); pen.fillRect(0, 0, 1, 1); return [k, [...pen.getImageData(0, 0, 1, 1).data].slice(0, 3)]; })); };

// THE SHAPES: where each dot is (and `at`, where it is now), and how it is lit. x to the right, y down, z towards you.
const ball = (n, r = 1) => Array.from({ length: n }, (_, i) => { const y = 1 - 2 * (i + .5) / n, q = Math.sqrt(1 - y * y); return [Math.cos(i * GOLD) * q * r, y * r, Math.sin(i * GOLD) * q * r]; }), many = (n, f) => Array.from({ length: n }, (_, i) => f(i / n, i));
const chance = (i) => { const x = Math.sin(i * 12.9898) * 43758.5453; return x - Math.floor(x); };
const breathe = ([x, y, z], t) => { const s = 1 + .05 * Math.sin(x * 3.1 + t * 1.2) + .04 * Math.sin(y * 4.3 - t + z * 2); return [x * s, y * s, z * s]; }, lit = (X, Y, Z) => .06 + .6 * Math.max(0, (Z + 1) / 2) ** 1.6 + .6 * Math.max(0, -X * .4 - Y * .6 + Z * .4) ** 2;
const SHAPES = {
  globe: { dots: () => ball(720), at: breathe, light: lit },
  // the moon in front of the sun: dark in the middle, fire round the edge
  eclipse: { dots: () => many(1100, (k, i) => { const a = i * GOLD, out = i % 5 > 1; return [a, out ? .84 + chance(i) ** 2.6 * .42 : .8 + chance(i) * .05, out ? 1 : 0, chance(i + .5)]; }), at: ([a, r, out, c], t) => { const q = r + (out ? .09 * Math.sin(a * 3 + t * .7) * (r - .8) + .02 * Math.sin(t * 2 + c * 40) * (r - .8) * 6 : 0); return [Math.cos(a) * q, Math.sin(a) * q, out ? 1 - (r - .84) * 2.6 : 1]; }, flat: true, light: (X, Y, Z) => Z * (.4 + .6 * Math.max(0, (X - Y) * .55 + .4)), size: .92 },
  // a small globe with its rings
  saturn: { tilt: .42, dots: () => [...ball(360, .56).map((p) => [...p, 0]), ...many(520, (k, i) => { const r = [.78, .86, .93, 1.05, 1.12][i % 5], a = i * GOLD; return [Math.cos(a) * r, 0, Math.sin(a) * r, 1]; })], at: (p) => p, light: (X, Y, Z, p) => (p[3] ? (Math.hypot(X, Y) < .55 && Z < 0 ? 0 : .42 + .5 * (Z + 1) / 2) : .1 + lit(X / .56, Y / .56, Z / .56)), size: 1.02 },
  // curtains of light
  aurora: { spin: .05, tilt: .12, dots: () => many(900, (k, i) => { const c = i % 3, u = ((i / 3) | 0) % 50 / 49, v = (((i / 3) | 0) / 50 | 0) / 5; return [u * 2.3 - 1.15, v, c]; }), at: ([u, v, c], t) => { const w = Math.sin(u * 2.4 + t * .5 + c * 2.1), z = .42 * w + (c - 1) * .28; return [u, .55 - c * .22 - v * (.62 + .2 * Math.sin(u * 3.3 - t * .7 + c)) + .12 * Math.sin(u * 4 + t * .4 + c), z]; }, light: (X, Y, Z, p, t) => (1.05 - p[1] * .8) * (.62 + .38 * Math.sin(p[0] * 5 + t * .9 + p[2] * 1.7)) + .06, hue: (X, Y, Z, p) => p[1] * .8 + p[2] * .12, size: 1.02 },
  // rings going out over still water
  deep: { spin: .03, tilt: .8, dots: () => many(1000, (k, i) => { const r = Math.ceil(Math.sqrt(k + .001) * 15) / 15, a = i * GOLD * 1.7; return [Math.cos(a) * r, Math.sin(a) * r, r]; }), at: ([x, z, r], t) => [x * 1.12, .16 * Math.sin(r * 11 - t * 2) * (1.1 - r), z * 1.12], light: (X, Y, Z, p, t) => .3 + .8 * Math.max(0, Math.sin(p[2] * 11 - t * 2)) * (1.2 - p[2] * .6), hue: (X, Y, Z, p) => p[2] },
  // a globe drawn with lines
  neon: { spin: .28, dots: () => [...many(480, (k, i) => { const a = (i % 12) / 12 * TAU, b = ((i / 12 | 0) + .5) / 40 * Math.PI; return [Math.sin(b) * Math.cos(a), Math.cos(b), Math.sin(b) * Math.sin(a), 0]; }), ...many(420, (k, i) => { const y = ((i % 7) - 3) / 4, q = Math.sqrt(1 - y * y), a = (i / 7 | 0) / 60 * TAU; return [q * Math.cos(a), y, q * Math.sin(a), 1]; })], at: (p) => p, light: (X, Y, Z) => .1 + .85 * Math.max(0, (Z + 1) / 2) ** 1.8, hue: (X, Y, Z, p) => p[3] },
};

export function Orb(canvas, tone = "wait", calm = false) {
  const TONE = tones(), shape = SHAPES[getComputedStyle(document.documentElement).getPropertyValue("--globe").trim()] || SHAPES.globe, P = shape.dots(), g = canvas.getContext("2d");
  let W = 0, raf = 0, last = 0, seen = true, at = -9, rgb = [...(TONE[tone] || TONE.wait)], want = rgb.slice(), two = tone === "wait" ? 1 : 0, dead = false, now_ = tone;      // `two`: how much of the world's second colour is showing
  const size = () => { const d = Math.min(devicePixelRatio || 1, 2); W = canvas.clientWidth; canvas.width = canvas.height = W * d; g.setTransform(d, 0, 0, d, 0, 0); wake(); };
  const wake = () => { if (!raf && !dead && seen && !document.hidden) raf = requestAnimationFrame(frame); };
  function frame(now) {
    raf = 0; if (!canvas.isConnected) { dead = true; ro.disconnect(); io.disconnect(); return; }
    if (now - last < 30) { raf = requestAnimationFrame(frame); return; } last = now;
    const t = calm ? 2 : now / 1000, c = W / 2, R = W * .4 * (shape.size || 1), p = (performance.now() / 1000 - at) / .9, nod = p < 1 ? Math.sin(p * Math.PI * 2) * (1 - p) * .7 : 0, yaw = shape.flat ? 0 : t * (shape.spin || .18), pitch = (shape.flat ? 0 : (shape.tilt ?? .35) + Math.sin(t * .5) * .06) + nod, sy = Math.sin(yaw), cy = Math.cos(yaw), sp = Math.sin(pitch), cp = Math.cos(pitch);
    rgb = rgb.map((v, i) => v + (want[i] - v) * (calm ? 1 : .09)); two += ((now_ === "wait" ? 1 : 0) - two) * (calm ? 1 : .09); const col = rgb.map(Math.round).join(","); g.clearRect(0, 0, W, W);
    const glow = g.createRadialGradient(c, c, 0, c, c, W / 2); glow.addColorStop(0, `rgba(${col},${.16 + .04 * Math.sin(t * 1.4)})`); glow.addColorStop(1, `rgba(${col},0)`); g.fillStyle = glow; g.fillRect(0, 0, W, W);
    const by = Array.from({ length: 24 }, () => []);                                                          // eight strengths of light, three shades between the two colours
    for (const q of P) {
      const [x, y, z] = shape.at(q, t), X = x * cy + z * sy, Z0 = z * cy - x * sy, Y = shape.flat ? y * cp : y * cp - Z0 * sp, Z = shape.flat ? z : Z0 * cp + y * sp, a = Math.min(.99, shape.light(X, Y, Z, q, t)); if (a <= .02) continue;
      const h = shape.hue ? shape.hue(X, Y, Z, q) : (Y + 1) / 2; by[(Math.min(2, Math.max(0, h * 3)) | 0) * 8 + ((a * 8) | 0)].push(c + X * R, c + Y * R, .8 + (Math.max(-1, Math.min(1, Z)) + 1) * .55);
    }
    by.forEach((b, i) => { if (!b.length) return; const k = (i >> 3) / 2 * two; g.fillStyle = `rgb(${rgb.map((v, j) => Math.round(v + (TONE.two[j] - v) * k)).join()})`; g.globalAlpha = (i % 8 + .8) / 8; for (let j = 0; j < b.length; j += 3) g.fillRect(b[j], b[j + 1], b[j + 2], b[j + 2]); });      // one by one: hundreds of them as one shape is heavy work for a phone's graphics
    g.globalAlpha = 1; if (kick) moon(t, col);
    if (!calm || p < 1) raf = requestAnimationFrame(frame);
  }
  // THE MOON: it comes in from the left over the last twelve hours and is at the front when the match starts; while it is played it goes round, and when it is over it rests there
  const kick = +canvas.dataset.kick || 0;
  function moon(t, col) {
    const left = kick - Date.now(), on = now_ !== "wait", a = on ? (now_ === "play" ? t * .35 : 0) : -Math.max(0, Math.min(1, left / 432e5)) * 1.8, rx = W * .487, ry = W * .13, at = (b) => { const x = Math.sin(b) * rx, y = Math.cos(b) * ry; return [W / 2 + x * .97 + y * .24, W / 2 - x * .24 + y * .97, Math.cos(b)]; };
    const sweep = (from, to, n, light) => { for (let i = 0; i < n; i++) { const b = from + (to - from) * i / n, p = at(b), q = at(b + (to - from) / n * 1.04), behind = p[2] < 0 && Math.hypot(p[0] - W / 2, p[1] - W / 2) < W * .385; g.strokeStyle = `rgba(${col},${light(i / n) * (behind ? .12 : .45 + .55 * (p[2] + 1) / 2)})`; g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]); g.stroke(); } };
    g.lineWidth = 1; sweep(0, TAU, 72, () => .3); g.lineWidth = 1.75; sweep(a - 1.5, a, 26, (k) => k * k * .95);
    const [x, y, z] = at(a), r = 4.2 + z * 1.3, hid = z < 0 && Math.hypot(x - W / 2, y - W / 2) < W * .385; if (hid) return;
    const halo = g.createRadialGradient(x, y, 0, x, y, r * 4); halo.addColorStop(0, `rgba(${col},.5)`); halo.addColorStop(1, `rgba(${col},0)`); g.fillStyle = halo; g.beginPath(); g.arc(x, y, r * 4, 0, TAU); g.fill(); g.fillStyle = `rgb(${col})`; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
  }
  const ro = new ResizeObserver(size), io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }); ro.observe(canvas); io.observe(canvas); document.addEventListener("visibilitychange", wake);
  return { tone(x) { now_ = TONE[x] ? x : "wait"; want = TONE[now_]; wake(); }, nod() { at = performance.now() / 1000; wake(); } };
}
