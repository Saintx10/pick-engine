import numpy as np
import pandas as pd

from machine.brain import ratings as RT
from machine.brain.memory import calibrate, context


def _league(n_days=60, seed=0):
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(8)]
    rows = []
    for d in range(n_days):
        h, a = rng.choice(teams, 2, replace=False)
        rows.append({"date": pd.Timestamp("2024-08-01") + pd.Timedelta(days=d), "league": "E0", "season": 2024,
                     "home": h, "away": a, "hg": rng.poisson(1.5), "ag": rng.poisson(1.1), "hg1": 0, "ag1": 0,
                     "hs": rng.poisson(13), "as_": rng.poisson(10), "hst": rng.poisson(5), "ast": rng.poisson(4),
                     "hc": rng.poisson(5), "ac": rng.poisson(4), "hy": rng.poisson(2), "ay": rng.poisson(2),
                     "hr": 0, "ar": 0})
    return pd.DataFrame(rows)


def test_features_never_see_the_future():
    df = _league()
    F1, _ = RT.replay(df)
    cut = df["date"].iloc[40]
    df2 = df.copy()
    late = df2["date"] >= cut
    df2.loc[late, ["hg", "ag", "hs", "hc"]] = 9   # rewrite every result from the cut-off on
    F2, _ = RT.replay(df2)
    early = df["date"] <= cut                     # the cut-off day's own features included
    pd.testing.assert_frame_equal(F1[early], F2[early])
    assert not F1[~early].equals(F2[~early])      # (and later ones do change)


def test_state_pickles_and_reads_live():
    import pickle
    _, R = RT.replay(_league())
    R2 = pickle.loads(pickle.dumps(R))
    f = R2.features("T1", "T2", "E0", 2024, pd.Timestamp("2024-10-15"))
    assert f["r_goals_h"] is not None and f["elo_h"] != 1500.0


def test_calibration_without_memory_is_identity():
    assert calibrate(0.63, "Over/Under", (1.4, 1.1), None) == (0.63, False)
    m = {"Over/Under": {"a": -0.1, "b": 1.0, "ctx": {}, "n": 5000, "said": 0.6, "won": 0.58}}
    p, known = calibrate(0.63, "Over/Under", (1.4, 1.1), m)
    assert known and p < 0.63
    assert context(2.4, 0.6).startswith("lopsided")
