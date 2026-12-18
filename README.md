# pick-engine: Blackbox and THE MACHINE

An autonomous football reader. Every night it studies the night's fixtures, plays each one out thousands of
times, and publishes one pick per match it trusts (or nothing), two tickets, and live calls while matches are
played. Users see the **Blackbox** app; everything else is a black box, visible only to the admin.

## Admin's standing rules (never undo them)
1. **No Dixon-Coles, anywhere.** The simulator needs the brain's learned scorelines and refuses to run without them.
2. **A published pick is final** (`FROZEN = True` in `machine/finch.py`); later checks are recorded only.
3. **The Reader reads team news every night** (`ON = True` in `machine/reader.py`, back on 18 Dec 2026): injuries,
   suspensions and manager changes reach the picks; it spends at most $0.60 a night and $22 in all, then stops by itself.
4. **Wikipedia is read every day** (`machine/feeds/wiki.py`): facts, never a calculation.

## How it runs by itself
| When (Lagos) | What | Where |
|---|---|---|
| 01:15 nightly | grade, learn, refresh feeds, strategist relearns calibration, decide, publish, tickets, the five agents, commit | `.github/workflows/daily.yml`, started on time by the worker's alarm |
| 04:17 daily | rebuild each brain, blind duel, the better one stays | `upgrade.yml` |
| Mondays | full challenger on seasons it never saw | `dream.yml` |
| hourly | the agents' worker-side duties; re-runs the night if no board exists by 04:00 | `worker/ops.js` |
| every minute while matches are on | live calls, alert outbox | `worker/index.js` |

No outside agent or person is in the loop. The research agent hand-off was removed (17 Dec 2026).

## The brain
Brain v2 (`machine/blackbox/live2.py`, two networks averaged) reads each match from both clubs' last 20 matches
and the fixture's context, and gives a chance for every market. `machine/sim/live.py` plays each match out in 12
scenarios (60,000 simulations) and keeps calls that hold in all of them. Since 17 Dec 2026 every chance passes
through the **strategist's calibration** before the choice: the brain said ~71% where ~67% landed, so each night the
strategist blind-tests corrections on the last 7 nights (learned without them) and adopts one only if it lowers the
blind log-loss. The minimum price shown to users is set from the corrected chance, so it is honest.

## The five agents (admin only: `machine/agents/`, `worker/ops.js`)
| Agent | Work |
|---|---|
| **Sentinel** · security & privacy | pre-commit gate redacts any secret before the public repo sees it; flags personal data and internal fields in public files; worker side: rate limits, login lockout, audit trail (visitors known only by a daily-rotated salted hash) |
| **Envoy** · social intelligence | the day's voice in the app (`app/voice.json`: warm after a good day, humble after a bad one, never pushes stakes); plain-language checks; worker side: daily users, retention, which screens people use |
| **Strategist** · strategy & game theory | blind-tested calibration used by the pick selection; the board as a portfolio (concentration, expected landings, quarter-Kelly where a bookmaker price exists); blind spots by market family |
| **Mechanic** · maintenance | freshness of board, tickets, feeds and calibration; models on disk; every pipeline module imports; failed workflow runs; worker side: hourly health checks |
| **Archivist** · data organisation | inventory and growth of every data area; compacts new ESPN match summaries to what is read; prunes stale files; match tapes from event feeds (goal timing, late goals, comebacks). It reads event feeds, not video frames. |

Night reports are filed with the worker (`AGENT_KEY`) and kept out of the repository (`data/agents/`, gitignored).

## Blackbox (users) and Control (admin)
- `app/index.html`, `app/core.js` (logic), `app/ui.js` (interface): BOX, PICKS, LIVE, PLAN, CORE, with My slip one tap
  away on the chip. BOX shows the brain itself (`app/brain.js`): every pick orbits the cube, the futures it ran stream
  into them, and tapping a pick opens its scoreline field. CORE is the Machine opened to every phone, read-only: how it
  teaches itself (the bend between what it said and what landed, to drag), the last nights, the dawn duels and the
  agents. It reads `app/brain.json`, written each night by `machine/showcase.py` (counts and words only).
- `/admin` (served from `worker/admin.html`, never a public file): users and analytics, the five agents,
  the security audit, the machine's internal files. Internal JSON in `app/` returns 404 to the public.
- Slip: ask THE MACHINE for a slip (target odds, how brave, what to leave out); it answers in words
  (STRONG/SOLID/FAIR per pick, STEADY to MOONSHOT per slip). No percentages are ever shown.
- Plan: a start, a goal and a pace (CALM 1.50, STEADY 2.00, BOLD 3.00). THE MACHINE stacks the tower (roll every win on,
  or bank half), counts the days it should take from how many kickoff windows a day can carry a step, says in words how
  long a shot it is, and picks every step itself from the earliest window (or an open live call that pays it), and settles it from the results: a landed step moves the money on, a fallen one ends the plan.
  It all stays on the phone (`app/plan.js`).
- Live: one line of where things stand, then one card per match: why THE MACHINE called, its call and the
  minutes left to take it (other options fold away). Your matches come first, five calls show before SHOW ALL,
  board matches you don't hold fold away, and a short feed reacts to goals and results on the picks you hold.
- The database (D1, anonymous): locked slips get a 7-character share code (`/api/slip`), each pick
  counts how many slips hold it today (the pulse), and every live call is settled into a record.

### Secrets to set
| Where | Name | What for |
|---|---|---|
| Cloudflare (worker) | `ADMIN_KEY` | the admin passphrase for `/admin` |
| Cloudflare + GitHub Actions | `AGENT_KEY` | the night run files agent reports; unlocks `/api/headlines` |
| Cloudflare | `GH_TOKEN` | the alarm that starts the night run |
| GitHub Actions | `ODDS_API_KEY`, `FOOTBALL_DATA_ORG_KEY` | data feeds |

The repository is public (free Actions minutes), so anything committed is public. Keep private things in D1 or secrets.
Every pull request runs `.github/workflows/tests.yml`: the Python tests, a lint for broken code, every app script
and the Worker bundle. Merge only when it is green.

## Run
```
pip install -r requirements.txt
python -m pytest -q tests
python -m machine.agents night      # the five agents, locally
npx wrangler dev                    # app + worker + admin (put ADMIN_KEY / AGENT_KEY in .dev.vars)
```
