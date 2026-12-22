# pick-engine: Blackbox and THE MACHINE

An autonomous football reader. Every night it studies the day's fixtures, writes each one's story, plays each
one out thousands of times, and publishes one answer per match (a call when its three readings agree, else a
lean), two tickets, and live calls while matches are played. Users see the **Blackbox** app; everything else is a black box, visible only to the admin.

## Admin's standing rules (never undo them)
1. **No Dixon-Coles, anywhere.**
2. **A published pick is final** (`FROZEN = True` in `machine/cortex/run.py`). Only the admin's rebuild thinks again about matches not yet under way.
3. **Free only** (21 Dec 2026): no paid APIs, no paid AI, no keys that cost money. Tell the admin before adding a new free source.
4. **Wikipedia is read every day** (`machine/feeds/wiki.py`): facts, never a calculation.
5. **One answer per match, at a real price of 1.30 or more** (21 Dec 2026). The Machine's own price is a last resort, when no bookmaker prices the match, and it says so.
6. **No favouritism**: nothing in the choice or the learning leans toward favourites, a team, or a bet type.
7. **No Elo, no confidence grading, no correcting the brain's chances** (21 Dec 2026).

## How it runs by itself
| When (Lagos) | What | Where |
|---|---|---|
| 00:00 nightly | last night's results, the memory, grade and learn, Femi's films, the day's board, Wikipedia, Bisi's source check, tickets, Ade's secret check, commit | `.github/workflows/daily.yml`, started on time by the worker's alarm |
| hourly | health checks | `worker/ops.js` |
| every minute | live matches, live calls, the alert outbox | `worker/index.js` |

## The brain (`machine/cortex`, 21 Dec 2026)
- **The Ledger** works out, every night, what each club produces and allows: goals, first-half goals, shots, shots on target, corners, fouls, yellows and reds. It uses the last three years of matches, with recent ones counting more. Leagues are joined through cups and Europe. There is no Elo and no rating carried over.
- **The story** is a set of threads, each a reason with its evidence: recent form, rest days, a new manager, the title or relegation race, head-to-head, the referee, the home ground, comebacks, late goals, and missing players. Each thread changes the numbers the match is played with.
- **The simulator** plays the match minute by minute, 8,000 times, including the score state (a leading side sits deeper, a trailing side pushes, ten men fall back). It reads every market on the 800+ list that free data can settle: 1,602 selections.
- **Echo** finds past matches the bookmakers priced like this one, and shows how they ended.
- **The decision.** The Ledger alone, the story, and Echo must all value a market above the stake at its real price before it is a call. Otherwise it is a lean. The scoreline is the likeliest one in which the pick lands.
- **Learning.** After every match, each thread's claim is checked against what happened. Kinds of thread gain or lose trust in that kind of match (`data/cortex/weights.json`).

Prices come Nigerian bookmakers first: SportyBet (every market), then BetKing. ESPN (DraftKings, Bet365) and football-data.co.uk are the fallbacks (`machine/bookies.py`). The history comes from `machine/memory.py`, which draws on football-data.co.uk since 1993, Transfermarkt's open dataset, ESPN and Wikipedia.

Team news: Fantasy Premier League gives Premier League injuries and suspensions, and each missing player's goals weigh the story (`machine/cortex/news.py`). No free injury list exists for other leagues; ESPN's line-ups show on each match's page about an hour before kickoff. Live matches are read from ESPN, which has a second address, then from LiveScore's public feed for anything ESPN misses. The live reading plays the rest of the match from the brain's own numbers: each side's goals, when it scores, and how it plays ahead and behind.

## The crew (`machine/crew` at night, `worker/mind.js` and `worker/ops.js` all day)
| Agent | Night (python) | All day (worker) |
|---|---|---|
| Ade, butler | redacts any secret before a commit | locks out abusive addresses, seals every phone's alert address (AES-GCM), prunes |
| Kemi, the human touch | tells each match's story in a person's voice; writes the morning note | sends the morning note once the board is up (07:00 Lagos at the earliest) |
| Tunde, simulations and game theory | replays each call in six worlds with the numbers nudged; a call that doesn't hold in five becomes a lean | follows the board and the live calls |
| Bisi, maintenance | asks every free source whether it is answering (`data/v1/feeds/health.json`) | starts the run if there is no board by 02:00, flushes the alert queue |
| Femi, upkeep and film | rebuilds each finished match from ESPN's play-by-play (`app/films/`) | files how clubs behave on the board, clears old records |

Live alerts: one per match (its first call). Later reads wait on the LIVE screen for whoever looks.

## Blackbox (users) and Control (admin)
- The app, "Orbit" (22 Dec 2026, see the end of `REVAMP.md`), all drawn by JavaScript: `app/index.html` only loads it;
  `theme.js` (every style), `shell.js` (the frame), `orbit.js` (the dial on TODAY), `core.js`,
  `memory.js`, `plan.js`, `finch.js` (logic), `app.js` (shell: data loop, dock, sheets, gestures), and one file per
  screen: `today.js` (the dial's matches, note, tickets), `matches.js` (picks, every match, days), `match.js` (the match
  sheet), `live.js`, `build.js` (slip, plan, history), `mind.js` (settings sheet). Club crests and club colours
  everywhere, from ESPN and `app/clubs.json` (`python -m machine.clubs`, once each August); four colours
  for the live light (amber unless changed), light or dark. Swipe a pick right to add it; swipe between tabs.
- `/admin` (served from `worker/admin.html`, never a public file): users and analytics, the five agents,
  the security audit, the machine's internal files. Internal JSON in `app/` returns 404 to the public.
- Slip: say how many fixtures and what it should pay ("10 fixtures 100 odds", "3 fixtures 10 odds", or just "5").
  Legs come from each match's answer and its ladder (the likeliest markets in every price band, all at real bookmaker
  prices of 1.30 or more), one per match; of the slips with that many fixtures landing between the target and a
  quarter above it, the one most likely to land. Anything that can't be done says why in plain words.
- PICKS > DAYS: any day kept, and tomorrow's EARLY LOOK (read on the prices out now; tonight's run reads it again).
- A match: the pick, the story, the other ways to play it (with +), Femi's film once it's played (who had the game,
  five minutes a bar, and the reel), the memory, form, numbers and lineups.
- Plan: what you have, your target and the odds per step. THE MACHINE lays out every bet (stake, odds, return), counts
  the days from how many kickoff windows a day can carry a step, and builds and locks each step itself as windows open;
  a landed step moves the money on, a fallen one ends the plan. It all stays on the phone (`app/plan.js`).
- Finch (`app/finch.js`): ask it a match's odds ("odds for Arsenal": every price it holds, with what its own
  statistics say each is worth, and THE MACHINE's prices beside them) or a slip ("3 fixtures 10 odds"), built only from
  prices that clear its bar. The stats guide applies to Finch alone.
- Live: one line of where things stand, then one card per match: why THE MACHINE called, its call and the
  minutes left to take it (other options fold away). Your matches come first, five calls show before SHOW ALL,
  board matches you don't hold fold away, and a short feed reacts to goals and results on the picks you hold.
- The database (D1, anonymous): locked slips get a 7-character share code (`/api/slip`), each pick
  counts how many slips hold it today (the pulse), and every live call is settled into a record.

### Secrets to set
Hard rule (Admin, 19 Dec 2026): no paid APIs or keys. Every data source is free and keyless
(ESPN, football-data.co.uk, Wikipedia, FPL, the open international results). The only secrets are our own:

| Where | Name | What for |
|---|---|---|
| Cloudflare (worker) | `ADMIN_KEY` | the admin passphrase for `/admin` |
| Cloudflare | `AGENT_KEY` | unlocks `/api/headlines` |
| Cloudflare | `GH_TOKEN` | the alarm that starts the night run |

The repository is public (free Actions minutes), so anything committed is public. Keep private things in D1 or secrets.
Every pull request runs `.github/workflows/tests.yml`: the Python tests, a lint for broken code, every app script
and the Worker bundle. Merge only when it is green.

## Run
```
pip install -r requirements.txt
python -m pytest -q tests
python -m machine.cortex run        # the day's board, locally (needs data/history: python -m machine.memory)
npx wrangler dev                    # app + worker + admin (put ADMIN_KEY / AGENT_KEY in .dev.vars)
```
