// NUDGES: how Nod says "make a profile" and "get the app" without becoming a pest. Everything about how often is in this file.
// Always there: the two buttons at the top, a line above the bottom bar that says to get the app, and a strip on Today. Put away, they are back the next day. And a question that waits for a quiet moment: two a day at
// most, hours apart, never the same one twice in a day. Doing the thing ends it at once.
import { icon, face, store, phoneOS, plural } from "./ui.js";

export const who = { me: () => null, site: false, bell: () => false, ask: () => "" };                                       // filled in by app.js: is there a profile, and is this the website rather than the app
const WAIT = [0, 1, 1, 2], REST = 1, APART = 3 * 36e5, today = () => Math.floor((Date.now() + 36e5) / 864e5), get = () => store.get("nudge", {}), put = (x) => store.set("nudge", { ...get(), ...x });
const times = (k) => get()[k] || { n: 0, at: 0 }, due = (k) => today() - times(k).at >= (WAIT[times(k).n] ?? 2), quiet = () => get().day !== today() || (get().two !== today() && Date.now() - (get().when || 0) > APART), spoke = () => put({ ...(get().day === today() ? { two: today() } : { day: today() }), when: Date.now() });
export const asked = (k) => { if (times(k).at !== today()) put({ [k]: { n: times(k).n + 1, at: today() } }); };
const wants = { bell: () => who.bell(), join: () => !who.me(), app: () => who.site && phoneOS !== "other" && today() - (get().got || 0) >= 2 };
export const got = () => put({ got: today() });                                            // downloaded: enough about the app, unless they are still here in two days
export const rest = (k) => put({ [`${k}Off`]: today() });                                  // the strip was put away

/* ---------- the words ---------- */
const shut = `<button class="round shut" data-do="shut" aria-label="Close">${icon.shut}</button>`, later = `<div class="links"><button class="link" data-do="shut">Not now</button></div>`;
const why = (l) => `<ul class="why">${l.map(([i, b, s]) => `<li>${icon[i]}<span><b>${b}</b><small>${s}</small></span></li>`).join("")}</ul>`;
const KEEP = ["history", "Keep your slips", "New phone or lost phone, sign in and they're all there"], REASONS = [KEEP, ["people", "See what others are on", "Follow them, message them, send them yours"], ["star", "Get your rating", "Out of 10, from the slips you land and miss"]];
const join = (saved) => `${shut}<h1>${saved ? "Saved on this phone only" : "Make your profile"}</h1><p class="quiet">${saved ? "Clear your browser or lose the phone, and it's gone. A profile keeps it for you." : "Nod is better with your name on it."}</p>${why(saved ? REASONS.slice(1) : REASONS)}<button class="btn" data-do="ask-join">Create my profile</button><p class="fine">Free. Just a name and a password. No email, no phone number.</p>${later}`;
const boxed = /; wv\)|instagram|FBAN|FBAV|tiktok|musical_ly|snapchat/i.test(navigator.userAgent), chrome = () => `intent://${location.host}/#Intent;scheme=https;package=com.android.chrome;end`;
export function appHTML(install, asking) {
  const no = asking ? later : "", x = `${shut}<img class="app" src="/icon.svg" alt="">`;
  if (phoneOS === "ios") return `${x}<h1>Nod on your iPhone</h1>${asking ? `<p class="quiet">One tap to open, and it can tell you when your slip lands.</p>` : ""}<ol><li>Open this page in Safari</li><li>Tap Share</li><li>Tap Add to Home Screen</li></ol>${no}`;
  // inside WhatsApp, Instagram or TikTok nothing can be installed and no alert arrives: first out of there
  if (phoneOS === "android") return `${x}<h1>Put Nod on your phone</h1><p class="quiet">Free, and smaller than a photo.</p>${why([["today", "Opens at once", "It lives on your phone, not in the browser"], ["bell", "Know when your slip lands", "Alerts from Nod itself. Answer a message without opening it"], ["people", "Climb with your friends", "See every step the moment it lands"]])}${boxed ? `<a class="btn" href="${chrome()}">Open in Chrome to install</a><a class="btn quiet" href="/nod.apk" download>Download the file</a>` : install ? `<button class="btn" data-do="install">Install</button><div class="links"><a class="link" href="/nod.apk" download>Download the file instead</a></div>` : `<a class="btn" href="/nod.apk" download>Download</a>`}${no}`;
  return `${shut}<img class="qr" src="/qr.svg" alt="A code for nodpicks.pages.dev"><h1>Scan with your phone</h1><p class="quiet">It opens Nod there, ready to download on Android.</p><a class="btn quiet" href="/nod.apk" download>Download the file here</a>`;
}
// the part where people get lost: the file is there, and now what
export const steps = () => `${shut}<img class="app" src="/icon.svg" alt=""><h1>Now install it</h1><ol><li>Open Nod.apk when it's down, from your notifications or Downloads</li><li>If your phone asks, allow your browser to install apps</li><li>Tap Install, then Open</li></ol><p class="fine">Your phone may ask if you're sure. It does that for any app from outside the Play Store. Nothing downloading? Open nodpicks.pages.dev in Chrome and try there.</p><button class="btn quiet" data-do="shut">Got it</button>`;

// what is new, said once to whoever knew Nod before it. Change NEWS and the words, and it is said again.
const NEWS = 11; export const known = () => store.set("news", NEWS);
export function news() {
  if (store.get("news", 0) >= NEWS) return ""; known(); spoke();
  store.set("marks", ["build"]);
  return `${shut}<h1>New in Nod</h1>${why([["today", "A new look", "The sun comes up wherever you are in Nod. The little moon reaches the front when the One Fifty starts"], ["slips", "A SportyBet code for any slip", "Tap it, and the whole slip opens on SportyBet"], ["climb", "Your climb, your way", "Choose how many matches and what each pays. Swap a pick, take one off, add your own"], ["people", "Climb with a whole group", "Send your climb to a group and whoever wants to gets on"], ["swap", "Refresh", "Pull any page down, or tap the two arrows at the top"]])}<button class="btn" data-do="shut">Let me see</button><div class="links"><button class="link" data-do="guide">Show me round</button></div>`;
}

/* ---------- when ---------- */
// a quiet moment: the one asked least goes first
export function next(install) {
  if (!quiet()) return null; const k = ["bell", "app", "join"].filter((x) => wants[x]() && due(x)).sort((a, b) => times(a).n - times(b).n)[0]; if (!k) return null;
  spoke(); asked(k); return k === "bell" ? [who.ask()] : k === "join" ? [join()] : [appHTML(install, true), "phone"];
}
// right after a slip is saved without a profile: the best reason there is. The first time, and again a few days on.
export function saved() { if (!wants.join() || !due("saved")) return null; spoke(); asked("saved"); return join(true); }
// right after signing in on the website: the app is the next step
export function welcome(install) { const k = ["bell", "app"].find((x) => wants[x]() && times(x).at !== today()); if (!k) return null; spoke(); asked(k); return k === "bell" ? who.ask() : appHTML(install, true); }

const tip = (k, pic, name, say, go, does) => `<section class="panel tip">${pic}<p><b>${name}</b><small>${say}</small></p><button class="mini" data-do="${does}">${go}</button><button class="put" data-do="tip-off" data-k="${k}" aria-label="Not now">${icon.shut}</button></section>`;
export function strip() {
  const k = ["join"].find((x) => wants[x]() && today() - (get()[`${x}Off`] || 0) >= REST); if (!k) return "";
  return tip(k, `<span class="faces">${["tobi", "kemi"].map((n) => face(n)).join("")}</span>`, "Make your profile", "Get a rating, follow people, ask for tips", "Join", "ask-join");
}
// the line above the bottom bar, on every page, for whoever is still on the website (or in the first app, which was the website in a frame: `old`)
export const line = (old) => ((old || wants.app()) && today() - (get().appOff || 0) >= REST ? `<img src="/icon.svg" alt="" width="36" height="36"><p><b>${old ? "Nod has a new app" : phoneOS === "ios" ? "Put Nod on your iPhone" : "Get the Nod app"}</b><small>${old ? "Faster, with alerts of its own" : phoneOS === "ios" ? "On your Home Screen, free" : "Free, with alerts of its own"}</small></p><button class="mini" data-do="${old ? "new-app" : "get"}">Get it</button><button class="put" data-do="tip-off" data-k="app" aria-label="Not today">${icon.shut}</button>` : "");
export const unsafe = (n) => (n && !who.me() ? `<section class="panel tip"><p><b>${n === 1 ? "This slip is" : `These ${plural(n, "slip")} are`} on this phone only</b><small>A profile keeps ${n === 1 ? "it" : "them"} safe</small></p><button class="mini" data-do="ask-join">Keep ${n === 1 ? "it" : "them"}</button></section>` : "");
