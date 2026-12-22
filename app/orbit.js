// ORBIT: the day on a dial. Every match is a pair of crests on the ring, in kickoff order. Turn it with a finger (or tap
// a pair, or use the arrow keys) and the match at the top fills the centre: its clock or score, and what to play.
// The inner line is the two clubs' own colours; while a match is played it fills with the minutes.
'use strict';
const Orbit = (() => {
  const el = document.createElement("div"), foot = document.createElement("div"), cv = document.createElement("canvas"), core = document.createElement("button"), g = cv.getContext("2d");
  el.className = "orbit"; foot.className = "reading"; core.className = "core"; el.setAttribute("role", "group"); el.setAttribute("aria-label", "Today's matches, on a dial"); foot.setAttribute("aria-live", "polite"); el.append(cv, core);
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let items = [], nodes = [], at = 0, goal = 0, shown = "", raf = 0, size = 0, step = .7, drag = null, moved = false, hue = null, line = null;
  const idx = () => Math.max(0, Math.min(items.length - 1, Math.round(at)));
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);

  function paint() {
    if (!size) return;
    const c = size / 2, R = c - 30, css = getComputedStyle(document.documentElement), ink = css.getPropertyValue("--ink"), dim = css.getPropertyValue("--faint");
    g.setTransform(cv.width / size, 0, 0, cv.width / size, 0, 0); g.clearRect(0, 0, size, size);
    // the scale turns with the matches; it brightens under the pointer at the top
    const turn = at * step;
    for (let k = 0; k < 120; k++) {
      let a = (k * Math.PI / 60 - turn) % (2 * Math.PI); if (a > Math.PI) a -= 2 * Math.PI; if (a < -Math.PI) a += 2 * Math.PI;
      const near = Math.max(0, 1 - Math.abs(a) / 1.1), s = Math.sin(a), q = -Math.cos(a), len = k % 5 ? 4 : 9;
      g.globalAlpha = .28 + near * .6; g.strokeStyle = near > .4 ? ink : dim; g.lineWidth = 1;
      g.beginPath(); g.moveTo(c + s * (R - len / 2), c + q * (R - len / 2)); g.lineTo(c + s * (R + len / 2), c + q * (R + len / 2)); g.stroke();
    }
    if (hue) {
      const r = R * .77, gap = .05, f = items[idx()]?.part ?? 1;
      for (const [side, col] of [[-1, hue[0]], [1, hue[1]]]) for (const [part, alpha] of [[1, f < 1 ? .22 : 1], [f < 1 ? f : 0, 1]]) {
        if (!part) continue; const a = -Math.PI / 2 + side * gap, b = -Math.PI / 2 + side * (gap + (Math.PI - 2 * gap) * part);
        g.globalAlpha = alpha; g.strokeStyle = `rgb(${col.map(Math.round).join()})`; g.lineWidth = 2; g.lineCap = "round"; g.beginPath(); g.arc(c, c, r, a, b, side < 0); g.stroke();
      }
    }
    g.globalAlpha = 1;
    nodes.forEach((d, i) => {
      // the ring opens a little at the top, so the pair being read stands clear of its neighbours
      const near = i - at, a = near * step + Math.tanh(near * 1.6) * Math.max(0, .52 - step) * 1.5 * Math.max(0, 1 - Math.abs(near) / 7), far = Math.abs(a), big = 1 + .5 * Math.max(0, 1 - Math.abs(near)), hide = far > Math.PI - .12;
      d.style.transform = `translate(${Math.sin(a) * R}px,${-Math.cos(a) * R}px) scale(${big * Math.min(1.08, size / 350)})`;
      d.style.opacity = hide ? 0 : Math.max(items[i].pick ? .55 : .3, 1 - far / 2.2); d.style.visibility = hide ? "hidden" : ""; d.style.zIndex = Math.abs(near) < .5 ? 2 : 1;
    });
  }
  function read(force) {
    const m = items[idx()]; if (!m) return;
    line = m.hue; if (!hue) hue = m.hue;
    if (!force && m.key === shown) return;
    if (shown && m.key !== shown && drag) buzz();
    shown = m.key; core.innerHTML = m.core; foot.innerHTML = m.foot;
    delete core.dataset.match; delete core.dataset.fx; core.dataset[m.open[0]] = m.open[1]; core.setAttribute("aria-label", m.say + ". Open match");
    nodes.forEach((d, i) => { const on = i === idx(); d.tabIndex = on ? 0 : -1; d.setAttribute("aria-current", on); });
  }
  function run() {
    raf = 0; let more = false;
    if (!drag) { const d = goal - at; if (Math.abs(d) > .001 && !calm()) { at += d * .16; more = true; } else at = goal; }
    read();
    if (hue && line) { const off = Math.max(...hue.flatMap((h, i) => h.map((v, j) => Math.abs(v - line[i][j])))); if (off > 1 && !calm()) { hue = hue.map((h, i) => mix(h, line[i], .14)); more = true; } else hue = line; }
    paint(); if (more) wake();
  }
  const wake = () => { if (!raf) raf = requestAnimationFrame(run); };
  const to = i => { goal = Math.max(0, Math.min(items.length - 1, i)); wake(); };
  new ResizeObserver(() => { const w = el.clientWidth; if (!w || w === size) return; size = w; cv.width = cv.height = Math.round(w * Math.min(3, devicePixelRatio || 1)); paint(); }).observe(el);

  // sideways turns it; up and down still scrolls the page
  el.addEventListener("pointerdown", e => { if (e.button || items.length < 2) return; const r = el.getBoundingClientRect(); drag = {x: e.clientX, x0: e.clientX, id: e.pointerId, from: at, v: 0, t: e.timeStamp, way: e.clientY > r.top + r.height * .62 ? -1 : 1}; moved = false; });
  el.addEventListener("pointermove", e => {
    if (!drag || e.pointerId !== drag.id) return;
    if (!moved && Math.abs(e.clientX - drag.x0) < 6) return;
    if (!moved) { moved = true; el.classList.add("held"); el.setPointerCapture(e.pointerId); drag.x0 = e.clientX; }
    const per = drag.way / ((size / 2 - 30) * step), dt = Math.max(1, e.timeStamp - drag.t);
    drag.v = .7 * drag.v + .3 * (-(e.clientX - drag.x) * per / dt); drag.x = e.clientX; drag.t = e.timeStamp;
    at = Math.max(-.35, Math.min(items.length - .65, drag.from - (e.clientX - drag.x0) * per)); wake();
  });
  const drop = () => { if (!drag) return; const v = drag.v; drag = null; el.classList.remove("held"); if (moved) to(Math.round(at + v * 220)); };
  el.addEventListener("pointerup", drop); el.addEventListener("pointercancel", drop);
  el.addEventListener("click", e => {
    if (moved) { moved = false; e.stopPropagation(); return; }
    const d = e.target.closest(".node"); if (!d) return;
    const i = nodes.indexOf(d); if (i !== idx()) { e.stopPropagation(); to(i); } else { e.stopPropagation(); core.click(); }
  });
  el.addEventListener("keydown", e => { const k = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (!k || !items.length) return; e.preventDefault(); to(idx() + k); if (document.activeElement?.classList.contains("node")) setTimeout(() => nodes[Math.round(goal)]?.focus({preventScroll: true}), 60); });

  return {
    el, foot, held: () => !!drag && moved,
    // items: [{key, crests, core, foot, open: [attr, value], hue: [[r,g,b],[r,g,b]], part: 0..1, cls, pick, say}]
    set(list, first) {
      const same = list.length === items.length && list.every((m, i) => m.key === items[i].key), was = items[Math.round(goal)]?.key;
      items = list; el.classList.toggle("load", !list.length); core.hidden = !list.length;
      if (!list.length) { nodes.forEach(d => d.remove()); nodes = []; hue = null; shown = ""; foot.innerHTML = ""; paint(); return; }
      step = Math.min(.72, Math.max(.4, 2 * Math.PI / list.length));
      if (!same) {
        nodes.forEach(d => d.remove());
        nodes = list.map(m => { const d = document.createElement("button"); d.innerHTML = m.crests; el.append(d); return d; });
        const i = Math.max(0, list.findIndex(m => m.key === (was || first))); goal = i; if (!was || calm()) at = calm() || list.length < 3 ? i : Math.max(0, i - 1.5); else at = i;
      }
      nodes.forEach((d, i) => { d.className = "node " + list[i].cls; d.setAttribute("aria-label", list[i].say); if (same && d.dataset.c !== list[i].crests) d.innerHTML = list[i].crests; d.dataset.c = list[i].crests; });
      read(true); wake();
    }
  };
})();
