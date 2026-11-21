"""Walk-forward backtest: refit weekly using only past data, predict the
next week's matches, compare with what happened and with bookmaker
closing odds. Run:  python -m machine.backtest 2526
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .history import LEAGUES, load
from .models import fit_league, goal_probs

OUT = Path(__file__).resolve().parents[1] / "data" / "backtest"


def demargin(*odds):
    inv = np.array([1 / o for o in odds])
    return inv / inv.sum()


def run(season: str = "2526"):
    df = load()
    rows = []
    for lg in LEAGUES:
        d = df[(df["league"] == lg) & (df["season"] == season)]
        if d.empty:
            continue
        start, end = d["date"].min(), d["date"].max()
        week = start
        while week <= end:
            nxt = week + pd.Timedelta(days=7)
            games = d[(d["date"] >= week) & (d["date"] < nxt)]
            if len(games):
                model = fit_league(df, lg, week)
                for r in games.itertuples():
                    e = model.expectation(r.home, r.away)
                    p = goal_probs(e)
                    stats = {}
                    for s, (hc, ac) in {"corners": ("hc", "ac"), "yellows": ("hy", "ay"),
                                        "shots": ("hs", "as_"), "sot": ("hst", "ast"),
                                        "fouls": ("hf", "af")}.items():
                        if s in e.stats:
                            stats[f"{s}_mu"] = e.stats[s][0] + e.stats[s][1]
                            stats[f"{s}_k"] = e.stats[s][2]
                            stats[f"{s}_y"] = getattr(r, hc) + getattr(r, ac)
                    rows.append({"league": lg, "date": r.date, "home": r.home, "away": r.away,
                                 "hg": r.hg, "ag": r.ag, **p, **stats,
                                 "coverage": model.coverage(r.home, r.away),
                                 "ps_h": r.ps_h, "ps_d": r.ps_d, "ps_a": r.ps_a,
                                 "avg_h": r.avg_h, "avg_d": r.avg_d, "avg_a": r.avg_a,
                                 "avg_o25": r.avg_o25, "avg_u25": r.avg_u25,
                                 "ps_o25": getattr(r, "ps_o25", np.nan),
                                 "ps_u25": getattr(r, "ps_u25", np.nan)})
            week = nxt
        print(lg, "done", flush=True)
    res = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / f"walkforward_{season}.csv", index=False)
    summary = summarise(res)
    (OUT / f"summary_{season}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return res, summary


def summarise(res: pd.DataFrame) -> dict:
    r = res.dropna(subset=["avg_h", "avg_d", "avg_a"]).copy()
    # market reference: Pinnacle closing where available, else average closing
    for c in "hda":
        r[f"mk_{c}"] = r[f"ps_{c}"].fillna(r[f"avg_{c}"])
    out = {"matches": int(len(r))}
    y = np.select([r.hg > r.ag, r.hg == r.ag], [0, 1], 2)
    model = r[["home", "draw", "away"]].to_numpy()
    mkt = np.vstack([demargin(a, b, c) for a, b, c in r[["mk_h", "mk_d", "mk_a"]].to_numpy()])
    ll = lambda P: float(-np.mean(np.log(np.clip(P[np.arange(len(y)), y], 1e-9, 1))))
    out["logloss_1x2_model"] = ll(model)
    out["logloss_1x2_market_close"] = ll(mkt)
    out["logloss_1x2_uniform"] = float(np.log(3))
    for wgt in (0.3, 0.5, 0.7):
        out[f"logloss_1x2_blend_{wgt}_model"] = ll(wgt * model + (1 - wgt) * mkt)

    # Over 2.5 calibration
    o = r.dropna(subset=["avg_o25", "avg_u25"])
    yo = ((o.hg + o.ag) > 2.5).to_numpy()
    po = o["over25"].to_numpy()
    mo = np.array([demargin(a, b)[0] for a, b in o[["avg_o25", "avg_u25"]].to_numpy()])
    bll = lambda p: float(-np.mean(np.where(yo, np.log(np.clip(p, 1e-9, 1)), np.log(np.clip(1 - p, 1e-9, 1)))))
    out["logloss_o25_model"], out["logloss_o25_market_avg"] = bll(po), bll(mo)
    bins = pd.cut(po, [0, .35, .45, .55, .65, 1])
    out["o25_calibration"] = {str(k): {"predicted": round(float(po[bins == k].mean()), 3),
                                       "actual": round(float(yo[bins == k].mean()), 3),
                                       "n": int((bins == k).sum())}
                              for k in bins.categories if (bins == k).sum()}

    # Naive value betting on closing average odds (edge > 5%)
    pnl, n = 0.0, 0
    for i, row in enumerate(r.itertuples()):
        for j, (p, odd) in enumerate(zip(model[i], (row.avg_h, row.avg_d, row.avg_a))):
            if p * odd > 1.05:
                n += 1
                pnl += (odd - 1) if y[i] == j else -1
    out["naive_value_bets"] = n
    out["naive_value_roi"] = round(pnl / n, 4) if n else None

    # Stat models: mean bias and log-likelihood gain vs a league-average guess
    from scipy.stats import nbinom
    for s in ("corners", "yellows", "shots", "sot", "fouls"):
        if f"{s}_mu" not in res:
            continue
        z = res.dropna(subset=[f"{s}_mu", f"{s}_y"])
        mu, yy, k = z[f"{s}_mu"].to_numpy(), z[f"{s}_y"].to_numpy(), z[f"{s}_k"].to_numpy() / 2
        base = z.groupby("league")[f"{s}_y"].transform("mean").to_numpy()
        lp = lambda m: nbinom.logpmf(yy, k, k / (k + m)).mean()
        out[f"{s}_mean_pred_vs_actual"] = [round(float(mu.mean()), 2), round(float(yy.mean()), 2)]
        out[f"{s}_loglik_gain_vs_league_avg"] = round(float(lp(mu) - lp(base)), 4)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "summary":
        res = pd.read_csv(OUT / f"walkforward_{sys.argv[1]}.csv", parse_dates=["date"])
        print(json.dumps(summarise(res), indent=2)); sys.exit()
    run(sys.argv[1] if len(sys.argv) > 1 else "2526")
