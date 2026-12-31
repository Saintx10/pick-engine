// NUDGES: how Nod says "make a profile" and "get the app" without becoming a pest. Everything about how often is in this file.
// Always there: the two buttons at the top. Now and then: a strip on Today that can be put away, and a question that waits for a quiet moment, once a day at most.
// After a no it waits longer each time, and after four it stops asking. Doing the thing ends it at once.
import { icon, face, store, phoneOS, plural } from "./ui.js";

export const who = { me: () => null, site: false, bell: () => false, ask: () => "" };                                       // filled in by app.js: is there a profile, and is this the website rather than the app
const WAIT = [0, 1, 3, 7], REST = 3, today = () => Math.floor((Date.now() + 36e5) / 864e5), get = () => store.get("nudge", {}), put = (x) => store.set("nudge", { ...get(), ...x });
const times = (k) => get()[k] || { n: 0, at: 0 }, due = (k) => times(k).n < WAIT.length && today() - times(k).at >= WAIT[times(k).n];
export const asked = (k) => { if (times(k).at !== today()) put({ [k]: { n: times(k).n + 1, at: today() } }); };
const wants = { bell: () => who.bell(), join: () => !who.me(), app: () => who.site && phoneOS !== "other" && !get().got };
export const got = () => put({ got: 1 });                                                  // downloaded: enough about the app
export const rest = (k) => put({ [`${k}Off`]: today() });                                  // the strip was put away

/* ---------- the words ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, later = `<div class="links"><button class="link" data-do="shut">Not now</button></div>`;
const why = (l) => `<ul class="why">${l.map(([i, b, s]) => `<li>${icon[i]}<span><b>${b}</b><small>${s}</small></span></li>`).join("")}</ul>`;
const KEEP = ["history", "Keep your slips", "New phone or lost phone, sign in and they're all there"], REASONS = [KEEP, ["people", "See what others are on", "Follow them, message them, send them yours"], ["star", "Get your rating", "Out of 10, from the slips you land and miss"]];
const join = (saved) => `${shut}<h1>${saved ? "Saved on this phone only" : "Make your profile"}</h1><p class="quiet">${saved ? "Clear your browser or lose the phone, and it's gone. A profile keeps it for you." : "Nod is better with your name on it."}</p>${why(saved ? REASONS.slice(1) : REASONS)}<button class="btn" data-do="ask-join">Create my profile</button><p class="fine">Free. Just a name and a password. No email, no phone number.</p>${later}`;
export function appHTML(install, asking) {
  const no = asking ? later : "", x = `${shut}<img class="app" src="/icon.svg" alt="">`;
  if (phoneOS === "ios") return `${x}<h1>Nod on your iPhone</h1>${asking ? `<p class="quiet">One tap to open, and it can tell you when your slip lands.</p>` : ""}<ol><li>Open this page in Safari</li><li>Tap Share</li><li>Tap Add to Home Screen</li></ol>${no}`;
  if (phoneOS === "android") return `${x}<h1>Get the Nod app</h1><p class="quiet">Free, and smaller than a photo.</p>${why([["phone", "One tap to open", "No link to look for, no browser in the way"], ["bell", "Know when your slip lands", "Alerts from Nod, as each match comes in"]])}<a class="btn" href="/nod.apk" download>Download</a>${install ? `<button class="btn quiet" data-do="install">Add without downloading</button>` : ""}${no}`;
  return `${shut}<img class="qr" src="/qr.svg" alt="A code for nodpicks.pages.dev"><h1>Scan with your phone</h1><p class="quiet">It opens Nod there, ready to download on Android.</p><a class="btn quiet" href="/nod.apk" download>Download the file here</a>`;
}
// the part where people get lost: the file is there, and now what
export const steps = () => `${shut}<img class="app" src="/icon.svg" alt=""><h1>Now install it</h1><ol><li>Open Nod.apk when it's down, from your notifications or Downloads</li><li>If your phone asks, allow your browser to install apps</li><li>Tap Install, then Open</li></ol><p class="fine">Your phone may ask if you're sure. It does that for any app from outside the Play Store. Nothing downloading? Open nodpicks.pages.dev in Chrome and try there.</p><button class="btn quiet" data-do="shut">Got it</button>`;

// what is new, said once to whoever knew Nod before it. Change NEWS and the words, and it is said again.
const NEWS = 4; export const known = () => store.set("news", NEWS);
export function news() {
  if (store.get("news", 0) >= NEWS) return ""; known(); put({ day: today() });
  store.set("marks", ["build", "people", "slips"]);
  return `${shut}<h1>New in Nod</h1><p class="quiet">You asked, it's here.</p>${why([["reply", "Answer a message", "Pull it to the right. Hold it to react"], ["chat", "Write to anyone", "No need to follow them first"], ["camera", "Your picture and name", "Change both under You"], ["tailor", "More say in Tailor", "How many matches, or the odds of each"], ["music", "Seven pieces of music", "The button at the top"]])}<button class="btn" data-do="shut">Let me see</button><div class="links"><button class="link" data-do="guide">Show me round</button></div>`;
}

/* ---------- when ---------- */
// a quiet moment: the one asked least goes first
export function next(install) {
  if (get().day === today()) return null; const k = ["bell", "join", "app"].filter((x) => wants[x]() && due(x)).sort((a, b) => times(a).n - times(b).n)[0]; if (!k) return null;
  put({ day: today() }); asked(k); return k === "bell" ? [who.ask()] : k === "join" ? [join()] : [appHTML(install, true), "phone"];
}
// right after a slip is saved without a profile: the best reason there is. The first time, and again a few days on.
export function saved() { if (!wants.join() || !due("saved")) return null; put({ day: today() }); asked("saved"); return join(true); }
// right after signing in on the website: the app is the next step
export function welcome(install) { if (!wants.app() || times("app").at === today()) return null; put({ day: today() }); asked("app"); return appHTML(install, true); }

const tip = (k, pic, name, say, go, does) => `<section class="panel tip">${pic}<p><b>${name}</b><small>${say}</small></p><button class="mini" data-do="${does}">${go}</button><button class="put" data-do="tip-off" data-k="${k}" aria-label="Not now">${icon.shut}</button></section>`;
export function strip() {
  const k = ["join", "app"].find((x) => wants[x]() && today() - (get()[`${x}Off`] || 0) >= REST); if (!k) return "";
  return k === "join" ? tip(k, `<span class="faces">${["tobi", "kemi"].map((n) => face(n)).join("")}</span>`, "Make your profile", "Get a rating, follow people, ask for tips", "Join", "ask-join") : tip(k, `<img src="/icon.svg" alt="" width="40" height="40">`, "Get the Nod app", phoneOS === "ios" ? "On your Home Screen, in one tap" : "Free, and smaller than a photo", "Get it", "get");
}
export const unsafe = (n) => (n && !who.me() ? `<section class="panel tip"><p><b>${n === 1 ? "This slip is" : `These ${plural(n, "slip")} are`} on this phone only</b><small>A profile keeps ${n === 1 ? "it" : "them"} safe</small></p><button class="mini" data-do="ask-join">Keep ${n === 1 ? "it" : "them"}</button></section>` : "");
