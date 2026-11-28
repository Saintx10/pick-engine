"""The scorer model: the chance a starting player scores, learned from
1.4 million starts (Transfermarkt appearances, 2012-2026).

What it sees about a starter (his team's last 5 games, the same window the
live player memory keeps): minutes, starts, goals, goals per 90, his share of
his team's goals, his position, home or away, his team's recent goals, and
how many goals the score model expects from his team in this match.

It is not told who is "good". A player who scores a lot in a team that
scores a lot will look likely; the model learns, from history, how often
the obvious scorer does not score.
"""
from __future__ import annotations

import json
import pickle
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data" / "v1" / "scorer_model.pkl"
REPORT = ROOT / "data" / "v1" / "scorer_report.json"
COLS = ["pos_G", "pos_D", "pos_M", "pos_F", "min5", "starts5", "goals5", "g90_5", "share5", "team_goals5",
        "team_xg", "is_home"]
PARAMS = dict(objective="binary", n_estimators=300, learning_rate=0.04, num_leaves=31, min_child_samples=500,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.9, reg_lambda=1.0, verbose=-1, n_jobs=2)
GOALS_4PLUS = 4.45


def team_xg(S: np.ndarray, side: str, tail_mean: float = GOALS_4PLUS) -> np.ndarray:
    H = S.reshape(-1, 5, 5)
    g = np.array([0, 1, 2, 3, tail_mean])
    return (H.sum(2) @ g) if side == "h" else (H.sum(1) @ g)


def design(P: pd.DataFrame) -> pd.DataFrame:
    X = P.copy()
    for p in "GDMF":
        X[f"pos_{p}"] = (X["pos"] == p).astype(float)
    return X[COLS].astype(float)


def training_rows(players: pd.DataFrame, games: pd.DataFrame, mapping: pd.DataFrame, fd: pd.DataFrame,
                  blind: pd.DataFrame) -> pd.DataFrame:
    """Starters in matches the score model predicted blind, with that prediction."""
    S = blind[[f"s{k}" for k in range(25)]].to_numpy()
    b = blind[["date", "home", "away"]].copy()
    b["xg_h"], b["xg_a"] = team_xg(S, "h"), team_xg(S, "a")
    fdk = fd[["date", "home", "away"]].reset_index().rename(columns={"index": "fd_ix"})
    b = b.merge(fdk, on=["date", "home", "away"])
    m = mapping.merge(b[["fd_ix", "xg_h", "xg_a"]], on="fd_ix").merge(
        games[["game_id", "home_club_id", "away_club_id", "date"]], on="game_id")
    R = players.merge(m, on="game_id")
    R["is_home"] = (R["club_id"] == R["home_club_id"]).astype(float)
    R = R[(R["club_id"] == R["home_club_id"]) | (R["club_id"] == R["away_club_id"])]
    R["team_xg"] = np.where(R["is_home"] == 1, R["xg_h"], R["xg_a"])
    return R


def build(players, games, mapping, fd, blind) -> dict:
    R = training_rows(players, games, mapping, fd, blind)
    X, y = design(R), R["scored"].to_numpy()
    cut = pd.Timestamp(f"{date.today().year - 2}-07-01")
    tr, te = (R["date"] < cut).to_numpy(), (R["date"] >= cut).to_numpy()
    m = lgb.LGBMClassifier(**PARAMS).fit(X[tr], y[tr])
    p = m.predict_proba(X[te])[:, 1]
    yt = y[te]
    bins = np.clip((p * 20).astype(int), 0, 19)
    cal = {f"{b / 20:.2f}": [int((bins == b).sum()), round(float(yt[bins == b].mean()), 3)]
           for b in range(20) if (bins == b).sum() >= 200}
    # the name the Machine would give for each team: its most likely scorer
    T = R.loc[te, ["game_id", "club_id", "scored"]].assign(p=p)
    top = T.sort_values("p", ascending=False).drop_duplicates(["game_id", "club_id"])
    rep = {"training_starts": int(tr.sum()), "blind_starts": int(te.sum()),
           "blind_logloss": round(float(-np.mean(yt * np.log(p) + (1 - yt) * np.log(1 - p))), 4),
           "base_rate": round(float(yt.mean()), 4), "calibration": cal,
           "top_name_scored": round(float(top["scored"].mean()), 4),
           "top_name_scored_when_p_over_40": round(float(top.loc[top.p >= 0.40, "scored"].mean()), 4),
           "built": date.today().isoformat()}
    final = lgb.LGBMClassifier(**PARAMS).fit(X, y)
    with open(MODEL, "wb") as fh:
        pickle.dump({"model": final, "columns": COLS}, fh)
    REPORT.write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return rep


_M = None


def load():
    global _M
    if _M is None and MODEL.exists():
        with open(MODEL, "rb") as fh:
            _M = pickle.load(fh)
    return _M


def live_rows(matches: list[list[dict]], xi: list[dict], xg: float, home: bool) -> pd.DataFrame:
    """Features for live starters from the player memory (last 5 team matches, newest first)."""
    last = matches[:5]
    n = max(len(last), 1)
    tg = sum(r["goals"] for rows in last for r in rows)
    out = []
    for p in xi:
        rows = [r for ms in last for r in ms if str(r["id"]) == str(p.get("id")) or r["name"] == p["name"]]
        mins = sum(r["minutes"] for r in rows)
        g5 = sum(r["goals"] for r in rows)
        out.append({"name": p["name"], "pos": p.get("pos", "M"), "min5": mins / (90 * n),
                    "starts5": sum(1 for r in rows if r["starter"]) / n, "goals5": g5,
                    "g90_5": g5 / max(mins, 90) * 90, "share5": g5 / tg if tg else 0.0,
                    "team_goals5": tg / n, "team_xg": xg, "is_home": float(home)})
    return pd.DataFrame(out)


def chances(matches, xi, xg, home) -> list[tuple[str, float]]:
    m = load()
    if not m or not xi:
        return []
    R = live_rows(matches, xi, xg, home)
    p = m["model"].predict_proba(design(R))[:, 1]
    return sorted(zip(R["name"], p.round(4)), key=lambda t: -t[1])
