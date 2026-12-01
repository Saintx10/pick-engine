"""Players and lineups: Transfermarkt's public dataset (transfermarkt-datasets,
updated until July 2026): 89,000 games since 2012 (top divisions, cups and
European competitions), 1.8M appearances with minutes and goals, every
lineup, and every goal with its minute.

From it, point in time (only games BEFORE the one being described):
  per team and match   how many of its usual starters are missing, whether
                       its in-form scorer is missing, games in the last 14
                       days in ALL competitions, rest since its last game
  per starting player  minutes, starts, goals and goal share over his team's
                       last 5 games (the same window the live player memory
                       keeps), position; and whether he scored
  league-wide          when goals happen (a minute histogram from real goals)

Matched to the football-data matches by competition, date and score.
"""
from __future__ import annotations

import re
import urllib.request
from collections import defaultdict, deque
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "v1" / "raw"
OUT = ROOT / "data" / "v1"
URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/{t}.csv.gz"
TABLES = ["games", "appearances", "game_lineups", "game_events", "clubs"]
COMP = {"GB1": "E0", "ES1": "SP1", "IT1": "I1", "L1": "D1", "FR1": "F1", "NL1": "N1", "PO1": "P1", "BE1": "B1",
        "TR1": "T1", "GR1": "G1", "SC1": "SC0", "DK1": "DNK", "MLS1": "USA", "A1": "AUT", "C1": "SWZ",
        "NO1": "NOR", "SE1": "SWE", "RO1": "ROU", "BRA1": "BRA", "ARG1": "ARG", "JAP1": "JPN", "MEX1": "MEX"}
WINDOW = 5
# Transfermarkt's detailed positions -> the four the live player memory (ESPN) uses
POS = {"Goalkeeper": "G", "Centre-Back": "D", "Right-Back": "D", "Left-Back": "D", "Defender": "D", "Sweeper": "D",
       "Centre-Forward": "F", "Second Striker": "F", "Left Winger": "F", "Right Winger": "F", "Attack": "F"}


def download(refresh: bool = False) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        p = RAW / f"{t}.csv.gz"
        if p.exists() and not refresh:
            continue
        req = urllib.request.Request(URL.format(t=t), headers={"User-Agent": "vigil-machine/1.0"})
        with urllib.request.urlopen(req, timeout=300) as r:
            p.write_bytes(r.read())


def _norm(s: str) -> str:
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    s = re.sub(r"\b(fc|cf|afc|sc|ac|as|ss|sv|vfl|vfb|fk|sk|bk|if|ik|club|football|futebol|calcio|de|la|cd|ud|rc|"
               r"1|sl|sad|spa|sp|kv|krc|rsc|ssc|us|tsg|sporting|clube|real|atletico)\b", " ", s)
    return " ".join(s.split())


def _sim(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.95
    return SequenceMatcher(None, a, b).ratio()


def map_games(fd: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """TM game -> football-data match. Pass 1: same competition, same day,
    same score, best names: this teaches which club is which. Pass 2: every
    game, through the club mapping learned in pass 1."""
    g = games[games["competition_id"].isin(COMP)].copy()
    g["league"] = g["competition_id"].map(COMP)
    g["date"] = pd.to_datetime(g["date"])
    fdk = fd.reset_index().rename(columns={"index": "fd_ix"})
    m = g.merge(fdk[["fd_ix", "date", "league", "home", "away", "hg", "ag"]], on=["date", "league"])
    m = m[(m["home_club_goals"] == m["hg"]) & (m["away_club_goals"] == m["ag"])]
    m["s"] = [min(_sim(a, b), _sim(c, d)) for a, b, c, d in
              zip(m["home_club_name"], m["home"], m["away_club_name"], m["away"])]
    m = m[m["s"] >= 0.5].sort_values("s", ascending=False)
    m = m.drop_duplicates("game_id").drop_duplicates("fd_ix")
    votes = defaultdict(lambda: defaultdict(int))
    for cid, name in zip(m["home_club_id"], m["home"]):
        votes[cid][name] += 1
    for cid, name in zip(m["away_club_id"], m["away"]):
        votes[cid][name] += 1
    club = {cid: max(v.items(), key=lambda kv: kv[1])[0] for cid, v in votes.items()}
    g["home"], g["away"] = g["home_club_id"].map(club), g["away_club_id"].map(club)
    g2 = g.dropna(subset=["home", "away"]).merge(fdk[["fd_ix", "date", "league", "home", "away"]],
                                                on=["date", "league", "home", "away"])
    out = g2[["game_id", "fd_ix"]].drop_duplicates("game_id").drop_duplicates("fd_ix")
    return out, club


def build() -> dict:
    """-> {"team": per (game, club) absence/congestion, "players": starter rows, "minutes": goal minute histogram}."""
    download()
    games = pd.read_csv(RAW / "games.csv.gz", usecols=["game_id", "competition_id", "date", "home_club_id",
                                                       "away_club_id", "home_club_goals", "away_club_goals",
                                                       "home_club_name", "away_club_name", "season", "round"])
    games["date"] = pd.to_datetime(games["date"])
    apps = pd.read_csv(RAW / "appearances.csv.gz", usecols=["game_id", "player_id", "player_club_id", "player_name",
                                                            "goals", "minutes_played"])
    lu = pd.read_csv(RAW / "game_lineups.csv.gz", usecols=["game_id", "player_id", "club_id", "type", "position"])
    starters = lu[lu["type"] == "starting_lineup"]
    pos = lu.drop_duplicates("player_id").set_index("player_id")["position"]
    # what each team did in each game, in date order
    gd = games.set_index("game_id")["date"]
    st = starters.groupby(["game_id", "club_id"])["player_id"].apply(frozenset)
    ap = apps.groupby(["game_id", "player_club_id"])
    goals_of = {k: dict(zip(v["player_id"], v["goals"])) for k, v in ap}
    mins_of = {k: dict(zip(v["player_id"], v["minutes_played"])) for k, v in ap}
    names = apps.drop_duplicates("player_id").set_index("player_id")["player_name"]
    side_goals = {}
    for r in games.itertuples():
        side_goals[(r.game_id, r.home_club_id)] = r.home_club_goals
        side_goals[(r.game_id, r.away_club_id)] = r.away_club_goals
    team_games = defaultdict(list)
    for (gid, cid) in st.index:
        team_games[cid].append((gd.get(gid), gid))
    team_rows, player_rows = [], []
    for cid, lst in team_games.items():
        lst.sort()
        hist = deque(maxlen=WINDOW)          # (date, starters, minutes{}, goals{}, team goals)
        dates = deque(maxlen=12)
        for day, gid in lst:
            xi = st.get((gid, cid), frozenset())
            # ---- the team, before this game
            if len(hist) >= 3:
                starts = defaultdict(int)
                gl = defaultdict(int)
                for _, s_, _, g_, _ in hist:
                    for p in s_:
                        starts[p] += 1
                    for p, v in g_.items():
                        gl[p] += v
                usual = {p for p, k in starts.items() if k >= 3}
                top = max(gl.items(), key=lambda kv: kv[1]) if gl else (None, 0)
                team_rows.append({"game_id": gid, "club_id": cid, "usual_missing": len(usual - xi),
                                  "usual_size": len(usual),
                                  "top_scorer_missing": int(top[1] >= 2 and top[0] not in xi),
                                  "games14": sum(1 for d in dates if 0 < (day - d).days <= 14),
                                  "rest_all": min((day - dates[-1]).days, 21) if dates else np.nan})
                # ---- each starter, before this game
                tg = sum(h[4] for h in hist)
                known = (gid, cid) in goals_of    # appearances (minutes, goals) recorded for this game
                for p in (xi if known else ()):
                    mins = sum(h[2].get(p, 0) for h in hist)
                    g5 = sum(h[3].get(p, 0) for h in hist)
                    player_rows.append({"game_id": gid, "club_id": cid, "player_id": p,
                                        "pos": POS.get(pos.get(p), "M"), "min5": mins / (90 * len(hist)),
                                        "starts5": sum(1 for h in hist if p in h[1]) / len(hist),
                                        "goals5": g5, "g90_5": g5 / max(mins, 90) * 90,
                                        "share5": g5 / tg if tg else 0.0, "team_goals5": tg / len(hist),
                                        "scored": int(goals_of.get((gid, cid), {}).get(p, 0) > 0)})
            hist.append((day, xi, mins_of.get((gid, cid), {}), goals_of.get((gid, cid), {}),
                         side_goals.get((gid, cid), 0)))
            dates.append(day)
    T = pd.DataFrame(team_rows)
    P = pd.DataFrame(player_rows)
    ev = pd.read_csv(RAW / "game_events.csv.gz", usecols=["game_id", "minute", "type", "club_id", "description"])
    gm = ev[(ev["type"] == "Goals") & ev["minute"].between(1, 120)]["minute"].clip(upper=95)
    hist_min = np.bincount(gm.astype(int), minlength=96)[1:96].astype(float)
    return {"team": T, "players": P, "minutes": (hist_min / hist_min.sum()).tolist(), "games": games,
            "names": names, "events": ev}
