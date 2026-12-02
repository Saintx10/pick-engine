"""What each input really adds, on seasons the models never saw.

The score model is refitted once per input group with that group blanked
(LightGBM then treats it as unknown), on everything before each test season,
and scored on the same league matches of that season (25-scoreline log loss).
A positive "costs when removed" with an interval above 0 means the input earns
its place; an interval around 0 means it adds nothing measurable.

    early prices     the morning's bookmaker prices (match result, over 2.5)
    team sheets      who usually plays and who is missing, top scorer missing, games in 14 days
    table and form   points per game, rank, gaps to top and safety, recent form
    shots and rates  attack/defence rates (goals, shots, corners, cards) and league levels
    cup history      the cup and European matches (training rows, not features)

The live-only inputs (the adversary's line-up scenarios, the Premier League's
availability list) did not exist for past matches, so they cannot be ablated
here; the call log measures them going forward.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "v1" / "ablation.json"
GROUPS = {
    "early prices": ["odds_h", "odds_d", "odds_a", "odds_o25"],
    "team sheets": ["usual_missing_h", "usual_missing_a", "usual_size_h", "usual_size_a", "top_scorer_missing_h",
                    "top_scorer_missing_a", "games14_h", "games14_a", "rest_all_h", "rest_all_a"],
    "table and form": ["form_pts_h", "form_gd_h", "form_pts_a", "form_gd_a", "ppg_h", "rank_frac_h", "gap_top_h",
                       "gap_safe_h", "games_left_h", "ppg_a", "rank_frac_a", "gap_top_a", "gap_safe_a", "games_left_a"],
    "shots and rates": ["r_goals_h", "r_goals_a", "lg_goals", "r_shots_h", "r_shots_a", "lg_shots", "r_sot_h",
                        "r_sot_a", "lg_sot", "r_corners_h", "r_corners_a", "lg_corners", "r_cards_h", "r_cards_a",
                        "lg_cards"],
}
TRAIN_SEASONS = 8


def _fit_predict(X, y, tr, te):
    import lightgbm as lgb
    from ..v1 import score as SC
    m = lgb.LGBMClassifier(**{**SC.CLS, "random_state": 0})
    m.fit(X[tr], y[tr])
    P = np.zeros((te.sum(), 25))
    P[:, m.classes_] = m.predict_proba(X[te])
    return P


def run(seasons: int = 2, df=None, X=None) -> dict:
    from ..v1 import cups as CU
    from ..v1 import score as SC
    from .scoring import boot_diff
    if df is None:
        df, X, *_ = SC.prepare()
    y = SC.scoreline_class(df["hg"].to_numpy(), df["ag"].to_numpy())
    cup = df["league"].isin(list(CU.CODES)).to_numpy()
    end = int(df.loc[df["date"] < pd.Timestamp.today() - pd.Timedelta(days=330), "season"].max())
    rep = {"seasons": [], "groups": {}}
    loss = {}
    for s in range(end - seasons + 1, end + 1):
        lo, hi = pd.Timestamp(f"{s}-07-01"), pd.Timestamp(f"{s + 1}-07-01")
        d = df["date"]
        tr = ((d < lo) & (d >= lo - pd.Timedelta(days=365 * TRAIN_SEASONS))).to_numpy()
        te = ((d >= lo) & (d < hi)).to_numpy() & ~cup
        if not te.any():
            continue
        rep["seasons"].append(s)
        yt = y[te]
        L = lambda P: -np.log(np.clip(P[np.arange(len(yt)), yt], 1e-9, 1))
        loss.setdefault("all inputs", []).append(L(_fit_predict(X, y, tr, te)))
        for g, cols in GROUPS.items():
            Xg = X.copy()
            Xg[[c for c in cols if c in Xg]] = np.nan
            loss.setdefault(g, []).append(L(_fit_predict(Xg, y, tr, te)))
            print(s, g, flush=True)
        loss.setdefault("cup history", []).append(L(_fit_predict(X, y, tr & ~cup, te)))
    base = np.concatenate(loss["all inputs"])
    rep["matches"] = int(len(base))
    rep["all inputs log loss"] = round(float(base.mean()), 4)
    for g in list(GROUPS) + ["cup history"]:
        rep["groups"][g] = {"costs_when_removed": boot_diff(np.concatenate(loss[g]), base)}
    OUT.write_text(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
