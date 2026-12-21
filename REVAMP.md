# Blackbox UI/UX revamp

New session? Read this first, then carry on from the first phase not marked DONE.
Rules: new interface from scratch (no reuse of old screens, styles or components); sci-fi inspired, original;
minimal, clean, little text, mobile first, fast; highly interactive; every club shows its logo; every feature
kept except the chat box; no confidence, no safer/balanced/bold; backend, brain, agents and database untouched;
free only; short clean code. One phase per reply.

## Phases
1. [DONE] Inventory: every screen, feature and operation (below)
2. [ ] Design plan: sources, screens, navigation, colour, type, motion, interactions
3. [ ] New layout, navigation, shared styles and interactions; old ones deleted
4. [ ] Rebuild screens, one per reply: 4a BOX · 4b PICKS + DAYS · 4c MATCH · 4d LIVE · 4e SLIP + HISTORY · 4f PLAN · 4g FINCH · 4h CORE + sheets
5. [ ] Remove leftover old UI code; merge and deploy
6. [ ] Recheck every operation on the live app and the night run; report working or broken
7. [ ] Fix, redeploy, confirm live; final list

## 1. Inventory (21 Dec 2026)

### App files (`app/`)
- `index.html` (styles + shell), `ui.js` (all screens), `core.js` (logic: slips, locks, readAsk/slipFor, live slip),
  `plan.js` (PLAN), `finch.js` (Finch), `memory.js` (THE MEMORY on the phone), `lines.js` (greeting lines),
  `sw.js` (offline cache + push), `manifest.webmanifest`, icons. Logic in `core.js`, `plan.js` and `memory.js` is
  kept; only the drawing is rebuilt.

### Screens and features
| Screen | Features |
|---|---|
| First open | Ask the person's name (kept on the phone); install card (Android APK / iPhone Home Screen steps) |
| Top bar | Clock, LIVE indicator with open-call count, light/dark switch |
| BOX (today) | Greeting + name; radar of the board (blips open matches); counts: picks, landed/fell, live or countdown to next kickoff; progress bar of the day; Kemi's note; open live call banner; plan card; two tickets (THE ONE / THE NUMBER: odds, state, legs); tonight's picks (first 6 + ALL) |
| PICKS | Three sides: THE BOARD (calls), EVERY MATCH (all leagues from ESPN, grouped, folded), DAYS; filters ALL / LIVE / TO PLAY / DONE; each row: time or score, crests, teams, pick, odds, PLAY/NO BOOK/state, "on N slips" |
| DAYS | Date picker + 14 day chips (tomorrow = EARLY LOOK); that day's picks with results and landed/fell counts |
| MATCH | Crests, score/clock, THE PICK (label, bookmaker market, odds, bookmaker or "the Machine's own", PLAY IT, +); kickoff; predicted score; missing players; story; other ways to play it (+ each); Femi's film (pressure strips, totals, reel); live calls in the match (+); THE MEMORY (season, home/away, scored first, late goals, manager, head-to-head); form (last 5), the numbers (stats bars), lineups. Not-read fixtures: same without the pick |
| LIVE | Status line + live record this month; turn on alerts (iPhone note); call cards (crests, state, tide bar, why, call, odds, +), 5 then SHOW ALL, yours first; one slip from the open calls (1.5/2/3/5, LOCK); THE TIDE per playing match; your matches; other board matches (fold); JUST NOW feed (goals, landed, fell, turning) with toasts and vibration |
| SLIP | In-progress slip (legs, remove, total, state, CLEAR / SHARE / LOCK); ask for a slip: fixtures stepper + odds + presets ("10 fixtures 100 odds"...), Machine's answer, legs, EDIT / LOCK; locked today (followed live, share); people's slip count today; MY HISTORY |
| HISTORY | Past locked slips by day, landed/fell counts, each slip's legs and results (60 days on the phone) |
| PLAN | Have / target / odds per step; route words + days + full bet lineup; START; active: now, target, steps left, today's step (auto-built and locked, followed live), END; done/fell/ended + NEW; link to SLIP |
| FINCH | Ask box + preset chips; answers: a match's odds (Finch prices with "worth", lit when they clear the bar, plus the Machine's board prices) or a slip (legs with price/probability/edge/evidence/size, total, stake per ₦100,000, SHARE); today's lines that clear the bar; THE RECORD (fold: Brier, log loss, trades, outcome minus price, CLV, drawdown, calibration) |
| CORE | THE MIND: people counts (today/week/month/all/app/alerts/slips), live record, the five agents (state dot, role, latest memory); your box (name, alerts, my slip, history, install, share); look (4 skins + system/light/dark); how it works; care line |
| Sheets | Ticket view (legs, COPY/SHARE); slip sent to you (#s= link or #c= code: ADD / LOCK); iPhone install steps |
| Everywhere | Club crests on every team (initial badge if none); slip chip above tabs (total or locked count); toasts; ripple on tap; pull to refresh; swipe between tabs; view transitions; deep links (#live, #plan, #finch...); Android app bridge (VigilApp: slip, copy) |

### Operations behind them
| Operation | Where |
|---|---|
| Day's board, tickets, live states, half-time/live calls, tides, pulse, live record, Kemi's note | `GET /api/tickets` (worker reads `latest.json` + `tickets.json`, ESPN/LiveScore live) |
| Every match today (2 parts) | `GET /api/fixtures?part=0,1` |
| Match page form / numbers / lineups | `GET /api/match?slug&id` |
| Any day's board, tomorrow's early look | `boards/index.json`, `boards/<date>.json` |
| Films | `films/<fixture>.json` (Femi, night run) |
| THE MEMORY | `memory/*` downloaded once, then deltas (`memory.js`) |
| Finch | `finch/today.json`, `finch/record.json` (`the-finch.yml`, 4 a day) |
| Agents + people counts | `GET /api/mind` |
| Push alerts on / heal | `GET/POST /api/push` (sealed address in D1); service worker shows them, tap routes |
| Live calls feed for push | `/api/calls`, cron every minute (`watch`) |
| Slip saved + share code, pulse | `POST /api/slip`, `GET /api/slip?c=` |
| Usage / visits | `POST /api/e`, `POST /api/hello` |
| Version | `GET /api/version` |
| Android app | `GET /get-app` |
| Admin console (not part of this revamp) | `/admin`, `/api/admin/*` |
| Night run | `daily.yml` (results, memory, grade+learn, Femi, board, early look, Wikipedia, Bisi, tickets), started by the worker cron |

### Open
- Nothing yet.
