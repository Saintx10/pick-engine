'use strict';
// ------------------------------------------------------------ THE BRAIN, drawn (18 Dec 2026)
// No words. Tonight's matches orbit the box; futures stream out of it to each one (every match is played out
// 60,000 times). A match's square shows how sure it is (size) and how it stands (colour). Tap one: its field of
// scorelines opens, futures rain into the scores they produced, and the score THE MACHINE chose is lit. Drag to
// spin. It reads only what the app already holds (the board); it decides nothing.
const Brain = (() => {
  const el = document.createElement("div"); el.className = "brain"; el.setAttribute("aria-label", "The brain at work: tap a match to open its scores");
  const cv = document.createElement("canvas"); el.appendChild(cv);
  const ctx = cv.getContext("2d");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let W = 0, H = 0, dpr = 1, C = {}, cAt = 0, nodes = [], parts = [], rain = [], waves = [], rot = 0, vel = 0, focus = null, fT = 0,
    down = null, last = 0, raf = 0, imgs = {}, born = performance.now();
  const BASE = calm ? 0.0004 : 0.0016;

  // ------------------------------------------------ the data: one node per published pick
  const fact = k => { let f = 1; for (let i = 2; i <= k; i++) f *= i; return f; };
  const pois = (k, l) => Math.exp(-l) * Math.pow(l, k) / fact(k);
  function update(picks) {
    const old = new Map(nodes.map(x => [x.id, x]));
    nodes = picks.map((p, i) => {
      const lam = Array.isArray(p.lam) && p.lam.length === 2 ? p.lam.map(Number) : [1.4, 1.1];
      const sc = (typeof scoreOf === "function" ? scoreOf(p).score : "") || "";
      const r = typeof reads === "function" ? reads(lam[0], lam[1], p.home, p.away, p.reads) : null;
      const n = old.get(p.fixture_id) || {glow: 0, born: performance.now() + i * 60};
      return Object.assign(n, {id: p.fixture_id, i, p: Number(p.p) || (typeof chance === "function" ? chance(p) : null) || 0.7,
        s: st(p), how: how(p), lam, pick: sc.split("-").map(Number), live: (p.score || "").split("-").map(Number),
        o: r ? r.o.map(x => x.p) : null, hl: p.home_logo, al: p.away_logo});
    });
    if (focus && !nodes.some(x => x.id === focus.id)) focus = null;
  }
  const img = u => { if (!u) return null; if (!imgs[u]) { const m = new Image(); m.src = u; m.onerror = () => { imgs[u].bad = true; }; imgs[u] = m; } return imgs[u].bad ? null : imgs[u]; };

  // ------------------------------------------------ size and colour
  function resize() {
    const r = el.getBoundingClientRect(); if (!r.width) return false;
    dpr = Math.min(2, window.devicePixelRatio || 1);
    if (Math.round(r.width * dpr) !== cv.width || Math.round(r.height * dpr) !== cv.height) {
      cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr);
    }
    W = r.width; H = r.height; return true;
  }
  function colours() {
    const s = getComputedStyle(document.documentElement), g = k => s.getPropertyValue(k).trim();
    C = {bg: g("--bg"), ink: g("--ink"), dim: g("--dim"), mute: g("--mute"), line: g("--line"), line2: g("--line2"), acc: g("--acc"), acct: g("--acc-t"),
      win: g("--win"), lose: g("--lose"), void: g("--void"), l: g("--mark-l"), r: g("--mark-r"), light: document.documentElement.dataset.theme === "light"};
  }
  const alpha = (c, a) => `color-mix(in srgb, ${c} ${Math.round(a * 100)}%, transparent)`;
  const ease = t => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3);

  // ------------------------------------------------ geometry
  const center = () => [W / 2, H * 0.46];
  const box = () => Math.min(W, H) * 0.085;
  function place(n, N) {
    // up to 10 matches share one ring; more than that, every second one rides an inner ring turning the other way
    const [cx, cy] = center(), two = N > 10, inner = two && n.i % 2 === 1;
    const k = two ? Math.floor(n.i / 2) : n.i, M = two ? (inner ? Math.floor(N / 2) : Math.ceil(N / 2)) : N;
    const a = rot * (inner ? -1.3 : 1) + (k / Math.max(1, M)) * Math.PI * 2 + (inner ? 0.4 : 0);
    const rx = W * (inner ? 0.27 : 0.41), ry = H * (inner ? 0.12 : 0.19);
    const z = Math.sin(a);
    n.x = cx + rx * Math.cos(a); n.y = cy + ry * z * 0.95 + (inner ? 6 : 14); n.z = z; n.sc = 0.62 + 0.38 * (z + 1) / 2;
  }
  const nodeCol = n => n.how === "win" ? C.win : n.how === "lose" ? C.lose : n.how === "void" ? C.void : n.s === "in" ? C.acct : C.ink;

  // ------------------------------------------------ drawing: the orbit
  function cube(x, y, s, t, a) {
    ctx.globalAlpha = a;
    const h = s * 0.58, bob = calm ? 0 : Math.sin(t / 900) * s * 0.06; y += bob;
    const top = [[x, y - h * 2], [x + s, y - h], [x, y], [x - s, y - h]];
    const poly = (pts, col) => { ctx.beginPath(); pts.forEach(([px, py], i) => i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)); ctx.closePath(); ctx.fillStyle = col; ctx.fill(); };
    poly([[x - s, y - h], [x, y], [x, y + s * 1.15], [x - s, y - h + s * 1.15]], C.l);
    poly([[x + s, y - h], [x, y], [x, y + s * 1.15], [x + s, y - h + s * 1.15]], C.r);
    poly(top, C.acc);
    // the lens on the top face, and a pixel inside it that thinks
    ctx.beginPath(); ctx.ellipse(x, y - h, s * 0.24, s * 0.14, 0, 0, Math.PI * 2); ctx.fillStyle = C.bg; ctx.fill();
    if (!calm && Math.floor(t / 380) % 3) { ctx.fillStyle = C.acc; ctx.fillRect(x - 1.5, y - h - 1.5, 3, 3); }
    ctx.globalAlpha = 1;
    return [x, y - h];
  }
  function grid(t, a) {
    const step = 22, off = (rot * 40) % step;
    ctx.fillStyle = alpha(C.mute, 0.35 * a);
    for (let gx = -step + off; gx < W + step; gx += step)
      for (let gy = 8; gy < H; gy += step) { const d = Math.hypot(gx - W / 2, gy - H * 0.46) / (W * 0.62); if (d < 1) ctx.fillRect(gx, gy, 1, 1); }
    void t;
  }
  function drawNode(n, t, a) {
    const g = Math.max(0, n.glow), sz = (4 + 8 * Math.max(0, Math.min(1, (n.p - 0.5) / 0.4))) * n.sc, col = nodeCol(n);
    const life = ease((t - n.born) / 700); if (life <= 0) return;
    ctx.globalAlpha = a * life * (0.35 + 0.65 * (n.z + 1) / 2);
    if (n.s === "in" && !calm) { const k = (t % 1400) / 1400; ctx.strokeStyle = alpha(C.acct, 1 - k); ctx.lineWidth = 1; const r = sz + 4 + k * 12; ctx.strokeRect(n.x - r / 2 - sz / 2, n.y - r / 2 - sz / 2, sz + r, sz + r); }
    if (g > 0.02) { ctx.fillStyle = alpha(col, 0.22 * g); const r = sz + 10 * g; ctx.fillRect(n.x - r, n.y - r, r * 2, r * 2); }
    ctx.fillStyle = col;
    if (n.how) ctx.fillRect(n.x - sz / 2, n.y - sz / 2, sz, sz);
    else { ctx.strokeStyle = col; ctx.lineWidth = 1.3; ctx.strokeRect(n.x - sz / 2 + 0.5, n.y - sz / 2 + 0.5, sz - 1, sz - 1); ctx.fillRect(n.x - 1, n.y - 1, 2, 2); }
    ctx.globalAlpha = 1;
  }
  function spawn(tip, t) {
    if (!nodes.length || parts.length > 160) return;
    const n = nodes[Math.floor(Math.random() * nodes.length)];
    parts.push({n, x0: tip[0], y0: tip[1], t0: t, d: 900 + Math.random() * 900, bend: (Math.random() - 0.5) * W * 0.5, hot: Math.random() < 0.12});
  }
  function orbit(t, dt, a) {
    grid(t, a);
    const [cx, cy] = center(), s = box(), N = nodes.length;
    nodes.forEach(n => { place(n, N); n.glow *= 0.94; });
    const back = nodes.filter(n => n.z < 0).sort((x, y) => x.z - y.z), front = nodes.filter(n => n.z >= 0).sort((x, y) => x.z - y.z);
    // the orbit's own path, faint
    ctx.strokeStyle = alpha(C.line2, a); ctx.lineWidth = 1; ctx.setLineDash([2, 5]);
    ctx.beginPath(); ctx.ellipse(cx, cy + 14, W * 0.41, H * 0.19 * 0.95, 0, 0, Math.PI * 2); ctx.stroke();
    if (N > 10) { ctx.beginPath(); ctx.ellipse(cx, cy + 6, W * 0.27, H * 0.12 * 0.95, 0, 0, Math.PI * 2); ctx.stroke(); }
    ctx.setLineDash([]);
    back.forEach(n => drawNode(n, t, a));
    // waves: the box thinking out loud, in squares
    if (!calm && (!waves.length || t - waves.at(-1).t0 > 2600)) waves.push({t0: t});
    waves = waves.filter(w => t - w.t0 < 2400);
    waves.forEach(w => { const k = (t - w.t0) / 2400, r = s * (1.2 + k * 5.5); ctx.strokeStyle = alpha(C.acct, (1 - k) * 0.35 * a); ctx.lineWidth = 1;
      ctx.save(); ctx.translate(cx, cy); ctx.rotate(Math.PI / 4 + k * 0.6); ctx.scale(1, 0.55); ctx.strokeRect(-r / 2, -r / 2, r, r); ctx.restore(); });
    const tip = cube(cx, cy, s, t, a);
    // futures, streaming out of the lens
    if (!calm) for (let i = 0; i < Math.min(4, Math.ceil(dt / 16) * 2); i++) spawn(tip, t);
    parts = parts.filter(p => {
      const k = (t - p.t0) / p.d; if (k >= 1) { p.n.glow = 1; return false; }
      const e = ease(k), mx = (p.x0 + p.n.x) / 2 + p.bend * (1 - Math.abs(p.n.z) * 0.5), my = Math.min(p.y0, p.n.y) - H * 0.16;
      const x = (1 - e) * (1 - e) * p.x0 + 2 * (1 - e) * e * mx + e * e * p.n.x, y = (1 - e) * (1 - e) * p.y0 + 2 * (1 - e) * e * my + e * e * p.n.y;
      ctx.fillStyle = alpha(p.hot ? C.acct : C.ink, (p.hot ? 0.9 : 0.55) * Math.sin(Math.PI * k) * a);
      ctx.fillRect(x - 0.9, y - 0.9, 1.8, 1.8);
      return true;
    });
    front.forEach(n => drawNode(n, t, a));
    if (!N) { // no board yet: the box waits, and its futures go nowhere
      ctx.fillStyle = alpha(C.mute, 0.6 * a); for (let i = 0; i < 12; i++) { const an = t / 4000 + i / 12 * Math.PI * 2; ctx.fillRect(cx + Math.cos(an) * W * 0.41 - 1, cy + 14 + Math.sin(an) * H * 0.18 - 1, 2, 2); }
    }
  }

  // ------------------------------------------------ drawing: one match's field of scores
  function field(t, a) {
    const n = focus; if (!n) return;
    const G = 6, size = Math.min(W * 0.66, H * 0.62), c = size / G, gx = (W - size) / 2 + c * 0.35, gy = H * 0.12;
    const P = [], [lh, la] = n.lam; let mx = 0;
    for (let h = 0; h < G; h++) for (let w = 0; w < G; w++) { const v = pois(h, lh) * pois(w, la); P.push(v); mx = Math.max(mx, v); }
    n.cells = n.cells || new Float32Array(G * G);
    // crests: the home side owns the rows, the away side the columns
    const hi = img(n.hl), ai = img(n.al), cs = Math.min(22, c * 0.55);
    ctx.globalAlpha = a;
    if (hi && hi.complete && hi.naturalWidth) ctx.drawImage(hi, gx - cs - 10, gy - cs - 8, cs, cs);
    if (ai && ai.complete && ai.naturalWidth) ctx.drawImage(ai, gx + size - cs, gy - cs - 8, cs, cs);
    // axis ticks: more marks, more goals
    ctx.fillStyle = alpha(C.mute, a);
    for (let i = 0; i < G; i++) { for (let j = 0; j < i; j++) { ctx.fillRect(gx - 8 - j * 3, gy + i * c + c / 2 - 1, 1.5, 2); ctx.fillRect(gx + i * c + c / 2 - j * 3 + (i - 1) * 1.5, gy + size + 6, 2, 1.5); } }
    for (let h = 0; h < G; h++) for (let w = 0; w < G; w++) {
      const k = h * G + w, v = P[k] / mx, life = ease((t - n.open - (h + w) * 35) / 500) * a, x = gx + w * c, y = gy + h * c;
      ctx.strokeStyle = alpha(C.line2, life); ctx.lineWidth = 1; ctx.strokeRect(x + 1.5, y + 1.5, c - 3, c - 3);
      const fill = Math.sqrt(v) * (c - 8) * life + n.cells[k] * 3, chosen = n.pick[0] === h && n.pick[1] === w;
      n.cells[k] *= 0.9;
      ctx.fillStyle = chosen ? C.acc : alpha(C.ink, 0.18 + 0.6 * v);
      ctx.fillRect(x + c / 2 - fill / 2, y + c / 2 - fill / 2, fill, fill);
      if (chosen && life > 0.5) { const pk = calm ? 0 : (Math.sin(t / 260) + 1) / 2; ctx.strokeStyle = alpha(C.acct, 0.6 + 0.4 * pk); ctx.lineWidth = 1.5; ctx.strokeRect(x + 0.75 - pk * 2, y + 0.75 - pk * 2, c - 1.5 + pk * 4, c - 1.5 + pk * 4); }
      if (n.live[0] === h && n.live[1] === w && n.s !== "") { ctx.strokeStyle = nodeCol(n); ctx.lineWidth = 1; ctx.beginPath();
        ctx.moveTo(x + c / 2, y - 3); ctx.lineTo(x + c / 2, y + c + 3); ctx.moveTo(x - 3, y + c / 2); ctx.lineTo(x + c + 3, y + c / 2); ctx.stroke(); }
    }
    // futures rain into the scores they make
    if (!calm && fT > 0.6) for (let i = 0; i < 3; i++) {
      let r = Math.random() * P.reduce((s, v) => s + v, 0), k = 0; while (k < P.length - 1 && (r -= P[k]) > 0) k++;
      rain.push({k, x: gx + (k % G) * c + c / 2 + (Math.random() - 0.5) * c * 0.5, y: gy - 10 - Math.random() * 30, ty: gy + Math.floor(k / G) * c + c / 2, v: 0});
    }
    rain = rain.filter(d => { d.v += 0.35; d.y += d.v; if (d.y >= d.ty) { n.cells[d.k] = Math.min(4, n.cells[d.k] + 0.6); return false; }
      ctx.fillStyle = alpha(n.pick[0] * G + n.pick[1] === d.k ? C.acct : C.ink, 0.7 * a); ctx.fillRect(d.x - 1, d.y - 1, 2, 3); return true; });
    // home, draw, away: one bar, the side it leans to lit
    if (n.o) {
      const by = gy + size + 30, bw = size, mxo = Math.max(...n.o); let x = gx;
      n.o.forEach((v, i) => { const w = bw * v * ease((t - n.open - 300) / 600); ctx.fillStyle = v === mxo ? C.acct : alpha(C.ink, 0.25 + i * 0.1); ctx.fillRect(x, by, Math.max(0, w - 3), 6); x += w; });
    }
    ctx.globalAlpha = 1;
  }

  // ------------------------------------------------ the loop
  function frame(t) {
    raf = 0;
    if (!el.isConnected || !el.offsetParent || document.hidden) return;
    if (!resize()) return;
    if (t - cAt > 1000) { colours(); cAt = t; }
    const dt = Math.min(64, t - (last || t)); last = t;
    if (!down) { vel += (BASE - vel) * 0.03; rot += vel * dt / 16; }
    fT += ((focus ? 1 : 0) - fT) * (calm ? 1 : 0.12);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    if (fT < 0.99) orbit(t, dt, 1 - fT);
    if (fT > 0.01) field(t, fT);
    if (!focus && fT < 0.01) { rain = []; }
    loop();
  }
  const loop = () => { if (!raf) raf = requestAnimationFrame(frame); };

  // ------------------------------------------------ touch: drag spins, a tap opens or closes a match
  el.addEventListener("pointerdown", e => { down = {x: e.clientX, y: e.clientY, t: performance.now(), r: rot, moved: false}; });
  el.addEventListener("pointermove", e => {
    if (!down) return;
    const dx = e.clientX - down.x;
    if (Math.abs(dx) > 6 && Math.abs(dx) > Math.abs(e.clientY - down.y)) { down.moved = true; if (!focus) { const nr = down.r + dx * 0.008; vel = (nr - rot) * 0.6; rot = nr; } }
  });
  const up = e => {
    if (!down) return;
    const d = down; down = null;
    if (d.moved || performance.now() - d.t > 600) return;
    const r = el.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    if (focus) { focus = null; buzzB(); return; }
    let best = null, bd = 30;
    nodes.forEach(n => { const dd = Math.hypot(n.x - x, n.y - y) - n.z * 4; if (dd < bd) { bd = dd; best = n; } });
    if (best) { focus = best; best.open = performance.now(); best.cells = null; rain = []; buzzB(); }
    else { const [cx, cy] = center(); if (Math.hypot(cx - x, cy - y) < box() * 2) { vel += 0.05; for (let i = 0; i < 40; i++) spawn([cx, cy - box() * 0.6], performance.now() - Math.random() * 300); buzzB(); } }
  };
  el.addEventListener("pointerup", up); el.addEventListener("pointercancel", () => { down = null; });
  const buzzB = () => { try { navigator.vibrate?.(8); } catch {} };
  document.addEventListener("visibilitychange", () => { last = 0; loop(); });
  new ResizeObserver(() => loop()).observe(el);

  return {el, update, wake: () => { last = 0; loop(); }, close: () => { focus = null; }, isOpen: () => !!focus};
})();

// ------------------------------------------------------------ THE LOOP, drawn: how the brain bends toward the truth
// What it said (across) against what landed (up). The diagonal is the truth. Slide from "said" to "bent": every
// band moves by the strategist's correction, and the gaps to the diagonal shrink. No numbers (Admin rule 5).
const Loop = (() => {
  let el = null, cv, ctx, data = [], m = 0, target = 1, raf = 0, W = 0, H = 0, dpr = 1, born = 0, intro = true;
  function mount(slot, curve, slider) {
    data = curve || []; if (!slot) return;
    if (!el) {
      el = document.createElement("div"); el.className = "loop"; cv = document.createElement("canvas"); el.appendChild(cv); ctx = cv.getContext("2d");
      let drag = false;
      const at = e => { intro = false; const r = el.getBoundingClientRect(); target = m = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)); const s = document.getElementById("loopm"); if (s) s.value = Math.round(m * 100); kick(); };
      el.addEventListener("pointerdown", e => { drag = true; el.setPointerCapture?.(e.pointerId); at(e); });
      el.addEventListener("pointermove", e => drag && at(e));
      el.addEventListener("pointerup", () => { drag = false; }); el.addEventListener("pointercancel", () => { drag = false; });
      new ResizeObserver(() => kick()).observe(el);
      born = performance.now(); m = 0; target = 1; intro = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    }
    slot.replaceWith(el);
    if (slider) { slider.value = Math.round(target * 100); slider.oninput = () => { intro = false; target = m = slider.value / 100; kick(); }; }
    kick();
  }
  const kick = () => { if (!raf) raf = requestAnimationFrame(draw); };
  function draw(t) {
    raf = 0; if (!el?.isConnected || !el.offsetParent) return;
    const r = el.getBoundingClientRect(); dpr = Math.min(2, devicePixelRatio || 1);
    if (Math.round(r.width * dpr) !== cv.width) { cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr); }
    W = r.width; H = r.height;
    const s = getComputedStyle(document.documentElement), g = k => s.getPropertyValue(k).trim();
    const ink = g("--ink"), line = g("--line"), line2 = g("--line2"), acc = g("--acc-t"), win = g("--win"), lose = g("--lose"), mute = g("--mute");
    // the first look plays the bend once, slowly; after that it follows the finger
    if (intro) { const k = Math.min(1, Math.max(0, (t - born - 500) / 2200)); m = 1 - Math.pow(1 - k, 3); if (k >= 1) intro = false; }
    else m += (target - m) * 0.2;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    const lo = 0.4, hi = 1, pad = 18, X = v => pad + (v - lo) / (hi - lo) * (W - pad * 2), Y = v => H - pad - (v - lo) / (hi - lo) * (H - pad * 2);
    ctx.strokeStyle = line; ctx.lineWidth = 1;
    for (let v = 0.5; v < 1; v += 0.1) { ctx.beginPath(); ctx.moveTo(X(v), pad); ctx.lineTo(X(v), H - pad); ctx.moveTo(pad, Y(v)); ctx.lineTo(W - pad, Y(v)); ctx.stroke(); }
    ctx.strokeStyle = line2; ctx.setLineDash([3, 4]); ctx.beginPath(); ctx.moveTo(X(lo), Y(lo)); ctx.lineTo(X(hi), Y(hi)); ctx.stroke(); ctx.setLineDash([]);
    const pts = data.map(b => ({x: b.said + (b.fixed - b.said) * m, y: b.landed, n: b.n}));
    pts.forEach(p => { ctx.strokeStyle = p.x > p.y ? lose : win; ctx.globalAlpha = 0.7; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(X(p.x), Y(p.y)); ctx.lineTo(X(p.x), Y(p.x)); ctx.stroke(); });
    ctx.globalAlpha = 1; ctx.strokeStyle = acc; ctx.lineWidth = 1.5; ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(X(p.x), Y(p.y)) : ctx.moveTo(X(p.x), Y(p.y))); ctx.stroke();
    const mxn = Math.max(1, ...pts.map(p => p.n));
    pts.forEach(p => { const z = 4 + 10 * Math.sqrt(p.n / mxn); ctx.fillStyle = ink; ctx.fillRect(X(p.x) - z / 2, Y(p.y) - z / 2, z, z); });
    if (!pts.length) { ctx.fillStyle = mute; ctx.fillRect(W / 2 - 2, H / 2 - 2, 4, 4); }
    if (intro || Math.abs(target - m) > 0.002) kick();
  }
  return {mount};
})();
