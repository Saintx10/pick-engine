// ART: every match's own abstract poster. Flat shapes cut from the two clubs' colours, placed by a number made from
// their names, so a match always gets the same picture and no two look alike. It says nothing about the pick.
'use strict';
const Art = (() => {
  const seedOf = s => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const rng = s => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const toward = (h, to, k) => { const a = rgb(h), b = rgb(to); return "#" + a.map((v, i) => Math.round(v + (b[i] - v) * k).toString(16).padStart(2, "0")).join(""); };
  const colours = (h, a) => { const H = huesOf(h)[0], A = [...huesOf(a), spare(a), "f2efe6"].find(c => far(c, H) > 95) || "f2efe6"; return [H, A]; };
  const memo = new Map();
  function make(h, a) {
    const r = rng(seedOf(h + "|" + a)), [H, A] = colours(h, a), pick = x => x[Math.floor(r() * x.length)], n = (lo, hi) => Math.round(lo + r() * (hi - lo));
    const dark = lum(H) < .35, h2 = toward(H, dark ? "ffffff" : "14102e", .24), h3 = toward(H, "14102e", .34), a2 = toward(A, lum(A) < .35 ? "ffffff" : "14102e", .24), a3 = toward(A, "14102e", .3), hot = pick(["#ffd84a", "#ff6b5e", "#6a5cff", "#f7f5ff"]);
    // the away side comes in from the right: a disc, a slope, a stack of arches or a quarter
    const side = pick([
      () => `<circle cx="${n(300, 345)}" cy="${n(90, 210)}" r="${n(140, 175)}" fill="#${A}"/>`,
      () => { const x = n(160, 230); return `<path d="M${x} 0H400V300H${x + pick([-90, 90])}Z" fill="#${A}"/>`; },
      () => `<path d="M200 300V150a100 100 0 0 1 200 0V300Z" fill="#${A}"/><path d="M250 300V165a50 50 0 0 1 100 0V300Z" fill="${a2}"/>`,
      () => `<path d="M400 0V300H190A210 210 0 0 1 400 90Z" fill="#${A}"/><path d="M200 0H400V100A200 100 0 0 1 200 0Z" fill="${a2}"/>`])();
    const bits = [
      () => `<circle cx="${n(20, 150)}" cy="${n(20, 280)}" r="${n(50, 95)}" fill="${h2}"/>`,
      () => `<path d="M0 ${n(90, 220)}a${n(100, 160)} ${n(100, 160)} 0 0 1 ${n(120, 200)} 210H0Z" fill="${h3}"/>`,
      () => { const x = n(-10, 60), y = n(-20, 150); return Array.from({length: 5}, (_, i) => `<rect x="${x}" y="${y + i * 26}" width="${n(80, 190)}" height="12" fill="${h2}"/>`).join(""); },
      () => `<path d="M${n(0, 90)} 0h110a110 110 0 0 1-110 110Z" fill="${h2}"/>`,
      () => `<circle cx="${n(250, 380)}" cy="${n(20, 280)}" r="${n(28, 60)}" fill="${a3}"/>`,
      () => `<circle cx="${n(280, 390)}" cy="${n(30, 270)}" r="${n(40, 70)}" fill="none" stroke="${a2}" stroke-width="${n(12, 22)}"/>`];
    const two = [bits[Math.floor(r() * 4)], bits[4 + Math.floor(r() * 2)]], x = n(170, 230);
    const spark = pick([`<circle class="m" cx="${x}" cy="${pick([30, 262])}" r="${n(16, 26)}" fill="${hot}"/>`, `<path class="m" d="M${x - 30} ${pick([0, 250])}h60a30 30 0 0 1-60 0Z" fill="${hot}"/>`, `<rect class="m" x="${x - 9}" y="${pick([-20, 220])}" width="18" height="100" fill="${hot}" transform="rotate(${pick([-30, 30])} ${x} 150)"/>`]);
    return `<svg class="art" viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="400" height="300" fill="#${H}"/>${two[0]()}${side}${two[1]()}${spark}</svg>`;
  }
  // colours can arrive after the first draw, so the pair of colours is part of the key
  return {of: (h, a) => { const k = h + "|" + a + "|" + colours(h, a); if (!memo.has(k)) { if (memo.size > 300) memo.clear(); memo.set(k, make(h, a)); } return memo.get(k); }};
})();
