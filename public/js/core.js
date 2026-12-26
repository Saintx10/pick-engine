// THE CORE: the brain, as something alive in the middle of the screen. A cloud of points that takes a form for each section,
// with the day's matches in orbit around it. It nods when a pick landed and shakes its head when one missed.
// Plain canvas, no library. It draws half as often when nothing is happening, and not at all when nobody is looking.

const TAU = Math.PI * 2, GOLD = Math.PI * (3 - Math.sqrt(5)), ease = (t) => (t < 0 ? 0 : t > 1 ? 1 : 1 - (1 - t) ** 4);
const WHITE = "#eef4f8", ION = "#8ec9ff";
export const ARC = [Math.PI * .5 + .5, Math.PI * 2.5 - .5];         // the dial: open at the bottom

export function Core(canvas, calm) {
  const g = canvas.getContext("2d"), N = innerWidth < 700 ? 1000 : 2200, pos = new Float32Array(N * 3), from = new Float32Array(N * 3), goal = new Float32Array(N * 3), lag = Float32Array.from({ length: N }, (_, i) => ((i * 7919) % 101) / 101);
  const st = { mode: "", nodes: [], at: 0, dial: null, share: [1, 0], turn: 0, turnTo: 0, tilt: 1.2, tiltTo: 1.2, begun: -9, hold: false };
  let W = 0, H = 0, cx = 0, cy = 0, R = 0, O = 0, raf = 0, last = 0, lively = 0, gesture = null, ripple = null, pointer = null;
  for (let i = 0; i < N * 3; i++) pos[i] = (Math.random() - .5) * 5;

  // the forms
  const FORMS = {
    today(i) { const y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y), a = i * GOLD; return [Math.cos(a) * r, y, Math.sin(a) * r]; },
    card(i) { const r = .34 + Math.sqrt(i / N) * .92, a = i * GOLD; return [Math.cos(a) * r, 0, Math.sin(a) * r]; },
    tailor(i) { const a = i * GOLD, v = i * 1.7, r = 1 + Math.cos(v) * .1; return [Math.cos(a) * r, Math.sin(a) * r, Math.sin(v) * .1]; },
    results(i) {
      const all = st.share[0] + st.share[1] || 1, n = Math.round(N * st.share[0] / all), first = i < n, k = first ? i : i - n, m = first ? n : N - n, s = Math.sqrt((first ? st.share[0] : st.share[1]) / all);
      const y = 1 - 2 * (k + .5) / Math.max(m, 1), r = Math.sqrt(Math.max(0, 1 - y * y)), a = k * GOLD, z = Math.max(.34, s) * .92, x = first ? -.72 : .92;
      return [Math.cos(a) * r * z + x, y * z, Math.sin(a) * r * z];
    },
  };

  function size() {
    const b = canvas.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2); W = b.width; H = b.height; if (!W || !H) return;
    canvas.width = W * d; canvas.height = H * d; g.setTransform(d, 0, 0, d, 0, 0); const big = H > 640; cx = W / 2; cy = H * (big ? .455 : .5);
    R = Math.min(W * .29, H * (big ? .34 : .39), 290); O = Math.min(W * .455, H * (st.mode === "tailor" ? .455 : .66), 470);
    wake();
  }

  function form(mode) {
    from.set(pos); for (let i = 0; i < N; i++) goal.set((FORMS[mode] || FORMS.today)(i), i * 3);
    st.begun = performance.now() / 1000;
  }

  const wake = () => { lively = performance.now() + 1600; if (!raf && !document.hidden) raf = requestAnimationFrame(frame); };

  function frame(now) {
    raf = 0; if (document.hidden || !W) return;
    const busy = now < lively || st.hold;
    if (!busy && now - last < 32) { raf = requestAnimationFrame(frame); return; }
    const dt = Math.min(.05, (now - last) / 1000); last = now; paint(calm ? 0 : now / 1000, dt);
    if (!calm || busy) raf = requestAnimationFrame(frame);
  }

  function paint(t, dt) {
    g.clearRect(0, 0, W, H);
    const k = calm ? 1 : 1 - Math.exp(-dt * 7), T = performance.now() / 1000;
    if (!st.hold) st.turn += (st.turnTo - st.turn) * k;
    st.tilt += (st.tiltTo - st.tilt) * (calm ? 1 : 1 - Math.exp(-dt * 4.5));

    // a nod or a shake of the head
    let nod = 0, shake = 0;
    if (gesture) { const p = (T - gesture.at) / .95; if (p >= 1) gesture = null; else if (gesture.kind === "nod") nod = Math.sin(p * TAU) * (1 - p) * .75 + Math.sin(p * Math.PI) * .35; else shake = Math.sin(p * TAU * 1.5) * (1 - p) * .8; }

    const flat = st.mode === "tailor", split = st.mode === "results", disc = st.mode === "card";
    const yaw = (flat ? 0 : split ? Math.sin(t * .25) * .22 : t * .16) + shake, pitch = (flat ? 0 : disc ? .42 : .3) + nod + (split ? 0 : Math.sin(t * .4) * .05), sy = Math.sin(yaw), cyw = Math.cos(yaw), sp = Math.sin(pitch), cp = Math.cos(pitch);
    const glow = g.createRadialGradient(cx - R * .25, cy - R * .3, 0, cx, cy, R * 1.7); glow.addColorStop(0, `rgba(142,201,255,${(flat ? .07 : .13) + .02 * Math.sin(t * .8)})`); glow.addColorStop(.55, "rgba(142,201,255,.035)"); glow.addColorStop(1, "rgba(142,201,255,0)");
    g.fillStyle = glow; g.fillRect(cx - R * 1.7, cy - R * 1.7, R * 3.4, R * 3.4);
    const cutN = split ? Math.round(N * st.share[0] / (st.share[0] + st.share[1] || 1)) : N;
    const buckets = Array.from({ length: 16 }, () => []), wave = ripple && (T - ripple.at) * 2.4 < 3.4 ? (T - ripple.at) * 2.4 : -1;
    if (wave < 0) ripple = null;
    for (let i = 0; i < N; i++) {
      const j = i * 3, e = calm ? 1 : ease((T - st.begun - lag[i] * .45) / 1.1);
      let x = pos[j] = from[j] + (goal[j] - from[j]) * e, y = pos[j + 1] = from[j + 1] + (goal[j + 1] - from[j + 1]) * e, z = pos[j + 2] = from[j + 2] + (goal[j + 2] - from[j + 2]) * e;
      // it breathes
      const s = flat ? 1 + .05 * Math.sin(Math.atan2(y, x) * 5 + t * 1.3) : disc ? 1 : 1 + .045 * Math.sin(x * 3.1 + t * 1.1) + .035 * Math.sin(y * 4.3 - t * .9 + z * 2);
      if (disc) y += .07 * Math.sin(Math.hypot(x, z) * 7 - t * 1.6); x *= s; y *= s; z *= s;
      let lift = 0; if (wave >= 0) { const d = Math.abs(Math.hypot(x - ripple.x, y - ripple.y) - wave); if (d < .3) { lift = 1 - d / .3; x *= 1 + lift * .07; y *= 1 + lift * .07; } }
      const X = x * cyw + z * sy, Z0 = z * cyw - x * sy, Y = y * cp - Z0 * sp, Z = Z0 * cp + y * sp, q = 1 / (1 - Z * .16);
      let px = cx + X * R * q, py = cy + Y * R * q;
      if (pointer) { const dx = px - pointer.x, dy = py - pointer.y, d = Math.hypot(dx, dy); if (d < 70 && d > .1) { const f = (1 - d / 70) ** 2 * 22; px += dx / d * f; py += dy / d * f; lift = Math.max(lift, .5 * (1 - d / 70)); } }
      let a = flat ? .75 + Z * 2.5 : .1 + .62 * Math.max(0, (Z + 1.05) / 2.1) ** 1.5 + (disc ? .25 * Math.max(0, Z) : .55 * Math.max(0, -X * .5 - Y * .62 + Z * .35) ** 2);
      if (!flat && !split) { const c = Math.hypot((px - cx) / 1.35, py - cy) / (R * .66); if (c < 1) a *= .12 + .88 * c ** 4; }        // room for the number
      if (split) { const n = i < cutN, c = Math.hypot(px - cx - (n ? -.72 : .92) * R, py - cy) / (R * .5); if (!n) a *= .6; if (c < 1) a *= .25 + .75 * c * c; }
      a = Math.min(1, a + lift * .6); if (a < .03) continue;
      buckets[Math.min(7, (a * 8) | 0) + (lift > .25 ? 8 : 0)].push(px, py, (.8 + (Z + 1) * .5) * (W > 700 ? 1.2 : 1) + lift);
    }
    buckets.forEach((b, i) => { if (!b.length) return; g.fillStyle = i > 7 ? ION : WHITE; g.globalAlpha = ((i % 8) + .7) / 8; g.beginPath(); for (let j = 0; j < b.length; j += 3) { const r = b[j + 2]; g.rect(b[j] - r / 2, b[j + 1] - r / 2, r, r); } g.fill(); });
    g.globalAlpha = 1;
    if (flat) dial(t); else if (!split) orbit(t);
  }

  const place = (a) => { const s = Math.sin(st.tilt), c = Math.cos(st.tilt), z = Math.cos(a), x = Math.sin(a); return [cx + x * O, cy + z * O * c, z * s]; };       // angle 0 is nearest to you
  function orbit(t) {
    g.strokeStyle = WHITE; g.lineWidth = 1;
    for (let i = 0; i < 72; i++) { const a = i / 72 * TAU, p = place(a), q = place(a + TAU / 72); g.globalAlpha = .1 + .25 * (p[2] + 1) / 2; g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]); g.stroke(); }
    const n = st.nodes.length; if (!n) return;
    const small = n > 12;
    st.nodes.map((x, i) => [x, i, place(i / n * TAU + st.turn)]).sort((a, b) => a[2][2] - b[2][2]).forEach(([x, i, [px, py, z]]) => {
      const on = i === st.at, near = (z + 1) / 2, r = (small ? 1.6 : 2.6) + near * (small ? 1.4 : 2.2) + (on ? 2 : 0);
      g.globalAlpha = on ? 1 : .3 + .6 * near; mark(px, py, r, on ? "on" : x, t);
      if (on) { g.globalAlpha = .9; g.strokeStyle = WHITE; g.lineWidth = 1; if (x === "lost") { g.fillStyle = "#000"; g.beginPath(); g.arc(px, py, r - 1.5, 0, TAU); g.fill(); } g.beginPath(); g.arc(px, py, r + 5, 0, TAU); g.stroke(); }
    });
    g.globalAlpha = 1;
  }
  function mark(x, y, r, s, t) {
    g.beginPath(); g.arc(x, y, s === "lost" ? r - .5 : r, 0, TAU);
    if (s === "lost") { g.fillStyle = "#000"; g.fill(); g.strokeStyle = WHITE; g.lineWidth = 1.2; g.stroke(); } else { g.fillStyle = s === "on" ? ION : WHITE; if (s === "live") g.globalAlpha *= .55 + .45 * Math.sin(t * 4); g.fill(); }
  }

  function dial() {
    const [a0, a1] = ARC, v = st.dial ?? 0, n = 90;
    g.lineWidth = 1.25;
    for (let i = 0; i <= n; i++) {
      const u = i / n, a = a0 + (a1 - a0) * u, lit = u <= v, near = Math.max(0, 1 - Math.abs(u - v) * 14), l = 6 + near * 9;
      g.strokeStyle = lit ? ION : WHITE; g.globalAlpha = lit ? .9 : .22 + near * .5; g.beginPath(); g.moveTo(cx + Math.cos(a) * O, cy + Math.sin(a) * O); g.lineTo(cx + Math.cos(a) * (O + l), cy + Math.sin(a) * (O + l)); g.stroke();
    }
    const n2 = st.nodes.length;                                 // the matches on the slip, joined up
    if (n2) {
      const P = st.nodes.map((_, i) => { const a = -Math.PI / 2 + i / n2 * TAU; return [cx + Math.cos(a) * R, cy + Math.sin(a) * R]; });
      g.globalAlpha = .3; g.strokeStyle = ION; g.lineWidth = 1; g.beginPath(); P.forEach((p, i) => (i ? g.lineTo(...p) : g.moveTo(...p))); if (n2 > 2) g.closePath(); g.stroke();
      P.forEach((p) => { g.globalAlpha = 1; g.fillStyle = "#000"; g.beginPath(); g.arc(p[0], p[1], 7, 0, TAU); g.fill(); g.fillStyle = ION; g.beginPath(); g.arc(p[0], p[1], 3.6, 0, TAU); g.fill(); });
    }
    const a = a0 + (a1 - a0) * v; g.globalAlpha = 1; g.fillStyle = WHITE; g.beginPath(); g.arc(cx + Math.cos(a) * (O - 9), cy + Math.sin(a) * (O - 9), 4.5, 0, TAU); g.fill();
  }

  new ResizeObserver(size).observe(canvas);
  document.addEventListener("visibilitychange", wake);
  return {
    get O() { return O; }, get centre() { return [cx, cy]; }, st,
    set(x) {
      const was = st.mode, share = st.share; Object.assign(st, x);
      if (x.mode && x.mode !== was) { st.tiltTo = x.mode === "tailor" ? 0 : 1.2; size(); }
      if ((x.mode && x.mode !== was) || (st.mode === "results" && x.share && String(x.share) !== String(share))) form(st.mode);
      wake();
    },
    face(i, jump) { const n = st.nodes.length; if (!n) return; st.at = i; const want = -i / n * TAU; st.turnTo = st.turn + ((((want - st.turn) % TAU) + TAU * 1.5) % TAU) - Math.PI; if (jump) st.turn = st.turnTo; wake(); },
    drag(da) { st.hold = true; st.turn += da; st.turnTo = st.turn; wake(); const n = st.nodes.length; return n ? ((Math.round(-st.turn / TAU * n) % n) + n) % n : 0; },
    drop() { st.hold = false; wake(); },
    hit(x, y) { let best = null; st.nodes.forEach((_, i) => { const p = place(i / st.nodes.length * TAU + st.turn), d = Math.hypot(p[0] - x, p[1] - y); if (d < 24 && (!best || d < best.d)) best = { i, d }; }); return best?.i ?? null; },
    nod() { gesture = { kind: "nod", at: performance.now() / 1000 }; wake(); },
    shake() { gesture = { kind: "shake", at: performance.now() / 1000 }; wake(); },
    pulse(x = cx, y = cy) { ripple = { x: (x - cx) / R, y: (y - cy) / R, at: performance.now() / 1000 }; wake(); },
    point(p) { pointer = p; if (p) wake(); },
  };
}
