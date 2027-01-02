// THE ALARM: GitHub's own timers can be hours late, so Cloudflare wakes the brain on the minute. It does nothing else.
// 23:30 Lagos: football, tennis and rugby have been played, so they study. 07:30: the same for America's sports. 00:10 and 07:45: the brain's run,
// which picks with what has just been learned (and waits for it if it must).
// Every 15 minutes: a match about to start gets its final look. Every half hour while a match has just ended or is about to begin:
// results and fresh prices. In the quiet hours, prices every two hours.
// Every 2 minutes: a knock on the profile server (functions/api, "tick"), which marks slips and sends the alerts. If the owner asked
// for prices and results to be read now (the owner's app, desk/), the answer says so.
// While football is on, the brain watches it (live.yml, started at the quarter of an hour before); every 2 minutes what it sees is carried into the app (people/live.js).
// Every 10 minutes: the helpers (people/helpers.js) look at everything and put right what they can. What the owner asked them goes at the next knock,
// and now and then one of them thinks of something by itself: a result that stays away, the day before, the news about today's best picks (people/talk.js, mind).
// Needs the secret GH_TOKEN (allowed to start this project's Actions), already set on this worker.
import { orders, round } from "../people/helpers.js"; import { mind, rehearse } from "../people/talk.js"; import { carry, start_ } from "../people/live.js";
const REPO = "Saintx10/pick-engine";

async function start(env, file, inputs = {}) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${file}/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "pick-engine-alarm" },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (!r.ok) throw new Error(`${file}: ${r.status} ${(await r.text()).slice(0, 200)}`);
}

export function due(board, now) {
  return (board.picks || []).some((p) => {                 // only football has a final look: line-ups
    const wait = Date.parse(p.kickoff) - now;
    return (p.sport || "football") === "football" && !p.late && wait > 0 && wait < 70 * 60e3;
  });
}

export function open(board, now) {
  const quiet = new Date(now).getUTCHours() % 2 === 0 && new Date(now).getUTCMinutes() === 0;
  return (board.picks || []).some((p) => {
    const since = now - Date.parse(p.kickoff);
    return since < 0 ? since > -(quiet ? 14 : 1.5) * 3600e3 : !p.result && since > 100 * 60e3 && (since < 6 * 3600e3 || (quiet && since < 24 * 3600e3));
  });
}
// whose day is over at this quarter of an hour (UTC), so that they can learn from it
export const learns = (t) => ({ "22:30": ["football", "tennis", "rugby"], "06:30": ["basketball", "hockey", "gridiron"] })[new Date(t).toISOString().slice(11, 16)];

export default {
  fetch: (request, env) => env.ASSETS.fetch(request),
  async scheduled(event, env) {
    if (event.cron === "10 23 * * *") return start(env, "brain.yml");
    if (event.cron === "45 6 * * *") return start(env, "brain.yml");
    if (event.cron === "*/2 * * * *") {
      let wake = false;
      for (let i = 0, sent = 99; i < 10 && sent >= 30; i++) {           // a morning with many phones takes more than one knock
        const r = await fetch("https://nodpicks.pages.dev/api/tick"); if (!r.ok) throw new Error(`tick: ${r.status}`);
        const x = await r.json(); sent = x.sent || 0; wake ||= x.wake;
      }
      if (wake) await start(env, "late.yml");
      const now = await (await env.ASSETS.fetch("https://alarm/board.json")).json(); await carry(env, now, event.scheduledTime).catch((e) => console.error("live", e));
      const go = (file, inputs) => start(env, file, inputs); await orders(env, go); await round(env, go); await rehearse(env); return mind(env);
    }
    const who = learns(event.scheduledTime); if (who) await start(env, "study.yml", { sports: JSON.stringify(who) });
    const board = await (await env.ASSETS.fetch("https://alarm/board.json")).json();
    await start_(env, board, (file) => start(env, file), event.scheduledTime).catch((e) => console.error("live", e));
    const half = new Date(event.scheduledTime).getUTCMinutes() % 30 === 0;
    if (due(board, event.scheduledTime) || (half && open(board, event.scheduledTime))) return start(env, "late.yml");
  },
};
