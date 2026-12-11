"""The school's arithmetic (the PyTorch part runs on GitHub Actions): answers -> rows, the judge taught on
earlier seasons only, and the calls it would have made."""
import numpy as np

from machine import judge as J
from machine import school as S


def _season(s, n=3000, bias=(-0.10, 0.0), seed=0):
    rng = np.random.default_rng(seed + s)
    markets = ["Bookings - Over/Under", "Over/Under"]
    P = rng.uniform(0.35, 0.9, (n, 2))
    won = (rng.random((n, 2)) < np.clip(P + np.array(bias), 0, 1)).astype(np.uint8)
    ok = np.ones_like(won)
    return S.rows_from(P, won, ok, np.zeros(2), markets, np.array([0.6, 0.6]), np.arange(n) + 10_000 * s, s)


def test_rows_keep_only_settled_answers_in_the_band():
    P = np.array([[0.2, 0.6], [0.7, 0.99]])
    R = S.rows_from(P, np.ones((2, 2)), np.array([[1, 0], [1, 1]]), np.zeros(2), ["Over/Under", "Corners"],
                    np.array([0.5, 0.5]), np.array([1, 2]), 0)
    assert R["p"].tolist() == [np.float32(0.7)]
    assert R["kind"][0] == J.KINDS.index("Goals")


def test_graded_season_by_season_on_unseen_answers():
    R = S._cat([_season(s) for s in range(3)])
    rep = S.grade(R, ["2023-07-01", "2024-07-01", "2025-07-01"], np.array([True, True]))["record"]
    assert [r["season"] for r in rep] == ["2024-07-01", "2025-07-01"]
    for r in rep:
        assert r["loss_judged"] < r["loss_brain"]        # it learned bookings run 10 points high
        assert r["call_judged"]["n"] == r["matches"] or r["call_judged"]["n"] > 0
        assert abs(r["call_judged"]["said"] - r["call_judged"]["won"]) < abs(r["call_brain"]["said"] - r["call_brain"]["won"])


def test_a_call_needs_the_price_floor():
    R = {"p": np.array([0.8, 0.6, 0.55], np.float32), "normal": np.full(3, 0.5, np.float32), "kind": np.zeros(3, np.int8),
         "won": np.array([1, 0, 1], np.uint8), "match": np.array([1, 1, 2]), "market": np.array([0, 0, 0]),
         "season": np.zeros(3, np.int8)}
    cs = S.calls(R, R["p"], np.array([True]))
    said, won = cs["call_brain"]
    assert said.tolist() == [np.float32(0.6), np.float32(0.55)]      # 0.80 is under 1.30 at the Machine's price
