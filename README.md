# The Pick Engine (the brain)

One pick for every match in the top 11 leagues, MLS, Argentina, Brazil, Mexico, the European cups and the national teams.
Free data only. It runs by itself. It argues its way to a pick; it does not hand out percentages.

| Step | File | What it does |
|---|---|---|
| Collect | `brain/collect.py` | every free match we can reach since 2005, in one table that grows nightly |
| People and minutes | `brain/people.py` | line-ups, benches, who is missing, referees, and the minute of goals, cards and corners, since 2018 (`store/people/`) |
| Know the markets | `brain/markets.py` | every market on SportyBet and Football.com, its rule, and what makes it win (`store/markets.json`) |
| Know the clubs | `brain/clubs.py`, `brain/portrait.py` | managers and every change, founding, ground, official champions, neighbours, the table; and a portrait of each club in words (`store/clubs/portraits.json`) |
| Understand | `brain/mind.py` | four minds; each keeps a memory of every club in two parts, its lasting character and its current form |
| Decide | `brain/choose.py` | makes claims, tries to break them, and keeps the most telling one that nothing could break |
| Learn | `brain/learn.py` | studies all of history again every Monday; `exam` tests it on matches it has never seen |
| The night | `brain/run.py` | collect, grade, think, explain, publish `public/board.json` for the app |
| The final look | `brain/run.py --late` | when line-ups and referees are out, about an hour before kickoff: does the pick still stand? |

## How it thinks
1. It pictures the match: goals in each half, corners, bookings, shots, fouls. From that picture it can judge every claim it knows how to make.
2. Four minds that studied apart must all believe a claim, with their own eyes and again after hearing the bookmakers.
3. Each mind then calls up the past matches that felt most like this one, as a jury. Every jury must confirm that is how they mostly went.
4. Of the claims still standing, the pick is the most telling: what sets this match apart most from an ordinary one.
5. It says why, what speaks against it, and what would change its mind. Where no claim survives, it calls the match open.

## Rules it keeps
- Nobody tells it what matters. No ratings, no formula for form or home advantage, no minimum odds, no favourite bet type.
- Nothing shown carries a percentage: not the pick, not the reasons, not the record (so many landed, so many missed).
- It never sees a match's result, or anything later, before it speaks (`tests/test_brain.py::test_no_peeking`).
- It may only pick from subjects it has proved itself on in the exam, and only bets the site offers for that match.
- A pick is never changed once made. The final look is written beside it. Every pick is graded.

## Who is missing
Every league: worked out from the line-ups themselves. A regular who has dropped out of the squad is probably still out, and the longer
he has been gone the surer that is (the brain measures this itself). Someone sent off last time is out. Premier League: the league's own
injury list as well. Before kickoff: the real line-ups. (Tried and thrown out: betting sites keep offering injured players, so they tell us nothing.)

## Knowing the clubs
How they play (possession, long balls, crosses, tackles, shots, corners, fouls), how they fare (home, away, against the strong and the weak,
after scoring first or going behind), who manages them and since when, titles, neighbours, key men, who is missing, what is at stake.
Twenty-nine ways of teaching it this were tried side by side. Raw style numbers from every match made its judgement worse; a settled
portrait of each club, weighed fresh before each match, made it better, most of all on shots, corners, bookings and goals.
Sources: ESPN match pages, Wikipedia season pages (read slowly, one at a time), Wikidata, football-data.co.uk.

## The exam (`store/exam.json`)
Studied up to 30 June 2024, then faced every league match to 23 December 2026: 9,977 picks landed, 3,697 missed.
Good judgement is not proof of a profit: past prices have not shown one.

## What wakes it
Cloudflare (`alarm/index.js`, `wrangler.jsonc`) starts the night run at 00:10 and 09:10 Lagos and the final looks on time. GitHub's own
timers are only a backup: they can be hours late. `app/build.sh` must stay: Cloudflare runs it before every deploy.

## Run
    pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r brain/requirements.txt
    python -m brain.run               # today
    python -m brain.people 2018       # any match pages we don't hold yet
    python -m brain.markets           # read every market again
    python -m brain.learn exam        # the exam again
    python -m pytest -q

`store/people/`, `store/prices.csv` and `store/offers/` only ever grow. Never delete them.
