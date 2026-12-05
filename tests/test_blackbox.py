import numpy as np
import pandas as pd

from machine.blackbox import feed as FD
from machine.blackbox import live as BB


def _hist():
    rows = []
    for k in range(30):
        day = pd.Timestamp("2026-01-01") + pd.Timedelta(days=7 * k)
        rows.append({"date": day, "league": "E0", "home": "A" if k % 2 else "B", "away": "B" if k % 2 else "A",
                     "hg": k % 3, "ag": 1, "o_h": 2.0, "o_d": 3.4, "o_a": 3.6})
    rows.append({"date": pd.Timestamp("2026-08-01"), "league": "E0", "home": "A", "away": "C", "hg": np.nan, "ag": np.nan})
    rows.append({"date": pd.Timestamp("2026-08-01"), "league": "E0", "home": "B", "away": "D", "hg": 9, "ag": 9})
    return pd.DataFrame(rows)


def test_the_memory_never_sees_the_day_it_predicts_or_after():
    D = FD.build(_hist())
    fr = D["frame"]
    i = int(fr.index[(fr["home"] == "A") & (fr["away"] == "C")][0])
    seq = D["seq_h"][i]
    assert seq[:, -1].sum() == FD.LAST                    # twenty past matches remembered
    # B's 9-9 on the same day is never in anyone's memory for that day
    assert (seq[:, 1] * 3 < 8).all() and (seq[:, 2] * 3 < 8).all()
    j = int(fr.index[(fr["home"] == "B") & (fr["away"] == "D")][0])
    assert (D["seq_h"][j][:, 1] * 3 < 8).all()
    assert D["seq_a"][i][:, -1].sum() == 0               # a club with no past has an empty memory


def test_a_reading_becomes_market_chances():
    g = np.zeros((FD.GOALS, FD.GOALS))
    g[2, 1] = 1.0                                           # certain: 2-1 to the home side
    p = BB.chances(g)
    assert p["1x2-home"] > 0.999 and p["1x2-away"] < 1e-6
    assert p["over-under-over-2-5"] > 0.999 and p["over-under-under-2-5"] < 1e-6
    assert p["gg-ng-yes"] > 0.999
    g = np.zeros((FD.GOALS, FD.GOALS))
    g[1, 1] = 1.0                                           # a 1-1: draw-no-bet is void, so its chance isn't 0 or 1 by accident
    p = BB.chances(g)
    assert p["1x2-draw"] > 0.999


def test_view_simulates_real_draws():
    g = np.zeros((FD.GOALS, FD.GOALS))
    g[1, 0], g[0, 0] = 0.6, 0.4
    v = BB.view({"grid": g, "rates": [5, 4, 2, 2], "memory": {"home": [], "away": []}}, seed=1)
    s = v["sims"]
    assert s["home"] + s["draw"] + s["away"] == s["n"] == 10000
    assert 5700 < s["home"] < 6300 and s["away"] == 0 and s["common"][0][0] == "1-0"
