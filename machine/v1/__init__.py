"""Vigil V1: the Machine rebuilt from raw data.

Nothing hand-made decides a probability. Every number the Machine acts on
comes from a model that learned it from history, and every model is judged
on matches it was not allowed to see.

    tm.py        players: 1.8M appearances, lineups and goal minutes
                 (Transfermarkt's public dataset), joined to the matches
    features.py  one row per match, everything known before kickoff:
                 team picture, form, rest, congestion (cups included), the
                 table, who is missing from the usual XI, early odds
    score.py     the score model: the chance of every exact scoreline,
                 corners and cards per team, learned (gradient-boosted trees)
    scorer.py    the scorer model: the chance a starting player scores
    engine.py    every market priced from the learned outputs; the learned
                 adversary; silent when the signal is weak; the one future
    loop.py      the nightly feedback loop and the version log
"""
