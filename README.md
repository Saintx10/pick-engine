# pick-engine: The Machine

An autonomous football intelligence that researches the day's top fixtures
and delivers one evidence-backed pick per fixture (or **NO BET**), plus a
**Pick of the Day**, ready by 9:00 (Lagos time) every morning.

## How it thinks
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
| Live data (API-Football), six parameters, decision gates | | next |
| Learning loop, daily scheduler, phone app | | next |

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
