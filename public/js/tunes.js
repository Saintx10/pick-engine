// THE MUSIC, WRITTEN: 4,096 quiet pieces, each from its own number and always the same one. A key, chords that sit well together, a small melody that
// keeps to them, and one of eight moods. Nothing is downloaded, and nobody else's music is in it. js/sound.js plays them.
export const MANY = 4096;
export const MOODS = {
  drift: ["Drift", "Slow bells"], keys: ["Late keys", "Warm keys, a soft drum"], rain: ["Rain", "Rain on a window"], thumb: ["Thumb piano", "Light and dry"],
  sea: ["Sea", "Almost nothing"], orbit: ["Orbit", "Turning, like the globe"], dusk: ["Dusk", "One long voice"], porch: ["Porch", "Strings, picked slowly"],
};
const IDS = Object.keys(MOODS), FIRST = "Quiet Slow Paper Silver Amber Velvet Distant Hidden Early Late Golden Faded Gentle Hollow Little Lonely Lunar Misty Open Pale Patient Secret Silent Sleepy Soft Southern Still Tender Warm Wide Winter Summer Northern Empty Floating Drifting Blue Copper Coral Cotton Crystal Dusty Evening Midnight Morning Sunday Hazy Honey Indigo Ivory Jade Lazy Lemon Linen Marble Mellow Olive Pearl Plum Rose Sandy Violet Weightless Woven".split(" "),
  LAST = "harbour window lantern river garden balcony island station rooftop meadow orbit letter mirror tide valley market courtyard corridor lagoon compass kite feather ember echo horizon hammock bicycle bridge candle canoe cloud comet dune ferry field firefly forest hallway hill lake lamp library moon mountain ocean orchard palm path pavement pier planet pocket porch postcard rain road sail shadow shore sky staircase street sunrise veranda".split(" ");
export const moodOf = (n) => (n ? IDS[n % 8] : "drift"), nameOf = (n) => (n ? `${FIRST[Math.floor(n / 64)]} ${LAST[(n * 37) % 64]}` : "The first one");

const dice = (n) => { let a = Math.imul(n + 1, 2654435761) >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
// chords, counted from the key: where each stands and what is on it. Every note of them belongs to the key.
const C = { I: [0, 4, 7, 11, 14], ii: [2, 5, 9, 12, 16], iii: [4, 7, 11, 14], IV: [5, 9, 12, 16, 19], V: [7, 12, 14, 17, 21], vi: [9, 12, 16, 19, 23] };
const WAYS = ["I vi IV V", "ii V I vi", "IV iii ii I", "I IV I IV", "vi IV I V", "IV V iii vi", "vi ii IV I", "ii I IV vi", "I iii IV V", "IV I ii vi", "vi iii IV I", "ii iii IV I", "I ii vi IV", "IV vi ii V", "vi V IV I", "I V ii IV"].map((w) => w.split(" "));
const hz = (m) => 440 * 2 ** ((m - 69) / 12), near = (pc, m) => { let x = pc; while (x < m - 6) x += 12; while (x > m + 5) x -= 12; return x; };
// how often each half beat of two bars is chosen for a melody: on the beat first
const LIKELY = [9, 1, 3, 4, 6, 1, 5, 2, 8, 1, 3, 4, 5, 1, 3, 2];

export function tune(n) {
  const r = dice(n), one = (l) => l[Math.floor(r() * l.length)], some = (a, b) => a + r() * (b - a), maybe = (p) => r() < p, mood = moodOf(n), key = Math.floor(r() * 12);
  const a = one(WAYS), b = maybe(.5) ? one(WAYS) : [a[0], a[1], ...one(WAYS).slice(2)], calm = mood === "sea" || mood === "rain";
  // the notes held under everything: each moves as little as it can from the chord before
  let mid = 58 + r() * 5, last = null; const chords = [...a, ...b].map((k) => {
    const pcs = C[k].map((x) => (x + key) % 12), up = pcs.slice(1).map((pc, i) => near(pc, last ? .65 * (mid + i * 4 - 5) + .35 * last[i % last.length] : mid + i * 4 - 5)).sort((x, y) => x - y).filter((x, i, l) => !i || x - l[i - 1] > 1); last = up;
    return { pcs, bass: near(pcs[0], 38), up };
  });
  const scale = [0, 2, 4, 7, 9].map((x) => (x + key) % 12), top = { drift: 76, keys: 70, rain: 80, thumb: 76, sea: 74, orbit: 74, dusk: 68, porch: 66 }[mood];
  // a small figure, said again over each chord and bent to fit it
  const figure = (many) => { const at = new Set(); for (let i = 0; i < 60 && at.size < many; i++) { let x = r() * LIKELY.reduce((p, q) => p + q, 0), j = 0; while ((x -= LIKELY[j]) > 0) j++; at.add(j); } let y = Math.floor(some(-3, 4)); return [...at].sort((p, q) => p - q).map((h) => { y += one([-2, -1, -1, 0, 1, 1, 2]); y = Math.max(-5, Math.min(6, y)); return [h, y]; }); };
  const fit = (y, c, strong) => { const own = c.pcs, ok = (pc) => own.includes(pc) || (!strong && scale.includes(pc) && !own.some((q) => (pc - q + 12) % 12 === 1 || (q - pc + 12) % 12 === 1)), at = Math.round(top + y * 2); for (let d = 0; d < 7; d++) for (const m of [at - d, at + d]) if (ok(((m % 12) + 12) % 12)) return m; return at; };
  const many = { drift: 3, keys: 5, rain: 2, thumb: 6, sea: 1, orbit: 0, dusk: 3, porch: 2 }[mood], A = figure(many + (maybe(.5) ? 1 : 0)), B = figure(Math.max(1, many - 1));
  const turn = one([[1, 3, 4, 2, 3, 4, 2, 3], [1, 2, 3, 4, 3, 2, 3, 4], [4, 3, 2, 1, 2, 3, 2, 3], [1, 4, 2, 3, 1, 4, 3, 2]]), pick = one([[0, 2, 3, 2, 1, 2, 3, 2], [0, 1, 2, 3, 2, 1, 2, 1], [0, 3, 1, 2, 3, 2, 1, 2]]);
  const notes = chords.map((c, i) => {
    const out = [], of = (k) => c.up[k % c.up.length];
    if (mood === "orbit") for (let h = 0; h < 32; h++) if (h % 8 !== 7 || i % 2) out.push([h, of(turn[h % 8]) + 12]);
    if (mood === "porch") for (let h = 0; h < 32; h++) if (h % 16 < 14) out.push([h, of(pick[h % 8])]);
    if (many) for (const [f, from] of [[A, 0], [i % 4 === 3 ? [] : i % 2 ? B : A, 16]]) for (const [h, y] of calm && from && i % 2 ? [] : f) out.push([h + from, fit(y, c, h % 4 === 0)]);
    return out;
  });
  const every = (k, o = 0) => Array.from({ length: Math.ceil((32 - o) / k) }, (_, i) => o + i * k), bars = (l) => every(8).flatMap((o) => l.map((x) => x + o));
  const drum = mood === "keys" ? { kick: bars(one([[0, 5], [0, 3], [0]])), brush: bars(one([[4], [2, 6]])), shake: every(maybe(.5) ? 1 : 2) } : mood === "thumb" ? { kick: bars(one([[0], [0, 6]])), shake: every(one([1, 2])) } : mood === "orbit" && maybe(.5) ? { kick: every(8) } : mood === "porch" && maybe(.4) ? { shake: every(2, 1) } : {};
  const beat = { drift: some(.58, .72), keys: some(.66, .8), rain: some(.76, .95), thumb: some(.54, .66), sea: some(.9, 1.1), orbit: some(.5, .62), dusk: some(.7, .86), porch: some(.58, .72) }[mood];
  return { n, name: nameOf(n), mood, beat, chords: chords.map((c) => [hz(c.bass), ...c.up.map(hz)]), notes: notes.map((l) => l.map(([h, m]) => [h, hz(m)])),
    bass: { drift: every(8), keys: bars(one([[0, 5], [0, 3, 6], [0, 6]])), rain: [0], thumb: bars(one([[0, 3], [0, 6]])), sea: [0], orbit: every(8), dusk: every(16), porch: every(8) }[mood], ...drum,
    voice: { drift: "bell", keys: "keys", rain: maybe(.5) ? "glass" : "bell", thumb: "thumb", sea: "glass", orbit: maybe(.5) ? "bell" : "keys", dusk: "breath", porch: "string" }[mood],
    air: mood === "rain" ? "rain" : mood === "sea" ? "sea" : mood === "keys" && maybe(.6) ? "dust" : "", swing: mood === "keys" ? some(.08, .2) : 0,
    cut: { drift: some(2000, 2600), keys: some(1500, 2000), rain: some(1700, 2300), thumb: some(2600, 3200), sea: some(1200, 1700), orbit: some(2100, 2700), dusk: some(1500, 2100), porch: some(2200, 2800) }[mood],
    room: { drift: .5, keys: .3, rain: .55, thumb: .3, sea: .75, orbit: .55, dusk: .65, porch: .35 }[mood], pad: { drift: 1, keys: .7, rain: 1, thumb: .5, sea: 1.3, orbit: .8, dusk: .8, porch: .45 }[mood] };
}
