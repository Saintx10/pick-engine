"""One row per match, everything known before kickoff, nothing interpreted.

    team picture     attack/defence ratings for goals, shots, shots on target,
                     corners and cards; Elo; form; table position and what is
                     at stake; promotion/relegation (brain.ratings, replayed
                     day by day so nothing is seen early)
    calendar         rest days; games in the last 14 days, cups and Europe
                     included where the player data reaches
    the XI           how many usual starters are missing; whether the in-form
                     scorer is missing (actual lineups in history; the
                     predicted or confirmed XI live)
    early odds       the morning prices for home/draw/away and over/under 2.5,
                     margin removed: one input among many, never an anchor
    league           the league's own goal, corner and card rates

The model is told none of what these mean.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..brain import ratings as RT

TEAM_COLS = ["usual_missing", "usual_size", "top_scorer_missing", "games14", "rest_all"]


def early_odds(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    inv = np.stack([1 / df["p_h"], 1 / df["p_d"], 1 / df["p_a"]], axis=1)
    nv = inv / inv.sum(axis=1, keepdims=True)
    ou = np.stack([1 / df["p_o25"], 1 / df["p_u25"]], axis=1)
    out["odds_h"], out["odds_d"], out["odds_a"] = nv[:, 0], nv[:, 1], nv[:, 2]
    out["odds_o25"] = (ou / ou.sum(axis=1, keepdims=True))[:, 0]
    return out


def matrix(F: pd.DataFrame, odds: pd.DataFrame, team: pd.DataFrame | None, league: pd.Series) -> pd.DataFrame:
    """F: ratings features (r_*_h/_a etc.); team: TM features with *_h/_a columns (or None)."""
    X = F.copy()
    for c in list(X.columns):
        if X[c].dtype == object:
            X[c] = pd.to_numeric(X[c], errors="coerce")
    X = X.join(odds)
    if team is not None:
        X = X.join(team)
    for c in TEAM_COLS:
        for s in ("h", "a"):
            if f"{c}_{s}" not in X:
                X[f"{c}_{s}"] = np.nan
    X["tier"] = league.map(RT.TIER).fillna(1).to_numpy()
    X["elo_gap"] = X["elo_h"] - X["elo_a"]
    X = comp_columns(X).astype(float)
    from ..doctrine.lang import silenced_columns
    for c in silenced_columns():          # inputs the Doctrine has decided not to listen to
        if c in X:
            X[c] = np.nan
    return X


def comp_columns(X: pd.DataFrame) -> pd.DataFrame:
    """League matches: kind 0, no knockout, both clubs in the league's own tier, leagues equal."""
    for c in ("comp_kind", "knockout", "lgelo_gap"):
        X[c] = pd.to_numeric(X[c], errors="coerce").fillna(0) if c in X else 0.0
    for c in ("tier_h", "tier_a"):
        X[c] = pd.to_numeric(X[c], errors="coerce").fillna(X["tier"]) if c in X else X["tier"]
    return X


def team_features(fd: pd.DataFrame, mapping: pd.DataFrame, T: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """TM per-club rows -> per fd match columns *_h / *_a."""
    g = games.set_index("game_id")[["home_club_id", "away_club_id"]]
    m = mapping.join(g, on="game_id")
    Ti = T.set_index(["game_id", "club_id"])
    out = pd.DataFrame(index=fd.index, columns=[f"{c}_{s}" for c in TEAM_COLS for s in ("h", "a")], dtype=float)
    for side, col in (("h", "home_club_id"), ("a", "away_club_id")):
        key = pd.MultiIndex.from_arrays([m["game_id"], m[col]])
        vals = Ti.reindex(key)
        for c in TEAM_COLS:
            out.loc[m["fd_ix"].to_numpy(), f"{c}_{side}"] = vals[c].to_numpy()
    return out
