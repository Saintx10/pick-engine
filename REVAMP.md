# Blackbox UI/UX revamp

New session? Read this first, then carry on from the first phase not marked DONE.
Rules: new interface from scratch (no reuse of old screens, styles or components); sci-fi inspired, original;
minimal, clean, little text, mobile first, fast; highly interactive; every club shows its logo; every feature
kept except the chat box; no confidence, no safer/balanced/bold; backend, brain, agents and database untouched;
free only; short clean code. One phase per reply.

## Phases
1. [DONE] Inventory: every screen, feature and operation (below)
2. [DONE] Design plan: sources, screens, navigation, colour, type, motion, interactions
3. [DONE] New layout, navigation, shared styles and interactions; old ones deleted
4. [DONE] Rebuild screens, one per reply: 4a BOX [DONE] · 4b PICKS + DAYS [DONE] · 4c MATCH [DONE] · 4d LIVE [DONE] · 4e SLIP + HISTORY [DONE] · 4f PLAN [DONE] · 4g FINCH [DONE] · 4h CORE + sheets [DONE]
5. [DONE] Remove leftover old UI code; merge and deploy
6. [DONE] Recheck every operation on the live app and the night run; report working or broken
7. [DONE] Fix, redeploy, confirm live; final list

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
- Phase 3 done (22 Dec): new `index.html` (shell + all shared styles) and `app.js` (data loop, alerts, slips, navigation,
  sheets, ripple, pull, swipe-to-add, count-up, ring, crests). `ui.js` and `lines.js` deleted. Views register in
  `VIEWS`, sheets in `SHEETS`, actions in `ACT` (`data-act="name:value"`). Screens show a loading scan until built.
- `plan.js` and `finch.js` still draw the old way (compat handlers in `app.js`); rebuilt in 4f and 4g.
- `memory.js` memBlock and `core.js` ORDER are old leftovers: 4c and phase 5.
- 4a done: `today.js` (ring: landed/fell/live arcs, countdown or live count or tally on tap; Kemi's line; open call;
  plan; tickets + ticket sheet; picks via shared `pickCap` in `app.js`; install card + iPhone sheet). Crests show as
  initials only in the sandbox (ESPN's image host is blocked here); the live app loads them.
- 4b done: `matches.js` (Board: calls then leans; Every match by league, folds; Days: chips incl. Early look and
  Today, date picker, that day's picks with results). Filters All/Live/To play/Done.
- 4c done: `match.js` sheet (face-off with big crests, the pick panel with +, kickoff, its score; tabs Story, Other
  bets, Live calls, Film, Memory, Numbers). Old memBlock/fillMem removed from `memory.js`. Sheets use `data-sheet`
  (not `data-name`, which opens the name screen). `askMemory` in `memory.js` has no caller (chat removed): phase 5.
- 4d done: `live.js` (count playing, month record, alerts button, call cards with tide bar and +, show all, slip from
  open calls with lock, the tide, your matches, other board matches, just now feed).
- 4e done: `build.js` (tabs Slip/Plan/History; your slip with clear/share/lock; ask by fixtures stepper + odds +
  presets, edit or lock; locked today, folding, with progress segments and share; history with counts; the sheet
  for a slip sent to you). Plan tab still draws `planHtml()` from `plan.js` until 4f.
- 4f done: PLAN drawing in `plan.js` rebuilt (have/target/odds per step with presets, steps + days, the rail of
  bets, Start; active: progress ring, the step's legs, share, End; over: ring + New plan). Old `data-plan` handler
  removed. `plan.js` and `finch.js` now load after `app.js` (they register ACT).
- 4g done: FINCH drawing in `finch.js` rebuilt (ask line + chips, the slip with stake and legs that open to their five
  checks, a match's prices with what each is worth, the record folding). Old `data-finch`/`data-fq` handlers removed;
  `data-act` values may now contain colons.
- 4h done: `mind.js` CORE sheet (people counts, the agents folding to their last note, your box: name, alerts,
  install, share; four colours; system/light/dark; how it works in six folds). Every sheet has a close button.
  Redraws keep folds open; a live sheet only skips redrawing while you type.
- Skins replaced by four signal colours (`bb-signal`, seeded per phone); old `bb-skin` ignored.

## 2. Design plan: "Night Instrument"

### Drawn from (and what was taken)
- Metropolis (1927): symmetry, the face-off of two halves → a match is two crests facing each other across a centre line.
- 2001: A Space Odyssey, Moon, Interstellar: calm voice, one eye, plain panels → one glowing ring as the Machine's presence; few words.
- Star Trek (LCARS), Oblivion, The Expanse: rounded capsules, soft translucent glass panels → capsules for picks, glass sheets.
- Alien, Severance, WarGames: terminal honesty, tiny uppercase labels → small mono captions only, never body text.
- Tron, Tron: Legacy, Ghost in the Shell: thin light lines, glow on what is live → a hairline glow only on live things.
- Arrival, Ex Machina, Her: circles, warmth, breathing → rings that fill (day progress, countdown, plan, pull-to-refresh).
- Minority Report, Iron Man, Blade Runner 2049: gesture and depth → swipe to add, sheets that rise with depth, haze behind.
- Star Wars, Dune, Andor, Battlestar Galactica: functional readouts, muted palette, one signal colour → mostly ink on night, one accent.
Nothing copied: no logos, characters, fonts or exact screens; the blend is its own.

### Look
- Colour: night `#05070b`, glass panels `rgba(255,255,255,.04)` with a 1px edge `rgba(255,255,255,.08)`, ink `#e9eef5`,
  dim `#8a93a3`. One signal colour per phone, seeded from its random number (ion `#6cf0ff`, ember `#ffb547`,
  aurora `#9dff8a`, nova `#c9a2ff`), changeable in CORE. Landed `#5be38f`, fell `#ff5a6e`. Light mode: paper `#f4f5f7`, same rules.
- Type: system sans (SF / Roboto / Segoe), large and clear; tabular numbers for odds and scores; 10px mono uppercase
  captions only. Three sizes: 32 (hero numbers), 17 (names, picks), 12 (captions).
- Space: 20px edges, 12px between capsules, one idea per capsule. No borders where space does the job.
- Crests everywhere a club appears, 28px in lists, 64px on the match face-off; a lettered disc only when ESPN has none.

### Screens and navigation
- Dock: a floating glass capsule at the bottom, 5 icons with labels that appear on the active one:
  TODAY · MATCHES · LIVE · BUILD · FINCH. CORE opens from the ring button top-right. The slip rides as a small
  capsule above the dock when it holds picks.
- TODAY: the Ring (day progress as arcs: landed, fell, live; countdown or live count inside, tap to cycle), Kemi's
  line under it, then the day's picks as capsules (crest v crest, pick, odds), tickets as two wide capsules, plan capsule.
- MATCHES: segmented BOARD · EVERY MATCH · DAYS, filter chips, capsules grouped by league; DAYS is a horizontal date strip (EARLY LOOK marked).
- MATCH: a full sheet rising from the tapped capsule. Face-off (crests, score/clock), the pick in a glowing capsule
  with odds and +, then tabs STORY · OTHER BETS · FILM · MEMORY · NUMBERS so only one block shows at a time.
- LIVE: one status line, alerts switch, call cards (crests, tide line, call, odds, +), slip from open calls, tide list, feed.
- BUILD: segmented SLIP · PLAN · HISTORY. SLIP: two big dials (fixtures, odds) with presets, the answer, legs, LOCK;
  current slip and locked slips. PLAN: three fields, the route as a vertical rail of steps. HISTORY: days, slips.
- FINCH: one ask line with chips, answers as capsules, the record folded.
- CORE (sheet): people, five agents as small orbs with state, your settings (name, alerts, signal colour, light/dark, install, share), how it works (short).

### Motion and interaction
- Every tap: press scales to .97 with a ring pulse from the finger; haptic tick where the phone allows.
- Sheets rise with a spring (260ms) and the page behind recedes slightly; back is swipe-down or the back gesture.
- Numbers count to their new value; odds totals roll; a changed score flashes the capsule edge.
- Live things breathe (slow glow); a new call slides in from the top with a soft chime-free buzz.
- Swipe a pick capsule right to add it to the slip (left to remove); + buttons stay for clarity.
- Pull down: the Ring fills, releases to refresh. Swipe sideways between dock screens.
- Loading: a thin scan line across empty capsules, never spinners.
- Reduced motion: all of it falls back to simple fades.
- Speed: no web fonts, no images except crests (lazy), CSS only for effects, one small JS file per area.

## 6. Recheck (live app + night run, 21 Dec 2026 ~23:40 WAT, build 2026-12-22.1)
Tested on the live site in a phone-sized browser (writes blocked: no test data in D1) and against every endpoint.

Working
- Picks and odds: 5 on the board (2 calls, 3 leans), real prices (SportyBet, DraftKings); stories on all 5.
- Predicted scores: on all 5. Tickets: THE ONE 2.09 (settled, fell); THE NUMBER: none today (correct).
- TODAY: ring, Kemi's note, tickets, picks, ticket sheet. MATCHES: board, every match (5 leagues, 6 matches, all
  with crests), days (21 chips, 20 Dec: 38 of 38 with results), early look listed.
- MATCH pages: story, other bets, live calls, memory (managers, head-to-head), numbers (lineups, stats).
- LIVE: 4 calls today, month record 425 of 567, tide and feed. Push: key served, 1 phone with alerts on.
- SLIP builder (answers honestly when nothing is left to play), PLAN (4 steps, 3 days), HISTORY, slip code lookup.
- FINCH: 53 prices on 6 matches, honest "no bet", a match's prices. Record loads.
- CORE: people counts from D1, the five agents (Ade watching, the rest ok). Version, get-app, memory, icons, SW.
- Night run: last night's (00:00 WAT, started by the worker) and the 06:39 backup succeeded; Femi and Bisi ran
  ("every source answered"). Finch runs on schedule.

Broken
1. A pick from the backup feed has no ESPN league `slug` (Trabzonspor v Kocaelispor, Super Lig): it shows "not
   started" after its 18:00 kickoff, has no numbers, and the night run will skip its result and its film.
2. Films: none exist. 20 Dec records have no `slug` (made before the rebuild), so Femi skipped them; and a finished
   day's matches can't be opened from DAYS, so the Film tab can't be reached once a day is over.
Not testable from here: a push reaching a phone; saving a slip code (would write test data to D1).

## 7. Fixes (22 Dec 2026, build 2026-12-22.2)
- A fixture from a backup feed now takes ESPN's league code from its league id (`slug_of` in `machine/freefeed.py`),
  so it is followed live, gets its numbers, its result and its film. Used by the board, the results step and Femi.
- Femi finds the league code the same way, so the 20 Dec matches get their films in tonight's run.
- DAYS: every past match opens its match page (story, film, memory, numbers); no + on past picks.

## 8. Matchday (22 Dec 2026, build 2026-12-22.3)
The look in section 2 ("Night Instrument") is replaced. Logic, brain, agents and database untouched.

- **Why no club had a crest:** the service worker fetched ESPN's pictures itself, and its own `connect-src 'self'` refused
  them. It showed only once the worker was in control, so a fresh test browser missed it. `sw.js` now leaves other sites' files to the browser
  (`tests/test_app_shell.py` guards it).
- **Look:** a match is its two clubs' own colours meeting on a diagonal, both crests large, the clock or score between.
  Pitch-green ground (`#10231c`, light `#e8eeea`), plain surfaces, one accent. Sofia Sans Extra Condensed (OFL, hosted
  here) for names, scores and odds; the phone's own font for the rest. Crests sit on white. Sentence case.
- **Shared parts** (`app.js`): `banner` (large match), `matchCard` + `pickStrip` (a match in a list), `kit` (both clubs'
  colours, the away side changes when they clash), `crestS`, `league`, `picksList`, `waiting`.
- **`app/clubs.json`** (`machine/clubs.py`): crest id, colours and league badges, for old slips and past days.
- **Today** leads with the match that matters now, and shows the leans on a day with no calls. **Settings** come first in the orb's sheet.
- **Fixed on the way:** closing a match no longer throws the list back to the top; folds no longer mix between a screen and
  a sheet; a slow answer for one day no longer lands on another; a failed load says so with Try again; offline says so;
  the name can be skipped; sheets close by swipe down or Escape.
- **Films:** pressure bars sit above or below the line; where ESPN keeps only the main events (27 of 87 films so far), the
  sheet says so instead of counting the goals as every attempt.

## 9. Orbit (22 Dec 2026, build 2026-12-22.4)
Sections 2 and 8's looks are replaced. Admin: minimal, sci-fi, all in JavaScript. Logic, brain, agents and database untouched.

- **All JavaScript:** `index.html` only loads scripts. `theme.js` sets every style before the first paint, `shell.js` builds
  the frame, `orbit.js` is the dial. No framework, no build step.
- **The dial:** the day's matches in kickoff order as crests on a ring. Turn it (finger, tap, arrow keys); the match at the
  top fills the centre with its clock or score, and its pick reads underneath. The inner line is both clubs' colours and fills with the
  minutes while a match is played. It draws only while something moves.
- **Rules of the look:** no cards or boxes, only space and hairlines; circles are the only shape; ink on a slate ground
  (`#141a21`, light `#eef1f2`); one light (`--sig`, amber unless changed) that only ever means live or needing you now. Jura (OFL, hosted here) for
  numbers and titles. Crests use ESPN's own dark-ground versions in dark mode. Pages open like an iris from the finger.
- **Drawn from, as principles only** (no logo, character, font or screen copied): 2001 and Moon, one calm light and few words;
  Interstellar and The Expanse, orbital charts read by turning; Arrival, meaning held in a circle; Oblivion and Ex Machina, thin line and
  bare space; Minority Report, the hand moves the data; Alien and Andor, readouts that say only what is needed; Tron, colour as a line of light;
  Her, a quiet voice; Gattaca and THX 1138, empty rooms; Blade Runner 2049, one warm colour in a cold one.

## 10. Poster (22 Dec 2026, build 2026-12-22.6)
Admin: the dial, colours and lettering of section 9 go, and things must be easy to find; "go abstract". `orbit.js` is gone.

- **Structure:** HOME is one match on a poster with its pick, the rest as small posters, then four labelled ways on (build a slip, follow
  a plan, your history, past results). MATCHES is one page: a day strip, then All, Picks, Live, To play, Finished, by league. The bar names
  every place under its icon. A pick's price is the button that adds it. Pages have a Back button.
- **Abstract:** `art.js` cuts each match a poster of flat shapes from both clubs' colours, placed by a number made from their names: the same
  match always gets the same picture. It carries no hint about the pick (rule 7: no confidence shown). One shape drifts while the match is live.
- **Look:** white by day, deep violet by night; one button colour (blue-violet by day, yellow by night; three others in settings); red means live. Schibsted Grotesk (OFL, hosted here).
- **Fixed:** asking Finch before its prices arrive no longer sticks on "hasn't priced today".
- The app icon matches the new mark on the web. The Android app's own icon and splash still need a release.
