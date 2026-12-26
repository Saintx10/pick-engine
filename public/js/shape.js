// A BET, DRAWN. One small language for every pick, so the eye reads it before the words do.
//   how many      shapes stacked against a line: over breaks through it, under stays beneath
//   what          ball = goal, quarter = corner, card = booking, target = shot on target, wedge = shot, cross = foul
//   who wins      two circles that cross: home on the left, away on the right, the draw is where they meet
//   whose         home leans left, away leans right
//   which half    that half of the space is shaded
// Solid means it lands. A missed pick goes hollow.

const f = (n) => +n.toFixed(2);

const UNIT = {
  goals: (x, y, s, k) => `<circle ${k} cx="${f(x + s / 2)}" cy="${f(y + s / 2)}" r="${f(s * .47)}"/>`,
  corners: (x, y, s, k) => { const g = s * .04, r = s - 2 * g; return `<path ${k} d="M${f(x + g)} ${f(y + s - g)}v${f(-r)}a${f(r)} ${f(r)} 0 0 1 ${f(r)} ${f(r)}z"/>`; },
  cards: (x, y, s, k) => `<rect ${k} x="${f(x + s * .19)}" y="${f(y + s * .05)}" width="${f(s * .62)}" height="${f(s * .9)}"/>`,
  sot: (x, y, s, k) => `<path ${k} fill-rule="evenodd" d="${ring(x + s / 2, y + s / 2, s * .46)}${ring(x + s / 2, y + s / 2, s * .28)}${ring(x + s / 2, y + s / 2, s * .13)}"/>`,
  shots: (x, y, s, k) => `<path ${k} d="M${f(x + s * .1)} ${f(y + s * .08)}L${f(x + s * .94)} ${f(y + s / 2)}L${f(x + s * .1)} ${f(y + s * .92)}z"/>`,
  fouls: (x, y, s, k) => { const a = s * .3, b = s * .08; return `<path ${k} d="M${f(x + a + b)} ${f(y + b)}h${f(s - 2 * a - 2 * b)}v${f(a)}h${f(a)}v${f(s - 2 * a - 2 * b)}h${f(-a)}v${f(a)}h${f(-(s - 2 * a - 2 * b))}v${f(-a)}h${f(-a)}v${f(-(s - 2 * a - 2 * b))}h${f(a)}z"/>`; },
};
const ring = (x, y, r) => `M${f(x - r)} ${f(y)}a${f(r)} ${f(r)} 0 1 0 ${f(2 * r)} 0a${f(r)} ${f(r)} 0 1 0 ${f(-2 * r)} 0z`;
const disc = (x, y, r, c, i) => `<circle class="${c}" style="--i:${i}" cx="${x}" cy="${y}" r="${r}"/>`;

export function read(bet) {
  const half = /^h1_|^more_h1/.test(bet) ? 1 : /^h2_|^more_h2/.test(bet) ? 2 : 0, b = bet.replace(/^h[12]_/, "");
  const n = b.match(/^(?:(home|away)_?)?(goals|corners|cards|shots|sot|fouls)?_?(over|under)(\d+)$/);
  if (n) return { half, side: n[1] || "", kind: n[2] || "goals", way: n[3], line: +(n[4].slice(0, -1) + "." + n[4].slice(-1)) };
  return { half, kind: /corners/.test(b) ? "corners" : /both|goal|more|first|not_both/.test(b) ? "goals" : "result", way: b, side: /home/.test(b) ? "home" : /away/.test(b) ? "away" : "" };
}

function count({ kind, way, line, side }) {
  const n = Math.floor(line), all = n + 1, cols = all <= 2 ? 1 : Math.ceil(Math.sqrt(all)), rows = Math.ceil(all / cols);
  const s = Math.min(100 / rows, (all <= 2 ? 50 : 92) / cols), wide = cols * s, x0 = side === "home" ? 0 : side === "away" ? 100 - wide : (100 - wide) / 2, y0 = 50 + rows * s / 2;
  const at = (i) => [x0 + (i % cols) * s, y0 - (Math.floor(i / cols) + 1) * s];
  let out = "";
  for (let i = 0; i < all; i++) out += UNIT[kind](...at(i), s, `class="${i < n ? "ink" : way === "over" ? "key" : "not"}" style="--i:${i}"`);
  const full = Math.floor(n / cols), rem = n % cols, Y = (h) => f(Math.min(99, Math.max(1, y0 - h * s)));
  return out + `<path class="line" d="M-60 ${Y(rem ? full + 1 : full)}${rem ? `H${f(x0 + rem * s)}V${Y(full)}` : ""}H160"/>`;
}

// the result: home only, where they meet, away only
const R = 32, L = 33, d = 50 - L, h = Math.sqrt(R * R - d * d), T = f(50 - h), B = f(50 + h), A = `A${R} ${R} 0`;
const PART = { home: `M50 ${T}${A} 1 0 50 ${B}${A} 0 1 50 ${T}z`, draw: `M50 ${T}${A} 0 1 50 ${B}${A} 0 1 50 ${T}z`, away: `M50 ${T}${A} 1 1 50 ${B}${A} 0 0 50 ${T}z` };
const result = (on) => ["home", "away", "draw"].map((p, i) => `<path class="${on.includes(p) ? (p === "draw" ? "key" : "ink") : "not"}" style="--i:${i}" d="${PART[p]}"/>`).join("");
const RESULTS = { home: ["home"], away: ["away"], draw: ["draw"], home_draw: ["home", "draw"], draw_away: ["draw", "away"], home_away: ["home", "away"] };

const moon = (x, y, r, side, c, i) => `<path class="${c}" style="--i:${i}" d="M${x} ${y - r}A${r} ${r} 0 0 ${side < 0 ? 0 : 1} ${x} ${y + r}z"/>`;
const quarter = (x, r, way, c, i) => `<path class="${c}" style="--i:${i}" d="M${x} 92v${-r}a${r} ${r} 0 0 ${way > 0 ? 1 : 0} ${way * r} ${r}z"/>`;
const OTHER = {
  both: () => disc(25, 50, 24, "ink", 0) + disc(75, 50, 24, "key", 1),
  not_both: () => disc(25, 50, 24, "ink", 0) + disc(75, 50, 24, "not", 1),
  more_h1: () => disc(33, 50, 32, "ink", 0) + disc(84, 68, 13, "not", 1),
  more_h2: () => disc(67, 50, 32, "ink", 1) + disc(16, 68, 13, "not", 0),
  goal_each_half: () => disc(24, 50, 23, "ink", 0) + disc(76, 50, 23, "key", 1) + `<path class="line" d="M50 -60V160"/>`,
  corners_home: () => quarter(2, 72, 1, "ink", 0) + quarter(98, 24, -1, "not", 1),
  corners_away: () => quarter(98, 72, -1, "ink", 0) + quarter(2, 24, 1, "not", 1),
  first_home: () => disc(32, 32, 31, "key", 0) + disc(80, 80, 18, "not", 1),
  first_away: () => disc(68, 32, 31, "key", 0) + disc(20, 80, 18, "not", 1),
  home_either: () => moon(36, 38, 34, -1, "ink", 0) + moon(40, 62, 34, 1, "not", 1),
  away_either: () => moon(60, 38, 34, -1, "ink", 0) + moon(64, 62, 34, 1, "not", 1),
  home_both_halves: () => moon(36, 50, 36, -1, "ink", 0) + moon(42, 50, 36, 1, "key", 1),
  away_both_halves: () => moon(58, 50, 36, -1, "ink", 0) + moon(64, 50, 36, 1, "key", 1),
};

export function shape(bet, lost = false) {
  const r = read(bet), body = r.line != null ? count(r) : RESULTS[r.way] ? result(RESULTS[r.way]) : (OTHER[r.way] || OTHER[bet] || (() => disc(50, 50, 40, "ink", 0)))();
  return `<svg class="shape${lost ? " hollow" : ""}" viewBox="-1 -1 102 102" aria-hidden="true">${r.half ? `<rect class="half" x="${r.half === 1 ? -500 : 50}" y="-500" width="550" height="1100"/>` : ""}${body}</svg>`;
}
