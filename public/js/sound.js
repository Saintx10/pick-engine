// THE SOUND OF NOD: very quiet music, several pieces to choose from, and small sounds under your finger. Nothing is downloaded: the phone makes it all, once, from sums.
// It starts at the first touch (no phone allows it sooner), rests while Nod is out of sight, and one button at the top turns it all off.
import { store } from "./ui.js";

const MUSIC = .085, TAPS = .16, RATE = 24000;                                            // how loud
export const sound = () => ({ music: true, taps: true, piece: "drift", ...store.get("sound", {}) }), any = () => { const s = sound(); return s.music || s.taps; };
let ctx = null, bed = null, touch = null, playing = null, turn = 0;

/* ---------- the music. Each piece: four chords of four bars that breathe, a bass, bells over them and, in some, a soft drum; all in one room ----------
   beat: seconds   chords: the bass first   bass, bells, kick, brush, shake: where in the four bars, in half beats (32 of them)
   bells: [when, which note of the chord, how many times higher]   cut: how dark   room: how big */
const every = (n, from = 0) => Array.from({ length: Math.ceil((32 - from) / n) }, (_, i) => from + i * n), again = (l, by) => every(by).flatMap((o) => l.map((x) => (Array.isArray(x) ? [x[0] + o, x[1], x[2]] : x + o))).filter((x) => (Array.isArray(x) ? x[0] : x) < 32);
export const PIECES = {
  drift: { name: "Drift", say: "Slow bells, the first one", beat: .6, chords: [[110, 220, 277.2, 329.6, 415.3], [92.5, 185, 277.2, 329.6, 440], [73.4, 220, 277.2, 370, 440], [82.4, 207.7, 246.9, 329.6, 493.9]], bass: every(8), bells: [[0, 4, 1], [6, 2, 2], [12, 3, 1], [20, 4, 2], [26, 2, 1]], cut: 2400, room: .5 },
  bus: { name: "Night bus", say: "Warm keys and a soft drum", beat: .7, chords: [[73.4, 174.6, 220, 261.6, 329.6], [98, 174.6, 246.9, 293.7, 329.6], [65.4, 164.8, 196, 246.9, 293.7], [110, 164.8, 196, 261.6, 329.6]], bass: [0, 5, 8, 16, 21, 24, 30], bells: again([[1, 4, 1], [3, 3, 1], [6, 2, 2], [11, 4, 1], [14, 3, 2]], 16), kick: again([0, 5], 8), brush: again([2, 6], 8), shake: every(1), cut: 1700, room: .35 },
  orbit: { name: "Orbit", say: "Turning, like the globe", beat: .52, chords: [[82.4, 164.8, 196, 246.9, 370], [65.4, 164.8, 196, 246.9, 329.6], [98, 146.8, 196, 246.9, 293.7], [73.4, 146.8, 185, 220, 329.6]], bass: every(8), bells: again([[0, 1, 2], [1, 3, 2], [2, 4, 2], [3, 2, 2], [4, 3, 2], [5, 4, 2], [6, 2, 2], [7, 3, 2]], 8), kick: every(8), cut: 2600, room: .55, soft: .55 },
  harmattan: { name: "Harmattan", say: "Thumb piano in dry air", beat: .56, chords: [[92.5, 185, 233.1, 277.2, 370], [77.8, 185, 233.1, 311.1, 370], [123.5, 185, 246.9, 311.1, 370], [69.3, 207.7, 233.1, 277.2, 415.3]], bass: again([0, 3], 8), bells: again([[0, 4, 2], [3, 2, 2], [4, 3, 2], [7, 4, 2], [10, 1, 2], [11, 2, 2], [14, 3, 2]], 16), pluck: true, shake: every(1), kick: again([0, 6], 8), cut: 3000, room: .3, pad: .5 },
  tide: { name: "Low tide", say: "Almost nothing, for late nights", beat: .95, chords: [[69.3, 174.6, 207.7, 261.6, 311.1], [58.3, 174.6, 207.7, 277.2, 349.2], [51.9, 155.6, 207.7, 261.6, 311.1], [46.2, 146.8, 174.6, 220, 277.2]], bass: [0], bells: [[4, 4, 2], [13, 2, 2], [22, 3, 2]], cut: 1500, room: .75, pad: 1.25 },
  sunday: { name: "Sunday", say: "Light, with a small bounce", beat: .62, chords: [[87.3, 174.6, 220, 261.6, 349.2], [116.5, 174.6, 233.1, 293.7, 349.2], [73.4, 174.6, 220, 293.7, 349.2], [65.4, 164.8, 196, 261.6, 392]], bass: again([0, 4], 8), bells: again([[2, 2, 1], [2, 3, 1], [2, 4, 1], [6, 2, 1], [6, 3, 1], [6, 4, 1]], 8).concat([[7, 4, 2], [15, 3, 2], [23, 4, 2], [31, 2, 2]]), brush: again([4], 8), shake: every(2, 1), cut: 2100, room: .35, pad: .6 },
  lights: { name: "Floodlights", say: "The walk to the stadium", beat: .5, chords: [[55, 164.8, 220, 261.6, 329.6], [43.7, 174.6, 220, 261.6, 349.2], [65.4, 164.8, 196, 261.6, 329.6], [49, 146.8, 196, 246.9, 293.7]], bass: every(1), bells: again([[0, 4, 1], [6, 3, 1], [12, 4, 2], [14, 2, 2]], 16), kick: every(4), brush: again([4], 8), cut: 1900, room: .5, low: .5 },
};
const made = {};
async function compose({ beat, chords, bass, bells, kick = [], brush = [], shake = [], cut, room: big, pad = 1, pluck, low = 1, soft: easy = 1 }) {
  const bar = beat * 4, L = bar * 16, tail = 4, o = new OfflineAudioContext(2, (L + tail) * RATE, RATE), room = o.createConvolver(), dry = o.createGain(), ir = o.createBuffer(2, 2.6 * RATE, RATE);
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-3.2 * i / RATE) * Math.min(1, i / 400); } room.buffer = ir;
  const wet = o.createGain(), soft = o.createBiquadFilter(), hiss = o.createBuffer(1, RATE, RATE), hd = hiss.getChannelData(0); for (let i = 0; i < RATE; i++) hd[i] = Math.random() * 2 - 1;
  wet.gain.value = big; soft.type = "lowpass"; soft.frequency.value = cut; dry.connect(soft); dry.connect(room); room.connect(wet); wet.connect(soft); soft.connect(o.destination);
  const note = (f, at, long, loud, rise, type, pan, from = f) => { const x = o.createOscillator(), g = o.createGain(), p = o.createStereoPanner(); x.type = type; x.frequency.setValueAtTime(from, at); if (from !== f) x.frequency.exponentialRampToValueAtTime(f, at + .07); p.pan.value = pan; g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + rise); g.gain.setTargetAtTime(0, at + rise, long); x.connect(g); g.connect(p); p.connect(dry); x.start(at); x.stop(Math.min(L + tail, at + rise + long * 6)); };
  const dust = (at, hz, long, loud, pan) => { const x = o.createBufferSource(), f = o.createBiquadFilter(), g = o.createGain(), p = o.createStereoPanner(); x.buffer = hiss; f.type = "bandpass"; f.frequency.value = hz; f.Q.value = .8; p.pan.value = pan; g.gain.setValueAtTime(loud, at); g.gain.setTargetAtTime(0, at + .01, long); x.connect(f); f.connect(g); g.connect(p); p.connect(dry); x.start(at, (at * 7.3) % .5); x.stop(at + long * 6 + .02); };
  chords.forEach((c, i) => { const at = i * bar * 4, w = (h) => at + h * beat / 2;
    c.forEach((f, j) => { for (const s of [-1, 1]) note(f * (1 + s * .0013), at, bar * 1.5, .05 * pad / (1 + j * .35), bar * .8, "triangle", s * .5); });
    for (const h of bass) note(c[0], w(h), .22, .11 * low * (h % 4 ? .75 : 1), .01, "sine", 0);
    bells.forEach(([h, k, up], n) => { const f = c[k] * up, p = n % 2 ? .4 : -.4, loud = .055 * easy; note(f, w(h), pluck ? .2 : .5, loud, .006, "sine", p); note(f * (pluck ? 3.01 : 2.01), w(h), pluck ? .05 : .16, loud * .3, .004, "sine", p); });
    for (const h of kick) note(46, w(h), .09, .16, .004, "sine", 0, 120); for (const h of brush) dust(w(h), 1500, .05, .05, .1); for (const h of shake) dust(w(h), 5200, .018, h % 2 ? .035 : .022, -.25); });
  const a = await o.startRendering(), n = Math.round(L * RATE), out = ctx.createBuffer(2, n, RATE); let top = 0;
  for (let c = 0; c < 2; c++) { const s = a.getChannelData(c), d = out.getChannelData(c); d.set(s.subarray(0, n)); for (let i = n; i < s.length; i++) d[i - n] += s[i]; for (let i = 0; i < n; i += 7) top = Math.max(top, Math.abs(d[i])); }      // the end rings on into the beginning: no seam
  for (let c = 0; c < 2; c++) { const d = out.getChannelData(c); for (let i = 0; i < n; i++) d[i] /= top; } return out;
}
// "any": a different one each time Nod is opened
const lucky = Object.keys(PIECES)[Math.floor(Math.random() * Object.keys(PIECES).length)], which = () => { const p = sound().piece; return p === "any" ? lucky : PIECES[p] ? p : "drift"; };
const fade = (g, to, s) => { const t = ctx.currentTime; g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(to, t + s); };
async function music(on) {
  if (!ctx) return; const k = which();
  if (on && sound().music && playing?.k !== k) {
    const mine = ++turn; let b; try { b = await (made[k] ||= compose(PIECES[k])); } catch { delete made[k]; return; } if (mine !== turn) return;
    const old = playing, g = ctx.createGain(), x = ctx.createBufferSource(); g.gain.value = 0; g.connect(bed); x.buffer = b; x.loop = true; x.connect(g); x.start(); playing = { k, x, g }; fade(g, 1, old ? 1.2 : .1);
    if (old) { fade(old.g, 0, 1.2); setTimeout(() => { old.x.stop(); old.g.disconnect(); }, 1400); } for (const z of Object.keys(made)) if (z !== k) delete made[z];                    // one piece at a time is enough to hold
  }
  const up = on && sound().music; fade(bed, up ? MUSIC : 0, up ? (bed.gain.value > .01 ? .4 : 3.5) : .4);
}

/* ---------- small sounds ---------- */
const blip = (f, at = 0, long = .05, loud = 1, to = f, type = "sine") => { const t = ctx.currentTime + at, x = ctx.createOscillator(), g = ctx.createGain(); x.type = type; x.frequency.setValueAtTime(f, t); x.frequency.exponentialRampToValueAtTime(to, t + long); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(loud, t + .004); g.gain.exponentialRampToValueAtTime(.001, t + long * 3); x.connect(g); g.connect(touch); x.start(t); x.stop(t + long * 3 + .02); };
const air = (from, to, long, loud) => { const t = ctx.currentTime, n = Math.round(long * ctx.sampleRate), b = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0), x = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.sin(Math.PI * i / n) ** 2; x.buffer = b; f.type = "bandpass"; f.Q.value = .9; f.frequency.setValueAtTime(from, t); f.frequency.exponentialRampToValueAtTime(to, t + long); g.gain.value = loud; x.connect(f); f.connect(g); g.connect(touch); x.start(); };
const STEPS = [440, 493.9, 554.4, 659.3, 740], KINDS = {
  tap: () => blip(900, 0, .018, .5, 620), move: (i = 0) => { air(700, 1900, .16, .35); blip(STEPS[i % 5], .02, .07, .55); }, open: () => { air(500, 1600, .2, .4); blip(659.3, .03, .06, .35); }, back: () => { air(1500, 500, .18, .4); blip(440, .02, .06, .35); },
  on: () => { blip(659.3, 0, .04, .6); blip(880, .06, .06, .6); }, off: () => { blip(659.3, 0, .04, .5); blip(440, .06, .06, .5); }, good: () => [659.3, 880, 1108.7].forEach((f, i) => blip(f, i * .07, .12, .55)),
  sent: () => blip(480, 0, .07, .5, 960), got: () => { blip(880, 0, .06, .5); blip(1318.5, .08, .1, .45); }, win: () => [440, 554.4, 659.3, 880, 1108.7, 1318.5].forEach((f, i) => blip(f, i * .09, .22, .6)),
};
export function play(kind, x) { if (!ctx || ctx.state !== "running" || !sound().taps || document.hidden) return; try { KINDS[kind]?.(x); } catch { /* then in silence */ } }

/* ---------- on, off, and out of sight ---------- */
const wake = async () => { if (!ctx) { const A = window.AudioContext || window.webkitAudioContext; if (!A) return false; ctx = new A({ latencyHint: "interactive" }); bed = ctx.createGain(); bed.gain.value = 0; bed.connect(ctx.destination); touch = ctx.createGain(); touch.gain.value = TAPS; touch.connect(ctx.destination); } if (ctx.state !== "running") try { await ctx.resume(); } catch { return false; } return ctx.state === "running"; };
export async function set(x) { store.set("sound", { ...sound(), ...x }); if (any()) { if (await wake()) music(sound().music); } else if (ctx) { await music(false); setTimeout(() => { if (!any()) ctx.suspend(); }, 500); } }
// the first touch: `said` is told once, ever, so it can say how to turn it off
export function begin(said) {
  const go = async () => { if (!any()) return; if (!await wake()) return; for (const e of ["pointerup", "keydown"]) removeEventListener(e, go, true); music(sound().music); if (sound().music && !store.get("heard", 0)) { store.set("heard", 1); said(); } };
  for (const e of ["pointerup", "keydown"]) addEventListener(e, go, true);
  document.addEventListener("visibilitychange", () => { if (!ctx) return; if (document.hidden) ctx.suspend(); else if (any()) ctx.resume().catch(() => {}); });
}
export const state = () => ({ on: ctx?.state === "running", bed: bed?.gain.value || 0, playing: playing?.k || "" });
