// THE ORB: the brain, as a small living light. White while it waits, green when the pick is good, red when it isn't, grey when it's off.
// It nods when you touch it. Plain canvas; it stops when it's out of sight and never gets in the way of scrolling.
const VAR = { good: "--good", bad: "--bad", off: "--off", wait: "--orb" }, pen = document.createElement("canvas").getContext("2d", { willReadFrequently: true }), GOLD = Math.PI * (3 - Math.sqrt(5));

// the theme's own colours, as numbers
const tones = () => { const c = getComputedStyle(document.documentElement); return Object.fromEntries(Object.entries(VAR).map(([k, v]) => { pen.fillStyle = "#888"; pen.fillStyle = c.getPropertyValue(v).trim(); pen.fillRect(0, 0, 1, 1); return [k, [...pen.getImageData(0, 0, 1, 1).data].slice(0, 3)]; })); };

export function Orb(canvas, tone = "wait", calm = false) {
  const TONE = tones(), g = canvas.getContext("2d"), N = 720, P = Array.from({ length: N }, (_, i) => { const y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y); return [Math.cos(i * GOLD) * r, y, Math.sin(i * GOLD) * r]; });
  let W = 0, raf = 0, last = 0, seen = true, at = -9, rgb = [...(TONE[tone] || TONE.wait)], want = rgb.slice(), dead = false;
  const size = () => { const d = Math.min(devicePixelRatio || 1, 2); W = canvas.clientWidth; canvas.width = canvas.height = W * d; g.setTransform(d, 0, 0, d, 0, 0); wake(); };
  const wake = () => { if (!raf && !dead && seen && !document.hidden) raf = requestAnimationFrame(frame); };
  function frame(now) {
    raf = 0; if (!canvas.isConnected) { dead = true; ro.disconnect(); io.disconnect(); return; }
    if (now - last < 30) { raf = requestAnimationFrame(frame); return; } last = now;
    const t = calm ? 0 : now / 1000, c = W / 2, R = W * .4, p = (performance.now() / 1000 - at) / .9, nod = p < 1 ? Math.sin(p * Math.PI * 2) * (1 - p) * .7 : 0, yaw = t * .18, pitch = .35 + nod + Math.sin(t * .5) * .06, sy = Math.sin(yaw), cy = Math.cos(yaw), sp = Math.sin(pitch), cp = Math.cos(pitch);
    rgb = rgb.map((v, i) => v + (want[i] - v) * (calm ? 1 : .09)); const col = rgb.map(Math.round).join(","); g.clearRect(0, 0, W, W);
    const glow = g.createRadialGradient(c, c, 0, c, c, W / 2); glow.addColorStop(0, `rgba(${col},${.16 + .04 * Math.sin(t * 1.4)})`); glow.addColorStop(1, `rgba(${col},0)`); g.fillStyle = glow; g.fillRect(0, 0, W, W);
    const by = Array.from({ length: 8 }, () => []);
    for (let [x, y, z] of P) {
      const s = 1 + .05 * Math.sin(x * 3.1 + t * 1.2) + .04 * Math.sin(y * 4.3 - t + z * 2); x *= s; y *= s; z *= s;
      const X = x * cy + z * sy, Z0 = z * cy - x * sy, Y = y * cp - Z0 * sp, Z = Z0 * cp + y * sp, a = Math.min(.99, .06 + .6 * Math.max(0, (Z + 1) / 2) ** 1.6 + .6 * Math.max(0, -X * .4 - Y * .6 + Z * .4) ** 2);
      by[(a * 8) | 0].push(c + X * R, c + Y * R, .8 + (Z + 1) * .55);
    }
    g.fillStyle = `rgb(${col})`; by.forEach((b, i) => { g.globalAlpha = (i + .8) / 8; g.beginPath(); for (let j = 0; j < b.length; j += 3) g.rect(b[j], b[j + 1], b[j + 2], b[j + 2]); g.fill(); }); g.globalAlpha = 1;
    if (!calm || p < 1) raf = requestAnimationFrame(frame);
  }
  const ro = new ResizeObserver(size), io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; wake(); }); ro.observe(canvas); io.observe(canvas); document.addEventListener("visibilitychange", wake);
  return { tone(x) { want = TONE[x] || TONE.wait; wake(); }, nod() { at = performance.now() / 1000; wake(); } };
}
