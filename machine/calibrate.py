"""Test each research signal against history: does it predict goals
BEYOND what the bookmakers' closing prices already know?

For every match in the test seasons:
  market lambdas  <- anchored to closing 1X2 and over/under 2.5 odds
  signals         <- computed with data available before kickoff only
  model           goals ~ Poisson(market_lambda * exp(beta . signals))
A beta near zero means the market already prices that signal.

    python -m machine.calibrate 2425 2526
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .history import LEAGUES, load
from .market import anchor_goals
from .models import fit_league

OUT = Path(__file__).resolve().parents[1] / "data" / "backtest"
SIGNALS = ["perf_gap", "form_gap", "finishing_gap", "late_pressure", "late_nothing", "xg_gap"]
STATE = Path(__file__).resolve().parents[1] / "data" / "state"
JOURNAL = Path(__file__).resolve().parents[1] / "data" / "journal"


def demargin(*odds):
    inv = np.array([1 / o for o in odds])
    return inv / inv.sum()


def table_before(d: pd.DataFrame, date) -> dict:
    pts, gp = {}, {}
    for r in d[d["date"] < date].itertuples():
        for t, f, a in ((r.home, r.hg, r.ag), (r.away, r.ag, r.hg)):
            pts[t] = pts.get(t, 0) + (3 if f > a else 1 if f == a else 0)
            gp[t] = gp.get(t, 0) + 1
    order = sorted(pts, key=lambda t: -pts[t])
    return {t: (i + 1, pts[t], gp[t], len(order), pts[order[0]],
                pts[order[min(len(order) - 3, len(order) - 1)]] if len(order) > 3 else 0)
            for i, t in enumerate(order)}


def rows_for_season(df: pd.DataFrame, season: str) -> list[dict]:
    rows = []
    for lg in LEAGUES:
        d = df[(df["league"] == lg) & (df["season"] == season)].dropna(subset=["avg_h", "avg_o25"])
        if d.empty:
            continue
        week = d["date"].min()
        while week <= d["date"].max():
            nxt = week + pd.Timedelta(days=7)
            games = d[(d["date"] >= week) & (d["date"] < nxt)]
            if len(games):
                m = fit_league(df, lg, week, with_rho=False)
                g, s = m.stats["goals"], m.stats.get("sot")
                table = table_before(d, week)
                lg_hist = df[(df["league"] == lg) & (df["date"] < week)]
                for r in games.itertuples():
                    p1 = demargin(r.avg_h, r.avg_d, r.avg_a)
                    po = demargin(r.avg_o25, r.avg_u25)
                    fair = {"1x2-home": p1[0], "1x2-away": p1[2], "over-under-over-2-5": po[0]}
                    base = m.expectation(r.home, r.away)
                    mk, _ = anchor_goals(fair, -0.05, 0.45, (base.lam_h, base.lam_a))
                    row = {"league": lg, "date": r.date, "hg": r.hg, "ag": r.ag,
                           "hg1": getattr(r, "hg1", np.nan), "ag1": getattr(r, "ag1", np.nan),
                           "home": r.home, "away": r.away, "rho": -0.05,
                           "c_h": r.avg_h, "c_d": r.avg_d, "c_a": r.avg_a,
                           "c_o25": r.avg_o25, "c_u25": r.avg_u25,
                           "mk_h": mk.lam_h, "mk_a": mk.lam_a}
                    xgm = m.xg_means(r.home, r.away)
                    for k, (side, team, opp, lb, lm) in enumerate((("h", r.home, r.away, base.lam_h, mk.lam_h),
                                                                   ("a", r.away, r.home, base.lam_a, mk.lam_a))):
                        row[f"perf_gap_{side}"] = np.log(lb / lm)
                        row[f"xg_gap_{side}"] = np.log(xgm[k] / lm) if xgm else 0.0
                        last = lg_hist[(lg_hist["home"] == team) | (lg_hist["away"] == team)].tail(5)
                        if len(last) >= 3:
                            gf = np.where(last["home"] == team, last["hg"], last["ag"]).sum()
                            row[f"form_gap_{side}"] = np.log((gf / len(last) + 0.5) / (lm + 0.5))
                        else:
                            row[f"form_gap_{side}"] = 0.0
                        ig, isot = g.idx(team), (s.idx(team) if s else None)
                        row[f"finishing_gap_{side}"] = (s.att[isot] - g.att[ig]) if ig is not None and isot is not None else 0.0
                        t = table.get(team)
                        late = t is not None and t[2] / (2 * (t[3] - 1)) >= 0.7
                        pressure = late and (t[4] - t[1] <= 6 and t[0] <= 3 or abs(t[1] - t[5]) <= 5 and t[0] >= t[3] - 5)
                        row[f"late_pressure_{side}"] = float(bool(pressure))
                        row[f"late_nothing_{side}"] = float(late and not pressure)
                    rows.append(row)
            week = nxt
        print(season, lg, "done", flush=True)
    return rows


def fit(res: pd.DataFrame) -> dict:
    y = np.concatenate([res["hg"], res["ag"]]).astype(float)
    base = np.concatenate([res["mk_h"], res["mk_a"]])
    cols = [np.concatenate([res[f"{s}_h"], res[f"{s}_a"]]) for s in SIGNALS]
    # a signal with (almost) no data this window can't be estimated
    live = [i for i, c in enumerate(cols) if np.count_nonzero(c) >= 300]
    X = np.column_stack([cols[i] for i in live])

    def nll(b):
        mu = base * np.exp(X @ b)
        return np.sum(mu - y * np.log(mu))

    b = minimize(nll, np.zeros(len(live)), method="BFGS")
    mu = base * np.exp(X @ b.x)
    info = (X * mu[:, None]).T @ X
    se = np.sqrt(np.diag(np.linalg.inv(info)))
    ll0, ll1 = nll(np.zeros(len(live))), b.fun
    sig = {s: {"beta": 0.0, "se": None, "z": 0.0, "estimated": False} for s in SIGNALS}
    for j, i in enumerate(live):
        sig[SIGNALS[i]] = {"beta": round(float(b.x[j]), 4), "se": round(float(se[j]), 4),
                           "z": round(float(b.x[j] / se[j]), 2), "estimated": True}
    return {"n_team_games": int(len(y)),
            "loglik_gain_per_game": round(float((ll0 - ll1) / len(y)), 5), "signals": sig}


def heldout_nll(res: pd.DataFrame, coef: dict) -> float:
    """Average Poisson negative log-likelihood of goals under given coefficients."""
    y = np.concatenate([res["hg"], res["ag"]]).astype(float)
    eta = np.zeros(len(y))
    for s_ in SIGNALS:
        if coef.get(s_):
            eta += coef[s_] * np.concatenate([res[f"{s_}_h"], res[f"{s_}_a"]])
    mu = np.concatenate([res["mk_h"], res["mk_a"]]) * np.exp(eta)
    return float(np.mean(mu - y * np.log(mu)))


def dream():
    """Weekly: re-test every signal on the last three seasons plus this one
    and update the coefficients the Machine uses. Only signals with solid
    evidence (|z| >= 2) get a coefficient, halved for safety."""
    from datetime import date
    from .history import season_codes
    y = date.today().year if date.today().month >= 7 else date.today().year - 1
    seasons = season_codes(y - 3, y)
    df = load()
    rows = []
    for s in seasons:
        rows += rows_for_season(df, s)
    res = pd.DataFrame(rows)
    STATE.mkdir(parents=True, exist_ok=True)
    path = STATE / "coef.json"
    old = json.loads(path.read_text())["coef"] if path.exists() else {}

    def propose(frame):
        o = fit(frame)
        return o, {n: round(float(np.clip(v["beta"] / 2, -0.15, 0.15)), 4) if abs(v["z"]) >= 2 else 0.0
                   for n, v in o["signals"].items()}

    # Finch's gate: a change must prove itself on matches it never saw.
    # Fit on past seasons, test on the current one against today's coefficients.
    past, now = res[res["date"] < res["date"].max() - pd.Timedelta(days=120)], \
        res[res["date"] >= res["date"].max() - pd.Timedelta(days=120)]
    _, trial = propose(past)
    ll_old, ll_new = heldout_nll(now, old), heldout_nll(now, trial)
    out, coef = propose(res)
    if ll_new > ll_old:
        verdict = f"Rejected: the new self did worse on unseen matches ({ll_new:.4f} vs {ll_old:.4f} per game)."
        coef = dict(old) if old else {k: 0.0 for k in coef}
    else:
        verdict = f"Accepted: better on unseen matches ({ll_new:.4f} vs {ll_old:.4f} per game)."
        # bounded: no coefficient moves more than 0.03 in one week
        coef = {k: round(float(np.clip(v, old.get(k, 0.0) - 0.03, old.get(k, 0.0) + 0.03)), 4) for k, v in coef.items()}
    path.write_text(json.dumps({"coef": coef, "seasons": seasons, "fit": out, "gate": verdict,
                                "updated": date.today().isoformat()}, indent=1))
    changes = [f"{k}: {old.get(k, 'none')} -> {v}" for k, v in coef.items() if old.get(k) != v]
    JOURNAL.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL / "journal.md", "a") as fh:
        fh.write(f"\n## {date.today().isoformat()} dream\n- Replayed {out['n_team_games'] // 2} matches "
                 f"({', '.join(seasons)}). " + ("Changed: " + "; ".join(changes) if changes else "No changes.") + " " + verdict + "\n")
    print(json.dumps(coef), *changes, sep="\n")


def main(seasons):
    df = load()
    rows = []
    for s in seasons:
        rows += rows_for_season(df, s)
    res = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / "signals.csv", index=False)
    out = fit(res)
    (OUT / "signal_calibration.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--dream"]:
        dream()
    else:
        main(sys.argv[1:] or ["2425", "2526"])
