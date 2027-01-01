// HOW A CHAT LOOKS, chosen by whoever reads it and seen by nobody else: what is behind it, the colour and shape of the bubbles, the size of the words, and
// the reaction a double tap gives. For one chat, or for all of them. Kept on the server with the chat (people/chat.js, "ways"); a photo of your own stays on this phone.
import { esc, icon, store, toast } from "./ui.js";

export const INKS = { nod: "Nod", gold: "Gold", ember: "Ember", rose: "Rose", violet: "Violet", sky: "Sky", sea: "Sea", stone: "Stone" };
export const BACKS = { none: "Plain", dots: "Dots", orbit: "Orbits", stars: "Stars", pitch: "Pitch", waves: "Waves", net: "Net", glow: "Glow", photo: "Your photo" };
const SHAPES = { round: "Round", soft: "Soft", sharp: "Sharp", line: "Outline" }, SIZES = { s: "A", m: "A", l: "A", xl: "A" }, QUICK = ["\u2764\uFE0F", "\u{1F44D}", "\u{1F525}", "\u{1F602}", "\u{1F64F}", "\u{1F440}", "\u26BD"];
const PLAIN = { ink: "nod", back: "dots", shape: "round", size: "m", quick: "\u2764\uFE0F" };
export const look = (t) => ({ ...PLAIN, ...(t?.way?.all || {}), ...(t?.way?.look || {}) });
export const wall = (key) => store.get(`wall.${key}`, "") || store.get("wall.*", "");
// what goes on the page itself
export const attrs = (t, key) => { const l = look(t), w = l.back === "photo" ? wall(key) : ""; return `data-ink="${esc(l.ink)}" data-wall="${esc(l.back === "photo" && !w ? "none" : l.back)}" data-shape="${esc(l.shape)}" data-size="${esc(l.size)}"${w ? ` style="--wall:url('${w}')"` : ""}`; };

// the sheet where it is chosen, with a small chat in it that changes as you choose
let D = null;
const small = () => `<div class="try_" ${attrs({ way: { look: D.l } }, D.key)}><p class="say">You on this one?</p><p class="say mine_">Been on it since morning</p><span class="felt mine_"><button tabindex="-1" type="button">${esc(D.l.quick)}</button></span></div>`;
const pick = (k, name, set, show) => `<h2 class="lead_">${name}</h2><div class="picks_ of-${k}" role="group" aria-label="${name}">${Object.entries(set).map(([v, n]) => `<button type="button" data-do="look-set" data-k="${k}" data-v="${v}" aria-pressed="${D.l[k] === v}" aria-label="${n}">${show(v, n)}</button>`).join("")}</div>`;
export const html = () => `<h1>How it looks</h1><p class="quiet">Only you see this.</p>${small()}${pick("ink", "Colour", INKS, (v, n) => `<i data-ink="${v}"></i><small>${n}</small>`)}${pick("back", "Behind it", BACKS, (v, n) => `<i data-wall="${v === "photo" && !wall(D.key) ? "none" : v}"${v === "photo" && wall(D.key) ? ` style="--wall:url('${wall(D.key)}')"` : ""}>${v === "photo" && !wall(D.key) ? icon.image : ""}</i><small>${n}</small>`)}<input class="hide" id="wall" type="file" accept="image/*" tabindex="-1" aria-hidden="true">${pick("shape", "Bubbles", SHAPES, (v, n) => `<i data-shape="${v}"></i><small>${n}</small>`)}${pick("size", "Words", { s: "Small", m: "Normal", l: "Large", xl: "Extra large" }, (v) => `<b data-size="${v}">${SIZES[v]}</b>`)}
  <h2 class="lead_">A double tap gives</h2><div class="feels small_" role="group" aria-label="A double tap gives">${QUICK.map((e) => `<button type="button" data-do="look-set" data-k="quick" data-v="${e}" aria-pressed="${D.l.quick === e}">${e}</button>`).join("")}</div>
  <div class="acts"><button class="btn" data-do="look-keep" data-v="one">This chat</button><button class="btn quiet" data-do="look-keep" data-v="all">Every chat</button></div><div class="links"><button class="link" data-do="look-off">Back to normal</button></div>`;
export const begin = (t, key) => { D = { l: look(t), key }; return html(); };
export const set = (k, v) => { D.l[k] = v; return html(); };
export const chosen = () => D;
// a photo for behind the chat: made small, kept on this phone only
export async function photo(file) {
  let b; try { b = await createImageBitmap(file, { imageOrientation: "from-image" }); } catch { return toast("That file can't be opened. Try another photo."), null; } const k = Math.min(1, 1100 / Math.max(b.width, b.height)), c = document.createElement("canvas"); c.width = b.width * k; c.height = b.height * k; c.getContext("2d").drawImage(b, 0, 0, c.width, c.height);
  for (const q of [.72, .55, .4]) { const u = c.toDataURL("image/jpeg", q); if (u.length < 4e5) return store.set(`wall.${D.key}`, u) ? u : (toast("There's no room left on this phone for it"), null); } toast("That photo is too big"); return null;
}
