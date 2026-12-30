// THE SOUND OF NOD: a very quiet piece of music, and small sounds under your finger. Nothing is downloaded: the phone makes it all, once, from sums.
// It starts at the first touch (no phone allows it sooner), rests while Nod is out of sight, and one button at the top turns it all off.
import { store } from "./ui.js";

const MUSIC = .085, TAPS = .16, RATE = 24000, BEAT = .6, BARS = 16;                      // how loud; the music: 16 bars of four beats, then round again
export const sound = () => store.get("sound", { music: true, taps: true }), any = () => { const s = sound(); return s.music || s.taps; };
let ctx = null, bed = null, touch = null, making = null, playing = false;

/* ---------- the music: four chords that breathe, a slow line of bells over them, all in one room ---------- */
const CHORDS = [[110, 220, 277.2, 329.6, 415.3], [92.5, 185, 277.2, 329.6, 440], [73.4, 220, 277.2, 370, 440], [82.4, 207.7, 246.9, 329.6, 493.9]], LINE = [[4, 2, 3], [3, 1, 4], [4, 3, 2], [2, 4, 3]];
async function piece() {
  const bar = BEAT * 4, L = bar * BARS, tail = 4, o = new OfflineAudioContext(2, (L + tail) * RATE, RATE), room = o.createConvolver(), dry = o.createGain(), ir = o.createBuffer(2, 2.6 * RATE, RATE);
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-3.2 * i / RATE) * Math.min(1, i / 400); } room.buffer = ir;
  const wet = o.createGain(), soft = o.createBiquadFilter(); wet.gain.value = .5; soft.type = "lowpass"; soft.frequency.value = 2400; dry.connect(soft); dry.connect(room); room.connect(wet); wet.connect(soft); soft.connect(o.destination);
  const note = (f, at, long, loud, rise, type, pan) => { const x = o.createOscillator(), g = o.createGain(), p = o.createStereoPanner(); x.type = type; x.frequency.value = f; p.pan.value = pan; g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + rise); g.gain.setTargetAtTime(0, at + rise, long); x.connect(g); g.connect(p); p.connect(dry); x.start(at); x.stop(Math.min(L + tail, at + rise + long * 6)); };
  for (let i = 0; i < 4; i++) { const at = i * bar * 4, c = CHORDS[i];
    c.forEach((f, j) => { for (const s of [-1, 1]) note(f * (1 + s * .0013), at, bar * 1.5, .05 / (1 + j * .35), bar * .8, "triangle", s * .5); });
    for (let b = 0; b < 16; b++) { if (b % 4 === 0) note(c[0], at + b * BEAT, .22, .11, .01, "sine", 0); const k = [0, 3, 6, 10, 13].indexOf(b); if (k >= 0) { const f = c[LINE[i][k % 3]] * (k % 2 ? 2 : 1), w = at + b * BEAT; note(f, w, .5, .055, .008, "sine", k % 2 ? .4 : -.4); note(f * 2.01, w, .16, .016, .004, "sine", k % 2 ? .4 : -.4); } } }
  const a = await o.startRendering(), n = Math.round(L * RATE), out = ctx.createBuffer(2, n, RATE); let top = 0;
  for (let c = 0; c < 2; c++) { const s = a.getChannelData(c), d = out.getChannelData(c); d.set(s.subarray(0, n)); for (let i = n; i < s.length; i++) d[i - n] += s[i]; for (let i = 0; i < n; i += 7) top = Math.max(top, Math.abs(d[i])); }      // the end rings on into the beginning: no seam
  for (let c = 0; c < 2; c++) { const d = out.getChannelData(c); for (let i = 0; i < n; i++) d[i] /= top; } return out;
}
async function music(on) {
  if (!ctx) return;
  if (on && !playing) { playing = true; try { making ||= piece(); const x = ctx.createBufferSource(); x.buffer = await making; x.loop = true; x.connect(bed); x.start(); } catch { playing = false; making = null; return; } }
  const t = ctx.currentTime, up = on && sound().music; bed.gain.cancelScheduledValues(t); bed.gain.setValueAtTime(bed.gain.value, t); bed.gain.linearRampToValueAtTime(up ? MUSIC : 0, t + (up ? 3.5 : .4));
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
export const state = () => ({ on: ctx?.state === "running", bed: bed?.gain.value || 0, playing });
