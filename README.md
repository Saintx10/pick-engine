# pick-engine: BLACKBOX

BLACKBOX studies the night's football and publishes, by about 02:00 Lagos time, at most one call per match,
plus two daily products: **THE ASSET** (one call priced 1.40 to 1.70) and **NORTHERN LIGHTS** (an acca of
6 to 8 legs worth at most 10.00). The app is served by the Cloudflare Worker `the-machine` and wrapped by
an Android WebView shell.

## Standing rules (Admin's; don't undo them)
1. **No Dixon-Coles, anywhere** (removed 7 Dec 2026). The simulator needs the brain's learned scorelines.
2. **A published call is final.** Nothing withdraws or changes it (`FROZEN = True` in `machine/finch.py`);
   later checks are only recorded.
3. **The Reader is paused** (`ON = False` in `machine/reader.py`); the Anthropic key stays set.
4. **Wikipedia is read every day** (`machine/feeds/wiki.py`): facts only, never a calculation.
5. **Every rule that decides a call is fingerprinted** (`machine/evidence/rules.py`). Changing one means a new
   version in `data/v1/rules.json`, and the record counts each version apart. Give a version 3 to 4 weeks
   before judging it: one day of 20 calls says almost nothing.

## How a call is made (R22, from 12 Dec 2026)
1. **Read.** Brain v2 (`machine/blackbox/live2.py`, two PyTorch networks) reads each match from both clubs'
   last 20 matches and the fixture's context, four ways (as it is, without past meetings, without the
   file, on the last five matches).
2. **Simulate.** Each reading is played out at three tempos: 12 scenarios, 60,000 simulated matches
   (`machine/sim`, C engine `engine.c`). Every market selection is settled on every simulated match.
3. **Pattern.** What the simulations keep saying (who wins, how many goals, both teams scoring).
4. **Pick.** A selection can be called only if the pattern backs it, it holds in all 12 scenarios, the
   **bookmakers quote it at 1.30 or more**, and the brain's chance at that price **expects at least +3%**
   (`BOOKMAKERS_ONLY`, `MIN_EDGE` in `machine/sim/live.py`). Of those, the one the brain is surest of.
   No real price or no edge: the match is silent.

Why R22: until 11 Dec most calls were priced by the Machine itself (0.95 / its chance), because the odds
feed only quotes match result. Those calls stated about 69%, landed 64% and returned -10.5% over 194
settled calls; 1.30 needs about 77% to break even.

Prices come from The Odds API (`machine/ingestors/odds_api.py`, free plan, 500 credits a month, match
result only): the median of the European books it lists, not SportyBet itself. Check SportyBet's price
before staking.

## The nightly rhythm (Lagos time)
| When | What | Where |
|---|---|---|
| 00:00 | Night run starts: grade, refit memory, refresh every team's picture, feeds | `daily.yml` |
| 01:45 | Decide with the freshest prices, publish about 02:00 | `machine/finch.py run` |
| 02:31 | Safety net: makes the board if it isn't out, else grades | `daily.yml` |
| 04:17 | Both brains rebuild themselves and are judged blind | `upgrade.yml` |
| hourly :50 | Team-sheet check about an hour before kickoff (records only; calls are final) | Worker cron → `daily.yml teamsheet` |
| every 2 h | Manager watch | `managerwatch.yml` |
| 22:41 | Wikipedia refresh | `wiki.yml` |
| Mondays 03:41 | The weekly dream re-tests every signal | `dream.yml` |

Cloudflare's crons (`wrangler.jsonc`, `worker/index.js`) start these on time; GitHub's own schedules are
a late backup.

## Where things are
| Part | Path |
|---|---|
| Night run, publishing, grading, THE ASSET, NORTHERN LIGHTS | `machine/finch.py` |
| Brain v2 and the national-team brain | `machine/blackbox/` |
| Simulator and the R22 decision | `machine/sim/` |
| Market catalog (SportyBet selections and how each settles) | `machine/catalog/` |
| Rules fingerprint and the evidence (scorecard, blind tests) | `machine/evidence/` |
| Price ledger (every bookmaker price beside the brain's chance) | `machine/mind/prices.py`, `data/v1/mind/prices/` |
| Feeds (ESPN, football-data.org, managers, injuries, Wikipedia) | `machine/feeds/`, `machine/ingestors/` |
| App (static PWA) and its data | `app/` (`latest.json`, `record.json`, `track.json`, ...) |
| Worker (alarms, Clubs API) | `worker/index.js`, `wrangler.jsonc` |
| Android shell | `android/` |
| The Machine's memory | `data/vigil.db` (SQLite), `data/v1/` |

Older engines (V1 six-parameter engine, brain v1) are kept in the code for their history; they don't decide.

## Secrets (GitHub Actions)
`ODDS_API_KEY`, `FOOTBALL_DATA_ORG_KEY`, `ANTHROPIC_API_KEY` (Reader, paused). The Worker needs `GH_TOKEN`
to dispatch runs.

## Run it locally
```
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu   # only to run the brains
python -m pytest -q                                                   # tests never go online
python -m machine.finch run                                           # a full night run (needs the keys)
```
The tests run on every pull request (`.github/workflows/tests.yml`).
