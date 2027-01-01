// MOVING IN: everything Nod knows on this phone goes from the browser (or the first Android app, which was the browser in a frame) into the app that stands on its own.
// Here a one-time key is made, good for ten minutes; nod://arrive/<key> opens the app, and the app asks for what belongs to it.
import { icon, esc, store, toast, phoneOS } from "./ui.js";
import { api, me } from "./me.js";
import * as Phone from "./phone.js";
import * as Alerts from "./alerts.js";

const STAYS = /^nod\.(alerts|wall\.|peeked|hailed|counted|screens|nod\.app)/, MUST = /^nod\.(slips|climbs|climb|look|drafts)/;
function all() { const l = Object.keys(localStorage).filter((k) => k.startsWith("nod.") && !STAYS.test(k)).map((k) => [k, localStorage.getItem(k)]).sort((a, b) => MUST.test(b[0]) - MUST.test(a[0]) || a[1].length - b[1].length); let n = 0; return Object.fromEntries(l.filter(([, v]) => (n += v.length) < 3.2e5)); }
const step = (n, name, say, does) => `<li><i>${n}</i><div><b>${name}</b><small>${say}</small>${does}</div></li>`;
export const PAGES = {
  move: { title: "The new app", async load() {}, draw() {
    if (Phone.app) return `<div class="page thin"><div class="nothing small"><h1>You're in the new app</h1><p>Nothing left to do here.</p></div><a class="btn" href="#/today">See today</a></div>`;
    if (phoneOS === "ios") return `<div class="page thin move_"><img class="app" src="/icon.svg" alt=""><h1>Nod on your iPhone</h1><p class="quiet">The new app is for Android. Here Nod lives on your Home Screen.</p><ol class="panel steps_">${step(1, "Open Nod in Safari", "nodpicks.pages.dev", "")}${step(2, "Tap Share, then Add to Home Screen", "It opens like any other app", "")}${step(3, "Turn alerts on", "In Nod, under You, then Settings", "")}</ol></div>`;
    if (phoneOS === "other") return `<div class="page thin move_"><h1 style="margin:2rem 0 1rem">Scan with your Android phone</h1><img class="qr" src="/qr.svg" alt="A code for nodpicks.pages.dev"><p class="quiet" style="margin-top:1rem">Then tap Get app.</p></div>`;
    return `<div class="page thin move_"><img class="app" src="/icon.svg" alt=""><h1>Nod has its own app now</h1><p class="quiet">Alerts come from Nod itself, not from Chrome, and you can answer a message without opening it.</p><ol class="panel steps_">${step(1, "Get it", "Free, and smaller than a photo", `<a class="btn" href="/nod.apk" download>Download</a>`)}${step(2, "Install it", "Open Nod.apk from your downloads, then come back here. Don't open it yet", "")}${step(3, "Bring yourself along", me ? `${esc(me.name)}, your slips, climbs and chats` : "Your slips and climbs", `<button class="btn" data-do="move-now">It's installed. Move me</button>`)}</ol><p class="fine">When you're in, remove the old Nod from your phone.</p></div>`; } },
  arrive: { title: "Moving in", async load(key) {
    if (!Phone.app) return location.replace("#/today"); try { const { data } = await api("arrive", { token: key }); for (const [k, v] of Object.entries(data)) if (k.startsWith("nod.")) localStorage.setItem(k, v); store.set("guided", 1); store.set("arrived", 1); location.replace("/#/today"); location.reload(); } catch (e) { toast(e.message); location.replace("#/you"); } },
    draw: () => `<div class="page thin"><div class="nothing"><h1>Moving you in</h1><p>A moment.</p></div></div>` },
};
export const DOES = {
  async "move-now"(e) { e.disabled = true; try { const { token } = await api("move", { data: all(), endpoint: await Alerts.endpoint() }); location.href = `nod://arrive/${token}`; setTimeout(() => { if (!document.hidden) toast("Nothing opened? Install it first, step 1 and 2"); e.disabled = false; }, 2500); } catch (x) { toast(x.message); e.disabled = false; } },
  "move-from": () => Phone.tell("browser", { at: "#/move" }),
};
// the first app, still in use: once a day it says that there is a new one. `old`: that is where we are
export const word = (old) => { const d = Math.floor((Date.now() + 36e5) / 864e5); if (!old || Phone.app || phoneOS !== "android" || store.get("moveAsked", 0) === d) return ""; store.set("moveAsked", d); return `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><img class="app" src="/icon.svg" alt=""><h1>Nod has its own app now</h1><p class="quiet">This one still runs on Chrome, so your alerts come from Chrome. The new one doesn't. Your profile, slips and chats come with you.</p><a class="btn" href="#/move">Show me how</a><div class="links"><button class="link" data-do="shut">Not now</button></div>`; };
