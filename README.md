# pick-engine: The Machine

An autonomous football intelligence that researches the day's top fixtures
and delivers one evidence-backed pick per fixture (or **NO BET**), plus a
**Pick of the Day**, ready by 9:00 (Lagos time) every morning.

## Admin's standing rules (read these first; never undo them)
1. **No Dixon-Coles, anywhere.** Removed on 7 Dec 2026 from the scorecard, the league models, the
   market fit and every fallback. The simulator needs the brain's learned scorelines and refuses to
   run without them.
2. **A published pick is final.** Nothing withdraws or changes it (`FROZEN = True` in
   `machine/finch.py`); later checks are recorded only.
3. **The Reader is paused** (`ON = False` in `machine/reader.py`); the Anthropic key stays set.
4. **Wikipedia is read every day** (`machine/feeds/wiki.py`): facts, never a calculation.

## How it decides today (since 5 Dec 2026)
Brain v2 (`machine/blackbox/live2.py`), two neural networks averaged, reads each match from both
clubs' last 20 matches (goals, half-times, shots, corners, cards, and what the bookmakers' closing
prices said before each one) plus the fixture's context (last meetings, runs, table, managers, rest,
the morning price) and gives a chance for every market. The pick is the market it is surest of among
those whose own fair price (0.95 / chance) is 1.30 or more, i.e. a chance of 73% or less, and only
if that chance is at least 65%; otherwise no pick. Bookmakers' prices are among what it reads, but
the choosing rule uses only its own chances. Matches brain v2 cannot read fall back to the V1 engine's learned models.

## How it thought before (the old engine, kept for its history; not run)
1. **Observe**: fixtures, stats, injuries, lineups, referee, schedule, odds, weather.
2. **Understand**: six parameters, each scored 0–100 with a coverage figure:
   S = Σ Wᵢ·Rᵢ (Context 10, Performance 25, Squad 20, Tactical 15, External 10,
   Statistical & Market 20). S measures research strength, not win probability.
3. **Predict**: simulate each fixture 20,000 times, which settles every catalog
   selection at once (`machine/simulate.py`).
4. **Connect**: parameters adjust the simulation together, not in isolation.
5. **Challenge**: a devil's-advocate pass tries to break the leading pick.
6. **Decide**: three gates (research strength, edge, survives challenge), else NO BET.
7. **Remember**: grade, journal, champion/challenger weight learning, ghost picks,
   market licences.

## What's built so far
| Part | File | Status |
|---|---|---|
| Market catalog (2,070 SportyBet selections, rules + licences) | `machine/catalog/` | ✅ |
| Match simulator that settles every market | `machine/simulate.py` | ✅ |
| Historical memory (top 5 leagues, 2019/20 onward) | `machine/history.py` | ✅ |
| Base team models (goals, corners, shots, SOT, fouls, cards) | `machine/models.py` | ✅ |
| Walk-forward backtest vs closing odds | `machine/backtest.py` | ✅ |
| Live data from free feeds (ESPN, football-data.org) | `machine/freefeed.py`, `machine/daily.py` | ✅ |
| Six parameters, market anchoring, devil's advocate, gates | `machine/parameters.py`, `machine/market.py`, `machine/decide.py` | ✅ |
| Lineup thesis check (hourly) | `machine/thesis.py` | ✅ |
| Grading, ledger, learning, champion vs challenger | `machine/grade.py`, `machine/learn.py` | ✅ |
| Phone app (installable web app) | `app/` | ✅ |
| Scheduler (06:17 morning run, hourly thesis checks) | `.github/workflows/` | ✅ |

## Added 21 Nov 2026 (v1)
- Top 7 leagues (+ Eredivisie, Primeira Liga), European competitions, internationals
- MLS corner (3-6 matches), research window runs to 06:00 next day
- Predicted lineups for every league from the Machine's own player memory
  (`machine/players.py`), importance-weighted absences, likely goalscorers
- Predicted score (top 3) and expected goals for every fixture
- Accumulator (up to 6 legs, one per match), 1.30 minimum odds floor,
  plain-language reasons on each pick
- Learning: closing-line value (`machine/clv.py`), weekly dream that re-tests
  every signal on history and updates coefficients (`calibrate --dream`),
  focus multipliers per league and market from the track record
- Free xG for all 7 leagues this season (football-data HxG/AxG)
- Hourly lineup check switched off (manual only)

## Vigil app and Clubs tab (21 Nov 2026)
- App renamed **Vigil**: name prompt, tabs (Today, Acca, Clubs, MLS, Record, You),
  Android APK built by `.github/workflows/android.yml` (WebView shell over the live site)
- **Clubs tab** served by the Cloudflare hub program `worker/index.js` (`wrangler.jsonc`):
  Liverpool, Barcelona and Messi hubs with people-tagged news (BBC, Guardian, Sky,
  ESPN, Bing News per person), live match centre (ESPN), table, YouTube videos,
  Wikipedia summary, squad, Messi per-match stats. No API-Football budget used
  except a weekly coach refresh (`machine/hubs.py`, 4 requests).

## Daily rhythm (Lagos time)
- **06:17**: grade the last 3 days, learn, research up to 12 fixtures, publish.
- **Mondays 03:41**: the weekly dream re-tests every signal on four seasons.
- Request budget per day: about 15 for grading, up to about 75 for research
  (12 main + up to 6 MLS fixtures), a small reserve.

## Market licences
- **licensed** (955): goal markets with clear rules. Can be recommended.
- **probation** (511): corners, cards, shots, fouls, offsides, and any rule we
  assumed. Practice predictions only, until proven.
- **locked** (604): player props, throw-ins, goal kicks, tackles, posts,
  in-play markets, and markets whose line or rule isn't stated.

## First lesson (2025/26 walk-forward, 1,752 matches)
The base stats model alone is less accurate than the bookmakers' closing
odds (1X2 log-loss 0.996 vs 0.978), and naively betting wherever it
disagreed with the odds lost 26%. So the Machine anchors on the market's
price and only moves away from it with evidence the market may not have
priced (lineups, injuries, context). It is graded on beating the closing line.

## Run
```
pip install -r requirements.txt
python -m machine.catalog.build_catalog
python -m machine.history
python -m machine.backtest 2526
python -m pytest -q tests
```
