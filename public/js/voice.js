// VOICE NOTES: recorded on the phone, sent as they are, played here. While one is being recorded or listened to, the music waits.
// Recording: tap the microphone and speak, tap Send when done; or hold it, and let go to send (slide left to throw it away).
import { icon, toast } from "./ui.js";
import { api } from "./me.js";
import { duck } from "./sound.js";

export const MOST = 120, BARS = 40;                          // seconds; and how many bars draw it
export const clock = (s) => `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, "0")}`;
export const can = () => !!(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
const KIND = () => ["audio/mp4;codecs=mp4a.40.2", "audio/webm;codecs=opus", "audio/mp4", "audio/webm", "audio/ogg;codecs=opus"].find((t) => MediaRecorder.isTypeSupported(t));      // the first one plays on every phone
export const text64 = async (blob) => { const a = new Uint8Array(await blob.arrayBuffer()); let s = ""; for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode(...a.subarray(i, i + 8192)); return btoa(s); };

/* ---------- recording ---------- */
let R = null; export const recording = () => R;
// `on`: told ten times a second how loud it is and how long it has been
export async function start(on) {
  if (R) return false; let stream; stop(); duck(true);
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); } catch (e) { duck(false); toast(/NotAllowed|Security/.test(e.name) ? "Nod needs your microphone for this. Allow it in your phone's settings." : "No microphone here"); return false; }
  const type = KIND(), rec = new MediaRecorder(stream, { ...(type ? { mimeType: type } : {}), audioBitsPerSecond: 32000 }), parts = [], A = window.AudioContext || window.webkitAudioContext, ctx = new A(), ear = ctx.createAnalyser(), buf = new Float32Array(1024), loud = []; ear.fftSize = 1024; ctx.createMediaStreamSource(stream).connect(ear); ctx.resume?.().catch(() => {});
  const r = R = { rec, t0: Date.now(), loud, secs: () => (Date.now() - r.t0) / 1e3 }; rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); }; r.done = new Promise((ok) => { rec.onstop = () => { clearInterval(r.timer); stream.getTracks().forEach((t) => t.stop()); ctx.close().catch(() => {}); duck(false); ok(new Blob(parts, { type: (rec.mimeType || type || "audio/webm").split(";")[0] })); }; });
  r.timer = setInterval(() => { ear.getFloatTimeDomainData(buf); let p = 0; for (const x of buf) p = Math.max(p, Math.abs(x)); loud.push(p); on(p, r.secs()); if (r.secs() >= MOST) r.full?.(); }, 100); rec.start(1000); return true;
}
// the note, ready to go: { blob, secs, wave, data }. Too short to be anything: null
export async function finish() {
  const r = R; if (!r) return null; R = null; const secs = r.secs(); if (r.rec.state !== "inactive") r.rec.stop(); const blob = await r.done; if (secs < .6 || blob.size < 200) return null;
  const top = Math.max(.08, ...r.loud), wave = Array.from({ length: BARS }, (_, i) => { const a = r.loud.slice(Math.floor(i * r.loud.length / BARS), Math.max(Math.floor(i * r.loud.length / BARS) + 1, Math.floor((i + 1) * r.loud.length / BARS))); return Math.round(Math.min(9, Math.max(0, ...a) / top * 9)); }).join("");
  return { blob, secs: Math.min(MOST, secs), wave, data: await text64(blob) };
}
export async function cancel() { const r = R; if (!r) return; R = null; if (r.rec.state !== "inactive") r.rec.stop(); await r.done; }

/* ---------- things that were sent: fetched once, kept while Nod is open ---------- */
const got = new Map(), urls = new Map(); export const have = (id) => urls.get(id) || "";
export function load(id) {
  if (!got.has(id)) got.set(id, fetch(`/api/media/${id}`).then(async (r) => { if (!r.ok) throw new Error("It's gone"); const t = await r.text(), i = t.indexOf(";"), b = Uint8Array.from(atob(t.slice(i + 1)), (c) => c.charCodeAt(0)); const u = URL.createObjectURL(new Blob([b], { type: t.slice(0, i) })); urls.set(id, u); return u; }).catch((e) => { got.delete(id); throw e; }));
  return got.get(id);
}
export const known = (id, blob) => { const u = URL.createObjectURL(blob); urls.set(id, u); got.set(id, Promise.resolve(u)); };                 // just made here: no need to fetch it back

/* ---------- playing ---------- */
const au = new Audio(), SPEED = [1, 1.5, 2]; let on = null, speed = 0, frame = 0; au.preload = "auto"; au.preservesPitch = true;
// an iPhone lets a page speak only from inside a tap, and the first time the note is still on its way then: a blink of silence goes first, and after that it may
let hushed = ""; function wake() { if (hushed) return; const b = new DataView(new ArrayBuffer(844)), w = (i, s) => [...s].forEach((c, j) => b.setUint8(i + j, c.charCodeAt(0))); w(0, "RIFF"); b.setUint32(4, 836, true); w(8, "WAVEfmt "); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true); b.setUint32(24, 8000, true); b.setUint32(28, 8000, true); b.setUint16(32, 1, true); b.setUint16(34, 8, true); w(36, "data"); b.setUint32(40, 800, true); for (let i = 44; i < 844; i++) b.setUint8(i, 128); hushed = URL.createObjectURL(new Blob([b], { type: "audio/wav" })); au.src = hushed; au.play().catch(() => {}); }
const box = (id) => document.querySelector(`.voice_[data-voice="${id}"]`), len = (e) => +e?.dataset.secs || au.duration || 1;
function paint() {
  cancelAnimationFrame(frame); const e = on && box(on); if (!e) { if (on && !au.paused) frame = requestAnimationFrame(paint); return; } const s = len(e), at = Math.min(1, au.currentTime / s), n = Math.round(at * BARS); e.querySelectorAll(".wave_ i").forEach((b, i) => b.classList.toggle("on", i < n)); e.querySelector("small").textContent = clock(au.paused && !au.currentTime ? s : au.currentTime); e.querySelector(".wave_").setAttribute("aria-valuenow", Math.round(au.currentTime));
  const b = e.querySelector("[data-do=voice]"), k = au.paused ? "play" : "pause"; if (b.dataset.k !== k) { b.dataset.k = k; b.innerHTML = icon[k]; b.setAttribute("aria-label", au.paused ? "Play" : "Pause"); } const r = e.querySelector(".rate_"); r.hidden = au.paused && !au.currentTime; r.textContent = `${SPEED[speed]}x`; if (!au.paused) frame = requestAnimationFrame(paint);
}
const clear = (id) => { const e = box(id); if (!e) return; e.querySelectorAll(".wave_ i.on").forEach((b) => b.classList.remove("on")); e.querySelector("small").textContent = clock(len(e)); const b = e.querySelector("[data-do=voice]"); b.dataset.k = "play"; b.innerHTML = icon.play; e.querySelector(".rate_").hidden = true; };
export function stop() { au.pause(); if (on) { const was = on; on = null; clear(was); } duck(false); }
export async function toggle(id) {
  if (on === id) { if (au.paused) { duck(true); await au.play().catch(() => {}); } else { au.pause(); duck(false); } return paint(); }
  const was = on; on = id; au.pause(); if (was) clear(was); wake(); const e = box(id); e?.classList.add("busy_"); try { const u = await load(id); if (on !== id) return; au.src = u; au.playbackRate = SPEED[speed]; duck(true); await au.play(); e?.classList.remove("busy_"); paint(); } catch (x) { on = null; duck(false); e?.classList.remove("busy_"); toast(x.message === "It's gone" ? "That voice note is gone" : "It can't be played here"); }
}
export const faster = () => { speed = (speed + 1) % SPEED.length; au.playbackRate = SPEED[speed]; paint(); };
export function jump(id, at) { const e = box(id); if (on !== id) return void toggle(id).then(() => { au.currentTime = at * len(e); paint(); }); au.currentTime = at * len(e); paint(); }
// one after the other: the next voice note in the conversation follows by itself
au.addEventListener("ended", () => { if (au.src === hushed) return; const was = on, all = [...document.querySelectorAll(".voice_")], next = all[all.findIndex((e) => e.dataset.voice === was) + 1]; on = null; au.currentTime = 0; clear(was); if (next && next.closest(".say")?.classList.contains("mine_") === false) toggle(next.dataset.voice); else duck(false); });
document.addEventListener("visibilitychange", () => { if (document.hidden && R) R.full?.(); });
export const html = (v, mine) => { const w = (v.wave || "").padEnd(BARS, "3").slice(0, BARS); return `<div class="voice_${mine ? " my_" : ""}" data-voice="${v.id}" data-secs="${v.secs}"><button type="button" class="round" data-do="voice" data-v="${v.id}" data-k="play" aria-label="Play">${icon.play}</button><span class="wave_" role="slider" tabindex="0" aria-label="Voice note, ${clock(v.secs)}" aria-valuemin="0" aria-valuemax="${Math.round(v.secs)}" aria-valuenow="0">${[...w].map((n) => `<i style="--h:${(+n + 1.4) / 10.4}"></i>`).join("")}</span><small>${clock(v.secs)}</small><button type="button" class="rate_" data-do="voice-rate" aria-label="Faster or slower" hidden>1x</button></div>`; };
export { paint as redraw };
