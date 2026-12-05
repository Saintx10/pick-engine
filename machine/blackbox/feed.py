"""The feeds: raw match facts, nothing interpreted.

Every club's life is a sequence of matches. For each match the new brain reads,
it is handed, for both clubs, their last LAST matches exactly as they happened,
from the club's own side:

    where      home or away, a cup tie or not, how long ago
    what       goals for and against, at half time and full time
    how        shots, shots on target, corners, cards (when recorded)
    belief     what the bookmakers thought before it (closing prices, margin removed)

and, for the match itself, only what is known before kick-off: the league, the
morning prices (when there are any, the same the old brain sees) and each club's
rest. No ratings, no formulas, no hand-made features: the black box decides
what any of it means.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LAST = 20
GOALS = 7                     # scorelines 0..6 per side (6 means 6 or more)
STEP = ["home", "gf", "ga", "hf", "ha", "ht_ok", "sf", "sa", "tf", "ta", "shots_ok", "cf", "ca", "corners_ok",
        "kf", "ka", "cards_ok", "pw", "pd", "pl", "price_ok", "po", "ou_ok", "cup", "ago", "present"]
NOW = ["ph", "pd", "pa", "price_ok", "po", "ou_ok", "cup", "rest_h", "rest_a"]


def _nv(a, b, c):
    inv = np.stack([1 / a, 1 / b, 1 / c], 1)
    return inv / inv.sum(1, keepdims=True)


def _f(x):
    return np.nan_to_num(np.asarray(x, dtype="float64"), nan=0.0)


def build(df: pd.DataFrame, leagues: dict | None = None) -> dict:
    """df: one row per match (history.load or v1 prepare), any order. Returns arrays aligned to
    df sorted by date: seq_h/seq_a [M, LAST, len(STEP)], now [M, len(NOW)], league [M], labels."""
    d = df.sort_values("date", kind="stable").reset_index(drop=True)
    M = len(d)
    date = d["date"].to_numpy("datetime64[D]")
    hg, ag = d["hg"].to_numpy(float), d["ag"].to_numpy(float)
    ht = d[["hg1", "ag1"]].to_numpy(float) if "hg1" in d else np.full((M, 2), np.nan)
    sh = d[["hs", "as_"]].to_numpy(float) if "hs" in d else np.full((M, 2), np.nan)
    st = d[["hst", "ast"]].to_numpy(float) if "hst" in d else np.full((M, 2), np.nan)
    co = d[["hc", "ac"]].to_numpy(float) if "hc" in d else np.full((M, 2), np.nan)
    yc = d[["hy", "ay"]].to_numpy(float) if "hy" in d else np.full((M, 2), np.nan)
    rc = d[["hr", "ar"]].to_numpy(float) if "hr" in d else np.zeros((M, 2))
    cards = yc + np.nan_to_num(rc)
    close = _nv(d["o_h"].to_numpy(float), d["o_d"].to_numpy(float), d["o_a"].to_numpy(float)) if "o_h" in d \
        else np.full((M, 3), np.nan)
    ou = (1 / d["o_o25"]) / (1 / d["o_o25"] + 1 / d["o_u25"]) if "o_o25" in d else pd.Series(np.nan, index=d.index)
    ou = ou.to_numpy(float)
    cup = d["knockout"].fillna(0).to_numpy(float) if "knockout" in d else np.zeros(M)

    # one row per (match, side): the match as that club lived it
    rows = []
    for side, (f, a) in (("h", (0, 1)), ("a", (1, 0))):
        is_home = 1.0 if side == "h" else 0.0
        g = (hg, ag) if side == "h" else (ag, hg)
        P = close[:, [0, 1, 2]] if side == "h" else close[:, [2, 1, 0]]
        rows.append(np.column_stack([
            np.full(M, is_home), _f(g[0]) / 3, _f(g[1]) / 3,
            _f(ht[:, f]) / 3, _f(ht[:, a]) / 3, (~np.isnan(ht[:, 0])).astype(float),
            _f(sh[:, f]) / 15, _f(sh[:, a]) / 15, _f(st[:, f]) / 6, _f(st[:, a]) / 6, (~np.isnan(sh[:, 0])).astype(float),
            _f(co[:, f]) / 6, _f(co[:, a]) / 6, (~np.isnan(co[:, 0])).astype(float),
            _f(cards[:, f]) / 3, _f(cards[:, a]) / 3, (~np.isnan(cards[:, 0])).astype(float),
            _f(P[:, 0]), _f(P[:, 1]), _f(P[:, 2]), (~np.isnan(P[:, 0])).astype(float),
            _f(ou), (~np.isnan(ou)).astype(float), cup]))
    step = np.vstack(rows).astype("float32")                        # [2M, len(STEP)-2]
    team = np.concatenate([d["home"].to_numpy(), d["away"].to_numpy()])
    when = np.concatenate([date, date])
    match = np.concatenate([np.arange(M), np.arange(M)])

    # each club's previous LAST matches, strictly before the day
    order = np.lexsort((when, team))
    t_sorted, w_sorted = team[order], when[order]
    prev = np.full((2 * M, LAST), -1, dtype=np.int64)
    start = 0
    for k in range(1, 2 * M + 1):
        if k == 2 * M or t_sorted[k] != t_sorted[start]:
            idx = order[start:k]
            ww = w_sorted[start:k]
            # first position of each day within the club's block, so same-day rows never see each other
            first = np.searchsorted(ww, ww, side="left")
            for j in range(len(idx)):
                lo = max(0, first[j] - LAST)
                p = idx[lo:first[j]]
                if len(p):
                    prev[idx[j], LAST - len(p):] = p
            start = k

    def gather(sel):                                                  # sel: team-row ids [n]
        P = prev[sel]                                                 # [n, LAST]
        X = np.zeros((len(sel), LAST, len(STEP)), dtype="float32")
        ok = P >= 0
        X[..., :-2][ok] = step[P[ok]]
        ago = (when[sel][:, None] - when[np.where(ok, P, 0)]).astype("timedelta64[D]").astype(float)
        X[..., -2] = np.where(ok, np.log1p(np.clip(ago, 0, None)) / 7, 0)
        X[..., -1] = ok
        rest = np.where(ok[:, -1], ago[:, -1], 60.0)
        return X, rest

    sh_, rest_h = gather(np.arange(M))
    sa_, rest_a = gather(np.arange(M) + M)
    morning = _nv(d["p_h"].to_numpy(float), d["p_d"].to_numpy(float), d["p_a"].to_numpy(float)) if "p_h" in d \
        else np.full((M, 3), np.nan)
    mo = ((1 / d["p_o25"]) / (1 / d["p_o25"] + 1 / d["p_u25"])).to_numpy(float) if "p_o25" in d else np.full(M, np.nan)
    now = np.column_stack([_f(morning[:, 0]), _f(morning[:, 1]), _f(morning[:, 2]), (~np.isnan(morning[:, 0])).astype(float),
                           _f(mo), (~np.isnan(mo)).astype(float), cup,
                           np.log1p(np.clip(rest_h, 0, 60)) / 4, np.log1p(np.clip(rest_a, 0, 60)) / 4]).astype("float32")
    leagues = dict(leagues or {})
    for lg in d["league"].unique():
        leagues.setdefault(lg, len(leagues) + 1)                     # 0 = a league it has never seen
    lg = d["league"].map(leagues).fillna(0).to_numpy(np.int64)
    return {"frame": d, "seq_h": sh_, "seq_a": sa_, "now": now, "league": lg, "leagues": leagues, "step": step,
            "hg": np.clip(_f(hg), 0, GOALS - 1).astype(np.int64), "ag": np.clip(_f(ag), 0, GOALS - 1).astype(np.int64),
            "corners": co.astype("float32"), "cards": cards.astype("float32"),
            "scored": ~(np.isnan(hg) | np.isnan(ag))}
