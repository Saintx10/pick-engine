// THE GUIDE: five short cards the first time Nod is opened. Skipped with one tap, and there again under You.
import { icon, face } from "./ui.js";
import { stairs } from "./climb.js";
import { looks, me } from "./me.js";
import { asked } from "./nudge.js";

const row = (t, w, say, a, b, p) => `<li class="line ${t}"><span class="${w === "good" || w === "bad" ? `badge ${t}` : "clock"}">${icon[w] || w}</span><span class="what"><b>${say}</b><small>${a} v ${b}</small></span><span class="price">${p}</span></li>`;
const CARDS = [
  () => `<ul class="panel list" aria-hidden="true">${row("good", "good", "Home to win", "Lions", "Bears", "1.52")}${row("bad", "bad", "Over 2.5 goals", "Reds", "Blues", "1.44")}${row("wait", "20:00", "Away +4.5", "Kings", "Suns", "1.36")}</ul><h1>One pick for every match</h1><p>Today has the best six, and One Fifty: the surest slip near 1.50. Tap a price to put that pick on your own slip. Green is landing, red is not.</p>`,
  () => `<div aria-hidden="true"><p class="huge">5.00</p><div class="quick" style="margin-top:1.5rem">${[2, 5, 20, 100].map((n) => `<button tabindex="-1" aria-pressed="${n === 5}">${n}</button>`).join("")}</div></div><h1>Tailor: say the odds</h1><p>Pick a number, tap one sport or several, and Nod cuts you a slip that comes to it.</p>`,
  () => `<div class="panel" style="padding:1.25rem" aria-hidden="true">${stairs(8, 3)}</div><h1>Climb: a plan for your stake</h1><p>Stake, win, stake it all again. Nod plans the steps, makes the slip for each one, and keeps count. You can run more than one. A miss ends a climb, so go easy.</p>`,
  () => `${looks()}<h1>Make it yours</h1><p>Six worlds, each in light and dark. Tap one now, or change it later under You.</p>`,
  () => `<div class="faces" style="display:flex" aria-hidden="true">${["tobi", "kemi", "zee", "dayo"].map((n) => face(n)).join("")}</div><h1>Put your name on it</h1><p>A profile keeps your slips, gives you a rating out of 10, and lets you follow people, see their slips and ask them for tips. Free: a name and a password, no email.</p>`,
];
let at = 0;
export function guide(d, start = true) {
  if (start) at = 0; const last = at === CARDS.length - 1;
  d.innerHTML = `<div class="bar"><span class="dots" role="img" aria-label="${at + 1} of ${CARDS.length}">${CARDS.map((_, i) => `<i${i === at ? ' class="at"' : ""}></i>`).join("")}</span><button class="link" data-do="${last || me ? "guide-end" : "guide-skip"}">${last ? "Close" : "Skip"}</button></div><div class="show">${CARDS[at]()}</div><div class="foot">${last && !me ? `<button class="btn" data-do="guide-join">Create my profile</button><button class="btn quiet" data-do="guide-end">Not now</button>` : `<button class="btn" data-do="${last ? "guide-end" : "guide-next"}">${last ? "Start" : "Next"}</button>`}</div>`;
  if (last && !me) asked("join");
  if (!d.open) d.showModal(); d.focus({ preventScroll: true });
}
export const step = (d, n) => { at = Math.min(CARDS.length - 1, Math.max(0, at + n)); guide(d, false); };
