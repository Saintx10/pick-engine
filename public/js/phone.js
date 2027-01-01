// THE APP FOR ANDROID, seen from the page: what only a phone can do is asked here (the other side is android/, Main.java). In a browser all of it does nothing.
const N = window.NodApp, waiting = new Map(); let n = 0;
export const app = !!N, state = { allowed: false, sub: null };              // may this phone be told things, and at which address
const put = (x) => { if ("allowed" in x) { state.allowed = x.allowed; state.sub = x.sub || null; } };
if (app) N.onmessage = (e) => { const x = JSON.parse(e.data); put(x); waiting.get(x.id)?.(x); waiting.delete(x.id); };
export const tell = (what, data = {}) => { if (app) N.postMessage(JSON.stringify({ ...data, do: what })); };
export const ask = (what, data = {}) => new Promise((ok, no) => { const id = ++n; waiting.set(id, (x) => (x.wrong ? no(new Error(x.wrong)) : ok(x))); tell(what, { ...data, id }); });
// the bars of the phone wear what the page wears
const hex = (c) => `#${c.match(/[\d.]+/g).slice(0, 3).map((x) => Math.round(+x).toString(16).padStart(2, "0")).join("")}`, wear = () => tell("bars", { paper: hex(getComputedStyle(document.documentElement).backgroundColor), light: document.documentElement.dataset.mode === "light" });
// `does`: what happens when the phone says something: back, go, alert
export async function begin(does) { if (!app) return; window.nodPhone = (what, x) => does[what]?.(x); addEventListener("look", () => setTimeout(wear)); wear(); await ask("ready"); }
// again after the person was in the phone's settings
export const look = () => (app ? ask("ready").catch(() => {}) : null);
