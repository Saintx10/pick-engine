"""The Machine's own mind.

    data.py     every match football-data.co.uk has kept since 2000 (about
                200,000 games across 35 leagues), cleaned and checked
    ratings.py  replays that history day by day, seeing only what was known
                before each kickoff, and builds the Machine's own picture of
                every team (attack, defence, shots, corners, cards, form,
                fatigue, table pressure, Elo)
    mind.py     the own brain: learns goals, corners and cards from that
                picture, never seeing a bookmaker price; then measures, season
                by season, how far it may be trusted against the market
    memory.py   pick memory: replays thousands of past decisions and learns
                where its own probabilities run hot or cold
    aware.py    the self-model: what it knows, how sure it is, and the
                journal it writes in its own voice

    python -m machine.brain build     # full rebuild (backfill, replay, train)
    python -m machine.brain refresh   # daily: today's team picture only
"""
