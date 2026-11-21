"""Closing line value: did the market move toward the Machine's pick?

football-data.co.uk publishes each match's closing odds a day or two after
it is played. For every graded pick the Machine re-anchors its goal model
to those closing prices, re-prices the exact selection it picked and
compares with the morning market price:

    CLV = closing probability / morning market probability - 1

Positive CLV means the market later agreed with the pick. It is a much
faster, less noisy sign of real edge than wins and losses. Costs no API
requests. Run after grading:  python -m machine.clv
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .grade import CATALOG, LEDGER
from .history import load
from .market import anchor_goals
from .simulate import MatchExpectation, settle, simulate


def demargin(*odds):
    inv = np.array([1 / o for o in odds])
    return inv / inv.sum()


def closing_fair(row) -> dict:
    fair = {}
    for pre in ("ps", "avg"):
        h, d, a = (getattr(row, f"{pre}_{c}", np.nan) for c in "hda")
        if all(isinstance(x, (int, float)) and x == x and x > 1 for x in (h, d, a)):
            p = demargin(h, d, a)
            fair.update({"1x2-home": p[0], "1x2-away": p[2]})
            break
    for pre in ("ps", "avg"):
        o, u = getattr(row, f"{pre}_o25", np.nan), getattr(row, f"{pre}_u25", np.nan)
        if all(isinstance(x, (int, float)) and x == x and x > 1 for x in (o, u)):
            fair["over-under-over-2-5"] = demargin(o, u)[0]
            break
    return fair


def find_match(hist: pd.DataFrame, code: str, home: str, away: str, date: str):
    d = hist[(hist["league"] == code) & (hist["home"] == home) & (hist["away"] == away)]
    day = pd.Timestamp(date)
    d = d[(d["date"] >= day - pd.Timedelta(days=1)) & (d["date"] <= day + pd.Timedelta(days=1))]
    return None if d.empty else d.iloc[0]


def run(n_sims: int = 20000) -> int:
    if not LEDGER.exists():
        return 0
    df = pd.read_csv(LEDGER)
    if "clv" not in df:
        df["clv"] = np.nan
    todo = df[df["clv"].isna() & df["league_code"].notna() & df["home_fd"].notna()]
    if todo.empty:
        return 0
    hist = load(refresh_current=True)
    done = 0
    for i, r in todo.iterrows():
        e = CATALOG.get(r["selection_id"])
        if not e or e.get("group") != "goals":
            continue  # only goal markets can be re-priced from 1X2 + totals
        m = find_match(hist, r["league_code"], r["home_fd"], r["away_fd"], r["date"])
        if m is None:
            continue  # closing odds not published yet; try again tomorrow
        fair = closing_fair(m)
        if len(fair) < 2:
            continue
        exp, _ = anchor_goals(fair, -0.05, 0.44, (1.4, 1.1))
        F = simulate(exp, n_sims, seed=int(r["fixture_id"]) % (2 ** 31))
        p_close = settle(F, e["rule"])[0]
        # like for like: the same model anchored to morning vs closing prices
        base = r.get("p_market_sim")
        if base == base and base and float(base) > 0:
            df.at[i, "clv"] = round(p_close / float(base) - 1, 4)
            done += 1
    df.to_csv(LEDGER, index=False)
    return done


if __name__ == "__main__":
    print("CLV computed for", run(), "ledger rows")
