// ALERTS on this phone: turned on by the person, never by the app. The sending is people/push.js and people/alerts.js.
import { icon, store, toast } from "./ui.js";
import { api, me } from "./me.js";
import * as Phone from "./phone.js";

export const can = Phone.app || "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
// granted, denied, or not asked yet. In the app for Android the phone itself says so
const may = () => (Phone.app ? (Phone.state.allowed ? "granted" : store.get("refused", 0) ? "denied" : "default") : Notification.permission);
const apple = /iphone|ipad|ipod/i.test(navigator.userAgent), ALL = { on: false, slips: true, people: true, fifty: true, six: true, live: true, news: true }, get = () => ({ ...ALL, ...store.get("alerts", {}) }), put = (x) => { const a = { ...get(), ...x }; store.set("alerts", a); return a; };
export const on = () => can && get().on && may() === "granted" && (!Phone.app || !!Phone.state.sub);
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const worker = () => Promise.race([navigator.serviceWorker.ready, new Promise((_, no) => setTimeout(() => no(new Error("Close Nod, open it again, then try once more")), 9000))]);
const mine = async () => (Phone.app ? Phone.state.sub : (await worker()).pushManager.getSubscription());

// ask the browser for an address for this phone, and tell the server what it wants
async function address(key) {
  if (Phone.app) return (await Phone.ask("alerts", { key })).sub;
  const r = await worker(), want = bytes(key); let s = await r.pushManager.getSubscription(); const has = s?.options?.applicationServerKey && new Uint8Array(s.options.applicationServerKey);
  if (s && has && !(has.length === want.length && has.every((x, i) => x === want[i]))) { await s.unsubscribe(); s = null; }
  s ||= await r.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: want }); return s.toJSON();
}
async function register() {
  const s = await address((await api("alertkey")).key), a = get(), was = store.get("alertsAt", ""); if (!s) throw new Error("permission");
  await api("alerts", { sub: s, prefs: { slips: a.slips, people: a.people, fifty: a.fifty, six: a.six, live: a.live, news: a.news }, old: was && was !== s.endpoint ? was : null }); store.set("alertsAt", s.endpoint);
}
async function inApp() {
  if (may() === "denied") { Phone.tell("settings"); return false; } toast("Turning alerts on");
  try { await register(); store.set("refused", 0); put({ on: true }); toast("Alerts are on"); return true; } catch (e) { if (!Phone.state.allowed) store.set("refused", 1); toast(Phone.state.allowed ? e.message : "Alerts are off. Turn them on here whenever you like."); return false; }
}
export async function turnOn() {
  if (Phone.app) return inApp(); const p = await Notification.requestPermission(); if (p !== "granted") { toast(p === "denied" ? "Alerts are blocked. Allow them for Nod in your phone's settings." : "Alerts are still off"); return false; }
  toast("Turning alerts on");
  try { await register(); put({ on: true }); toast("Alerts are on"); return true; } catch (e) { toast(/permission|push service|registration failed/i.test(e.message) ? "This browser wouldn't allow it. Try again later." : e.message); return false; }
}
export async function turnOff() { put({ on: false }); try { const s = await mine(); if (s) { await api("silence", { endpoint: s.endpoint }).catch(() => {}); if (Phone.app) { Phone.tell("silence"); Phone.state.sub = null; } else await s.unsubscribe(); } } catch { /* off here all the same */ } store.set("alertsAt", ""); toast("Alerts are off"); }
export async function choose(kind, yes) { put({ [kind]: yes }); if (on()) try { await register(); } catch (e) { put({ [kind]: !yes }); toast(e.message); } }
// after signing in or out, and now and then: the server knows whose phone this is
let who; export const renew = async () => { if (!on() || who === (me?.name || "")) return; try { await register(); who = me?.name || ""; } catch { /* next time */ } };
export const endpoint = async () => (on() ? (await mine().catch(() => null))?.endpoint : undefined);
// a slip that belongs to no profile (or a step of a climb) is followed by this phone itself
export async function follow(sid, label = "") { try { const e = await endpoint(); if (e && sid) { await api("watch", { sid, endpoint: e, label }); store.set("watched", [sid, ...store.get("watched", [])].slice(0, 20)); } } catch { /* then without alerts for this one */ } }
// the alerts on the phone that have done their work go from its list as soon as Nod is open. Messages nobody has read yet stay
const DONE = ["today", "live", "call", "idea", "look", "crowd", "done", "night", "mine"]; let sweeping = false;
export async function sweep() {
  if (!can || sweeping || document.hidden) return; sweeping = true;
  try {
    const there = Phone.app ? null : await (await navigator.serviceWorker.getRegistration())?.getNotifications() || []; if (there && !there.length) return; const { read, wait } = me ? await api("shown") : { read: [], wait: [] };
    if (there) there.filter((n) => !wait.includes(n.tag)).forEach((n) => n.close()); else for (const tag of [...DONE, ...read, ...store.get("watched", []).map((s) => `slip-${s}`)]) Phone.tell("clear", { tag });
  } catch { /* the next time Nod is opened */ } finally { sweeping = false; }
}
export async function unfollow(sid) { try { const e = await endpoint(); if (e && sid) await api("watch", { sid, endpoint: e, off: true }); } catch { /* nothing lost */ } }

/* ---------- on screen ---------- */
const flip = (k, name, note, yes) => `<li><label class="row"><span class="grow"><b>${name}</b>${note ? `<small>${note}</small>` : ""}</span><input class="switch" type="checkbox" role="switch" data-alert="${k}"${yes ? " checked" : ""}></label></li>`;
export function box() {
  if (!can) return apple ? `<h2 class="head">Alerts</h2><div class="panel row">${icon.bell}<span class="grow"><b>One step first</b><small>Add Nod to your Home Screen, open it from there, and alerts can be turned on here.</small></span></div>` : "";
  const a = get(), yes = on(); return `<h2 class="head">Alerts</h2><ul class="panel rows">${flip("on", "Alerts on this phone", yes ? "" : may() === "denied" ? "Blocked. Allow them for Nod in your phone's settings" : "Off", yes)}${yes ? flip("slips", "My slips", "Every match that lands, and how it ends", a.slips) + flip("fifty", "One Fifty", "When it's ready, in the morning", a.fifty) + flip("six", "The Six", "When it's ready, before the first one starts, and how it ended", a.six) + flip("live", "Live", "When Nod sees something in a match the price has missed. A few a day at most", a.live) + flip("people", "People", me ? "Messages, followers, and new slips from people you follow" : "Needs a profile", a.people) + flip("news", "From Nod", "What people are on, steps that wait, what's on tonight", a.news) : ""}</ul>`;
}
// once, right after the first slip is saved: the moment it makes sense
export const worth = () => can && !on() && may() === "default" && !store.get("alertsAsked", 0);
export const could = () => can && !on() && may() === "default";
export const question = () => { store.set("alertsAsked", 1); return `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button><h1>Let Nod tell you</h1><p class="quiet">Today's picks, your slips as they land, your friends' steps, and a few words through the day about what's on. Never at night. Choose what you hear under You.</p><button class="btn" data-do="alerts-on">Turn on alerts</button><div class="links"><button class="link" data-do="shut">Not now</button></div>`; };
