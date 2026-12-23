# REVAMP 2 (23 Dec 2026)

The owner's ask: delete the whole interface and build a unique one from scratch; show only leagues the brain
reads; better stories; a pick logic with no mistakes or clashes; the five agents visibly at work, 24/7; Finch
rebuilt on the statistics guide (its odds for a fixture: 1.20 or more, no top); a new icon; then merge and go live.
Free only. This file says where we are. A new session reads this first.

## Phases
1. [DONE] Audit: leagues, pick logic, data, agents, Finch. Plan below.
2. [DONE] Leagues: one list of the leagues the brain reads, used by the board, every-match list, LIVE and Finch.
3. [DONE] Pick logic: rebuild the choice of a fixture's pick (rules below), with tests that catch clashes.
4. [DONE] Story: rewrite how a match is told (short, plain, every claim tied to a number that backs the pick).
5. [DONE] Agents 24/7: each agent works on the worker's clock (every minute or hour), writes what it did; the app shows it live.
6. [DONE] Finch: rebuilt on the guide; its own odds for every market of a fixture, 1.20 and up; the five checks shown.
7. [DONE] Interface: delete every screen, style and icon; build the new design from scratch (concept below).
8. [ ] Test everything (unit tests, browser on the live data, a full night run), merge, deploy, confirm live.

## 1. Audit (findings)
Leagues
- The brain watches 20 leagues + 3 European cups + 4 domestic cups + internationals (`machine/config.py` WATCH).
- The every-match list reads 44 ESPN leagues (`worker/index.js` FX_PARTS), so most of what it shows is never read.
- Finch reads its own list. Three lists, three answers: they must become one.

Pick logic (`machine/cortex/pick.py`)
- Three readings (ledger, story, echo) must agree; each is pulled halfway to the bookmaker's price. Result:
  22 Dec: 2 matches studied, 0 calls; 23 Dec: 1 studied, 0 calls; 21 Dec: 2 calls of 5, both fell.
  It is now too timid to call, while the old engine called ~40 a day across 70+ markets.
- It picks across 70+ markets (fouls, exact bookings, sending off, 1st-half handicaps...): the best "worth" among
  hundreds of markets is mostly the winner's curse (guide, section 08: many tests fool you).
- 176 of 446 recent stories don't name the pick they lead to; the predicted score is the likeliest score *given*
  the pick lands, not the likeliest score (reads as a contradiction).
- No duplicate fixtures; no sub-1.30 prices on the new engine.

Agents (live `/api/mind`)
- Kemi wrote 0 h ago; Ade, Bisi, Femi, Tunde last wrote 6-14 h ago. They run hourly/nightly, not 24/7, and the
  app shows only a one-line memory.

Finch (`thefinch/`)
- Already follows the guide: overround removed, edge vs fee + half spread + model error, Brier/log loss,
  calibration, t-stat, Bonferroni, CLV, bootstrap drawdown, quarter Kelly, 15% theme cap.
- But it prices only 1X2, double chance and over/under, and almost never answers ("no bet", 0 of 53 today).
  The ask: Finch's own odds for every market of a fixture, 1.20 and up, no top.

## Plan for the pick (phase 3)
- Markets: every market (70+), each with a tested settlement rule and its own measured error (see decisions).
- One probability per market from one model (the simulation), calibrated against history (guide 05); the
  bookmaker's price with its margin removed (guide 02); edge = p - c - costs; a call only when the edge beats the
  model's measured error (guide 03); otherwise the likeliest market at 1.30+ as a lean, said plainly.
- The predicted score is the likeliest score overall, and the pick must agree with it (a test checks every board).
- The story is written from the same numbers that chose the pick.

## Owner's decisions (23 Dec 2026)
Leagues (phase 2): the top 11 worldwide, plus the European cups, plus the Americas. 18 in all; nothing else is shown.
- Top 11: Premier League, La Liga, Serie A, Bundesliga, Ligue 1, Eredivisie, Primeira Liga, Championship,
  Belgian Pro League, Super Lig, Scottish Premiership.
- Europe: Champions League, Europa League, Conference League.
- Americas: Brasileirao, Liga Profesional Argentina, Liga MX, MLS.
- National teams stay (owner, 23 Dec 2026): World Cup, Euro, AFCON, Copa America, Asian Cup, Gold Cup, Nations
  Leagues, the qualifiers and friendlies. 35 competitions in all.
- Leaving the app: Austria, Switzerland, Denmark, Greece, Norway, the domestic cups.

Phase 2 done: `worker/leagues.json` is the one list. `machine/config.py` builds WATCH from it (brain, night run,
Finch); `worker/index.js` imports it for the every-match list (part 0 clubs, part 1 national teams).
`tests/test_leagues.py` fails if any of them drifts. Goes live with the rest in phase 8.

Markets (phase 3): keep every market (70+), no grouping. "No mistakes": no rule can stop a pick from losing (football
has luck), so the logic must make sure every loss comes from the match and never from the code.
- Each market's settlement rule is tested against real finished matches.
- A pick is never the best of hundreds of noisy guesses: each market's probability is calibrated on its own
  history, and its edge must beat that market's own measured error (wide for exotics, narrow for the result).
- Every board is checked before it goes out: pick, predicted score, story and price all agree, or the match is held.

Look (phase 7): built from the owner's shows (Person of Interest, Game of Thrones, House of the Dragon, Vikings, The
Flash, Suits, The Blacklist, The Good Doctor), blended into one original look, no logos or characters copied.
Working name "DOSSIER":
- Each match is a case file, numbered like a list (The Blacklist), watched by a machine (Person of Interest).
- Each league is a house with its own banner colour and crest wall (Thrones, Dragons, Vikings).
- Speed lines and lightning when a call lands live (The Flash).
- Sharp tailored type and clean lines (Suits); calm clinical charts for the numbers (The Good Doctor).

Phase 3 done (machine/cortex/pick.py rewritten):
- All 1,630 selections (254 markets) go through the five checks: price 1.30-10; chance blended from Ledger,
  Story and Echo, corrected by the market's own landing record (data/cortex/calibration.json, learned every night
  from every settled option), met halfway by the bookmaker's fair chance; a call only when worth beats 1.02 after
  the market's own error; Echo must have read it; split readings are never said.
- No clashes: the predicted score is now the likeliest score of the match, and the pick and every ladder option
  must land in it. audit() checks every record before the board goes out; a failing one is held, not shown.
- Tests: 279 paired markets split every simulated match exactly once (catches any rule typo); a finished match
  settles every market as the simulator reads it; value-only calls; split or unread markets never called.

Phase 4 done (machine/crew/kemi.py story, machine/cortex/story.py reasons): every story is written from the
numbers that chose the answer, in this order: the call or lean and its price; how often it lands beside what the
price needs, as counts ("12 in 20 ... needs 11 in 20", never percentages); what each side should do, by name;
the strongest threads; the likeliest score, which the pick always lands in; for a lean, the one check it missed.
pick.audit() holds any record whose story does not name its pick and score, or shows a percentage.

Phase 5 done (worker/mind.js): the five agents already worked every minute in the worker (one round a minute, each
on its beat: Ade and Bisi 5 min, Tunde 10, Kemi 15, Femi 30); they looked asleep because unchanged news left no
trace. Now the same line again moves its time on, every round says something (even "nothing new"), and
/api/mind crew.<agent> carries every, last_round, rounds_today, on (missed fewer than three rounds) and the last
8 lines. tests/test_mind.py runs a whole day of minute beats on a real SQLite: all five on, all day.
The app shows this in phase 7.

Phase 6 done (Finch F2): the night run publishes the Machine's chance for every one of the 1,630 selections of each
match it studies (app/finch/model/<day>.json, ~7 KB a match, two days kept; app/finch/catalog.json names them).
Finch (thefinch/run.py) then:
- gives its own odds for every market of the match, 1.20 and up, no top (board[].own: [catalog index, odds, chance]);
- for the markets a bookmaker prices, runs the five checks of the guide: price (margin removed), probability (base
  rate, favourite-longshot table, clubs' records, then the Machine's chance in log odds, weight 0.5), edge over fee +
  delay + its own measured error, evidence level (win rate < profit < edge t > 3 < CLV, out of sample), size
  (quarter Kelly, half only at level 3+, 15% per match, drawdown-scaled). Each card carries "checks" with all five.
- VERSION F2 is logged as a new variant (guide 08). The app's Finch screen (phase 7) builds any odds asked for from
  "own" and shows the checks on priced lines.

Phase 7a done: the old interface is deleted (app.js, core.js, theme.js, art.js, shell.js, every screen, the icon).
New: DOSSIER. app/style.css (ink by night, paper by day), app/lib.js (formats, a pick's state, crests and houses,
the slip and locked slips, the slip builder, ported with its tests), app/app.js (frame, data, router, sheet,
toasts, the lightning streak when a pick lands, alerts, the Android bridge), app/today.js (the list as numbered case
files, sealed calls then leans under watch, the two tickets), app/match.js (the case file: banner, face-off,
verdict in brackets, tabs story / other answers / live calls / film / history / form & stats), app/memory.js,
sw.js (blackbox-v59), manifest, new icon (amber target brackets, crimson seal, white bolt).
Next: 7b matches (every match by house) + days + live; 7c slips + plan + history; 7d Finch + the watch (agents,
settings, alerts, install).

## The redo (23 Dec 2026, the owner: "redo everything at one go")
- Brain: the bookmakers' fair price sets each match, 12,000 simulations and 400 real matches read every market from it
  (`machine/cortex/anchor.py`, `pick.py`); a backtest on 26,204 matches showed the old way of arguing with the price lost.
- Finch: every market from the same model, 1.20 and up; the five checks shown (`thefinch/`, `app/finch.js`).
- Fixed: one identical foul count for every match; SportyBet prices lost to short club names; a men's match could take a
  women's price; matches with clubs the memory doesn't know reached the board (a numpy False); long shots on tickets.
- Interface: TWO HOUSES. Each match is a banner in its clubs' colours torn by a bolt that leans, in play, towards the side
  under pressure. `today, matches, live, slips, plan, finch, watch, match`.js; ink and paper themes; new icon.
