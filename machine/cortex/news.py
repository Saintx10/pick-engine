"""TEAM NEWS: who is missing, from free sources, so the story can say what an absence takes away.

    Premier League   Fantasy Premier League (fantasy.premierleague.com; free, no key): players injured,
                     suspended, or doubtful with a quarter chance or less of playing, with this season's goals
    everywhere else  no free injury list exists; ESPN's line-ups (about an hour before kickoff) show on each
                     match's page

A player's weight is his share of his club's league goals this season (machine/cortex/story.py "absence").
"""
from __future__ import annotations

from collections import defaultdict

from ..bookies import _get
from . import know as K

FPL = "https://fantasy.premierleague.com/api/bootstrap-static/"


def fpl(d: dict | None = None) -> dict:
    """{club (FPL name): [[player, goal share, news], ...]}, the biggest loss first."""
    d = d or _get(FPL)
    teams = {t["id"]: t["name"] for t in d["teams"]}
    goals = defaultdict(int)
    for e in d["elements"]:
        goals[e["team"]] += int(e.get("goals_scored") or 0)
    out = defaultdict(list)
    for e in d["elements"]:
        cop = e.get("chance_of_playing_next_round")
        if e.get("status") in ("i", "s") or (e.get("status") == "d" and cop is not None and cop <= 25):
            share = int(e.get("goals_scored") or 0) / max(goals[e["team"]], 1)
            out[teams[e["team"]]].append([e["web_name"], round(share, 3), e.get("news") or ""])
    return {k: sorted(v, key=lambda x: -x[1]) for k, v in out.items()}


def absences() -> dict:
    """{club (THE MEMORY's name): [[player, goal share], ...]} from every source that answers."""
    out = {}
    try:
        for club, rows in fpl().items():
            out[K.name(club) or club] = [r[:2] for r in rows]
    except Exception as exc:
        print("news: Fantasy Premier League", repr(exc)[:120])
    print("news:", sum(map(len, out.values())), "players out at", len(out), "clubs")
    return out
