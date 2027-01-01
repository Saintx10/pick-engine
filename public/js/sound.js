// THE SOUND OF NOD: very quiet music that changes by itself, thousands of pieces of it (js/tunes.js writes them), and small sounds under your finger. The
// phone makes it all; nothing is downloaded. It starts as soon as the phone allows (most want one touch first), rests while Nod is out of sight, and one
// button at the top turns it off.
import { store } from "./ui.js";
import { tune, moodOf, nameOf, MANY, MOODS } from "./tunes.js";

const MUSIC = .19, TAPS = .16, RATE = 24000, LONG = 150;                                    // how loud; and how many seconds a piece stays, at least
export const sound = () => ({ music: true, taps: true, mood: "all", ...store.get("sound", {}) }), any = () => { const s = sound(); return s.music || s.taps; };
export const loved = () => store.get("loved", []);
let ctx = null, bed = null, touch = null, playing = null, turn = 0, ahead = null;

/* ---------- the music ---------- */
const rest = () => new Promise((r) => setTimeout(r, 12));
let leaving = false; const stuck = []; addEventListener("pagehide", () => { leaving = true; }); addEventListener("pageshow", () => { leaving = false; for (const f of stuck.splice(0)) f(); });
// one piece, from what is written to what is heard: eight chords of four bars that breathe, a bass, a voice, maybe a soft drum or the weather, all in one room
async function make(n) {
  const { beat, chords, notes, bass, kick = [], brush = [], shake = [], voice, air: around, swing, cut, room: big, pad } = tune(n), bar = beat * 4, L = bar * 4 * chords.length, tail = 5, o = new OfflineAudioContext(2, Math.ceil((L + tail) * RATE), RATE);
  const room = o.createConvolver(), dry = o.createGain(), ir = o.createBuffer(2, 2.6 * RATE, RATE), wet = o.createGain(), soft = o.createBiquadFilter(), hiss = o.createBuffer(1, 4 * RATE, RATE), hd = hiss.getChannelData(0);
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-3.2 * i / RATE) * Math.min(1, i / 400); } room.buffer = ir; for (let i = 0; i < hd.length; i++) hd[i] = Math.random() * 2 - 1;
  wet.gain.value = big; soft.type = "lowpass"; soft.frequency.value = cut; dry.connect(soft); dry.connect(room); room.connect(wet); wet.connect(soft); soft.connect(o.destination);
  const end = L + tail, seats = new Map(), seat = (pan) => { const k = Math.round(pan * 20) / 20; if (!seats.has(k)) { const p = o.createStereoPanner(); p.pan.value = k; p.connect(dry); seats.set(k, p); } return seats.get(k); }, side = (x, g, pan, at, to) => { x.connect(g); g.connect(seat(pan)); x.start(at); x.stop(Math.min(end, to)); };
  const note = (f, at, long, loud, rise, type, pan, from = f) => { const x = o.createOscillator(), g = o.createGain(); x.type = type; x.frequency.setValueAtTime(from, at); if (from !== f) x.frequency.exponentialRampToValueAtTime(f, at + .07); g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + rise); g.gain.setTargetAtTime(0, at + rise, long); side(x, g, pan, at, at + rise + long * 6); };
  const dust = (at, tone, long, loud, pan) => { const x = o.createBufferSource(), f = o.createBiquadFilter(), g = o.createGain(); x.buffer = hiss; f.type = "bandpass"; f.frequency.value = tone; f.Q.value = .8; g.gain.setValueAtTime(loud, at); g.gain.setTargetAtTime(0, at + .01, long); x.connect(f); f.connect(g); g.connect(seat(pan)); x.start(at, (at * 7.3) % 3); x.stop(at + long * 6 + .02); };
  const SING = {                                                                  // the voices: [how many times the note, how long it rings, how loud, how it begins, its shape]
    bell: [[1, .5, 1, .006, "sine"], [2.01, .16, .3, .004, "sine"]], keys: [[1, .38, .9, .008, "triangle"], [2, .2, .22, .006, "sine"], [1.004, .38, .4, .01, "sine"]], glass: [[1, .9, .8, .02, "sine"], [2.76, .25, .16, .01, "sine"], [5.4, .08, .06, .004, "sine"]],
    thumb: [[1, .2, 1, .004, "sine"], [3.01, .05, .3, .003, "sine"]], breath: [[1, .7, .9, .28, "sine"], [2, .5, .14, .34, "sine"], [1.006, .7, .5, .3, "triangle"]], string: [[1, .3, .8, .004, "triangle"], [2, .14, .3, .003, "sine"], [3, .07, .12, .003, "sine"]],
  }[voice];
  // a little at a time, so that the screen never waits for the music
  for (const [i, c] of chords.entries()) {
    await rest();
    const at = i * bar * 4, w = (h) => at + (h + (h % 2 ? swing : 0)) * beat / 2, few = Math.min(1, 12 / Math.max(6, notes[i].length));
    c.forEach((f, j) => { for (const s of [-1, 1]) note(f * (1 + s * .0013), at, bar * 1.5, .05 * pad / (1 + j * .35), bar * .8, "triangle", s * .5); });
    for (const h of bass) note(c[0], w(h), .25, .1 * (h % 8 ? .7 : 1), .012, "sine", 0);
    notes[i].forEach(([h, f], q) => { const v = .06 * (.55 + few * .45) * (h % 4 ? .8 : 1); for (const [k, long, loud, rise, type] of SING) note(f * k, w(h), long * .8, v * loud, rise, type, q % 2 ? .35 : -.35); });
    for (const h of kick) note(46, w(h), .09, .13, .004, "sine", 0, 115); for (const h of brush) dust(w(h), 1500, .05, .045, .1); for (const h of shake) dust(w(h), 5200, .018, h % 2 ? .03 : .018, -.25);
  }
  if (around) {                                                                   // the weather, coming in at the start and going out over the end, so that round again nobody hears a join
    const x = o.createBufferSource(), f = o.createBiquadFilter(), g = o.createGain(), v = { rain: .02, sea: .035, dust: .006 }[around]; x.buffer = hiss; x.loop = true; f.type = around === "rain" ? "highpass" : "lowpass"; f.frequency.value = { rain: 900, sea: 420, dust: 3000 }[around];
    g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(v, tail - 1); if (around === "sea") for (let t = tail; t < L - 4; t += 9) { g.gain.linearRampToValueAtTime(v * 1.8, t + 3.5); g.gain.linearRampToValueAtTime(v * .6, Math.min(L - .1, t + 8.5)); } g.gain.linearRampToValueAtTime(v, L); g.gain.linearRampToValueAtTime(0, L + tail - 1);
    x.connect(f); f.connect(g); g.connect(dry); x.start(0); x.stop(end); if (around !== "sea") for (let t = .3; t < L; t += .11 + Math.random() * .5) dust(t, around === "rain" ? 2500 + Math.random() * 2500 : 1800, .004, .03 + Math.random() * .03, Math.random() * 1.6 - .8);
  }
  // written in short stretches: a page that is being left doesn't have to wait for the whole piece
  if (o.suspend) for (let t = 3; t < end; t += 3) o.suspend(t).then(() => (leaving ? stuck.push(() => o.resume()) : o.resume())).catch(() => {});
  await rest(); const all = await o.startRendering(), len = Math.round(L * RATE), out = ctx.createBuffer(2, len, RATE); let top = 0, sum = 0;
  for (let c = 0; c < 2; c++) { await rest(); const s = all.getChannelData(c), d = out.getChannelData(c); d.set(s.subarray(0, len)); for (let i = len; i < s.length; i++) d[i - len] += s[i]; for (let i = 0; i < len; i++) { const v = d[i] < 0 ? -d[i] : d[i]; if (v > top) top = v; sum += v * v; } }      // the end rings on into the beginning: no seam
  const g = Math.min(.95 / top, .13 / Math.sqrt(sum / (2 * len))); for (let c = 0; c < 2; c++) { const d = out.getChannelData(c); for (let i = 0; i < len; i++) d[i] *= g; } return out;      // all as loud as each other
}
// the next one: of the mood asked for, and none of the last three hundred. The very first is always the first one
function choose() {
  const m = sound().mood, l = loved(), was = store.get("played", []); if (!was.length && (m === "all" || m === "drift")) return 0; if (m === "loved" && l.length) { const x = l.filter((n) => n !== playing?.n); return x.length ? x[Math.floor(Math.random() * x.length)] : l[0]; }
  for (let i = 0; i < 900; i++) { const n = 1 + Math.floor(Math.random() * (MANY - 1)); if ((!MOODS[m] || moodOf(n) === m) && !was.includes(n)) return n; } return 1 + Math.floor(Math.random() * (MANY - 1));
}
const fade = (g, to, s) => { const t = ctx.currentTime; g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(to, t + s); };
const swap = async (n = ahead?.n ?? choose(), quick) => {
  const mine = ++turn, got = ahead?.n === n ? ahead.b : make(n); ahead = null; let b; try { b = await got; } catch { return; } if (mine !== turn || !ctx) return;
  const old = playing, g = ctx.createGain(), x = ctx.createBufferSource(), s = quick ? 1.4 : 6; g.gain.value = 0; g.connect(bed); x.buffer = b; x.loop = true; x.connect(g); x.start(); fade(g, 1, old ? s : .1);
  playing = { n, x, g, over: ctx.currentTime + Math.ceil(LONG / b.duration) * b.duration - 6 }; store.set("played", [n, ...store.get("played", []).filter((y) => y !== n)].slice(0, 300));
  if (old) { fade(old.g, 0, s); setTimeout(() => { try { old.x.stop(); } catch { /* it had stopped */ } old.g.disconnect(); }, s * 1000 + 200); } dispatchEvent(new Event("tune"));
};
// it changes by itself: the next is written while this one still plays
setInterval(() => { if (!playing || ctx?.state !== "running" || !sound().music) return; const left = playing.over - ctx.currentTime; if (left < 25 && !ahead) { const n = choose(); ahead = { n, b: make(n) }; ahead.b.catch(() => { ahead = null; }); } if (left <= 0) { playing.over = Infinity; swap(ahead?.n); } }, 1000);
// a voice note is being recorded or listened to: the music waits
let low = false; export const duck = (on) => { low = on; if (ctx) music(any()); };
async function music(on) {
  if (!ctx) return; const up = on && sound().music; if (up && !playing) await swap(); if (up !== (any() && sound().music)) return;
  fade(bed, up && !low ? MUSIC : 0, up ? (bed.gain.value > .01 ? .4 : 3.5) : .4);
}
export const now = () => (playing ? { n: playing.n, name: nameOf(playing.n), mood: moodOf(playing.n), loved: loved().includes(playing.n) } : null);
export async function next(n) { if (!sound().music) await set({ music: true }); if (await wake()) { await swap(n, true); music(true); } }
export function love() { if (!playing) return; const n = playing.n, l = loved(); store.set("loved", l.includes(n) ? l.filter((x) => x !== n) : [n, ...l].slice(0, 200)); if (!loved().length && sound().mood === "loved") set({ mood: "all" }); dispatchEvent(new Event("tune")); }
// somebody is looking at the music: have the next one ready, so that a skip is at once
export const ready = () => { if (playing && !ahead) { const n = choose(); ahead = { n, b: make(n) }; ahead.b.catch(() => { ahead = null; }); } };
export const hurry = (s) => { if (playing) playing.over = ctx.currentTime + s; };                      // for the test: its time is nearly up
export async function mood(m) { ahead = null; store.set("sound", { ...sound(), mood: m, music: true }); await next(); }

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
const wire = () => { if (!ctx) { const A = window.AudioContext || window.webkitAudioContext; if (!A) return false; ctx = new A({ latencyHint: "interactive" }); bed = ctx.createGain(); bed.gain.value = 0; bed.connect(ctx.destination); touch = ctx.createGain(); touch.gain.value = TAPS; touch.connect(ctx.destination); } return true; };
const wake = async () => { if (!wire()) return false; if (ctx.state !== "running") try { await ctx.resume(); } catch { return false; } return ctx.state === "running"; };
export async function set(x) { store.set("sound", { ...sound(), ...x }); if (any()) { if (await wake()) music(sound().music); } else if (ctx) { await music(false); setTimeout(() => { if (!any()) ctx.suspend(); }, 500); } }
// as soon as the phone allows it: at once where Nod is trusted (often, once installed), else at the first touch. `said` is told once, ever, so it can say how to change it
export function begin(said) {
  let on = false; const go = async () => { if (!any() || on) return; if (!await wake()) return; on = true; for (const e of ["pointerup", "keydown"]) removeEventListener(e, go, true); music(sound().music); if (sound().music && !store.get("heard", 0)) { store.set("heard", 1); said(); } };
  for (const e of ["pointerup", "keydown"]) addEventListener(e, go, true); if (any() && navigator.getAutoplayPolicy?.("audiocontext") !== "disallowed") setTimeout(() => { if (wire() && ctx.state === "running") go(); else setTimeout(() => ctx?.state === "running" && go(), 600); }, 2500);
  document.addEventListener("visibilitychange", () => { if (!ctx) return; if (document.hidden) ctx.suspend(); else if (any()) ctx.resume().catch(() => {}); });
}
export const state = () => ({ on: ctx?.state === "running", bed: bed?.gain.value || 0, playing: playing?.n ?? -1, left: playing ? playing.over - ctx.currentTime : 0 });
