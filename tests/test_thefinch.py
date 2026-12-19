"""THE FINCH follows its guide: the guide's own worked numbers, checked."""
import math

from thefinch import stats as S
from thefinch.run import wins


def test_overround_and_arbitrage():
    f = S.fair([0.55, 0.50])                      # asks sum to 1.05: the margin is taken out
    assert abs(sum(f) - 1) < 1e-12 and abs(f[0] - 0.55 / 1.05) < 1e-12
    assert S.arbitrage([0.48, 0.49]) and not S.arbitrage([0.55, 0.50])


def test_edge_bar_and_bayes():
    assert abs(S.edge(0.60, 0.55, 0.01) - 0.04) < 1e-12
    assert not S.clears(0.60, 0.55, 0.01, 0.01, 0.03) and S.clears(0.66, 0.55, 0.01, 0.01, 0.03)
    assert abs(S.bayes(0.5, math.log(3)) - 0.75) < 1e-9           # even money, evidence 3x as likely: 0.75
    assert abs(S.shrink(7, 10) - 9 / 14) < 1e-12                   # 7-3 with Beta(2,2) -> Beta(9,5) = 64.3%


def test_grading():
    ps, ys = [0.9, 0.1, 0.8, 0.3], [1, 0, 1, 0]
    assert abs(S.brier(ps, ys) - (0.01 + 0.01 + 0.04 + 0.09) / 4) < 1e-12
    assert S.log_loss(ps, ys) > 0 and S.brier_skill(ps, [0.5] * 4, ys) > 0
    assert S.calibration(ps, ys)[0][1] == 1


def test_trades_needed_and_kelly():
    assert abs(S.trades_needed(0.02) - 2750) < 10 and abs(S.trades_needed(0.10) - 110) < 2 and abs(S.trades_needed(0.05) - 440) < 2
    assert abs(S.kelly(0.6, 0.5) - 0.2) < 1e-12 and abs(S.kelly(0.4, 0.5, "no") - 0.2) < 1e-12 and S.kelly(0.4, 0.5) == 0
    capped = S.cap({1: 0.1, 2: 0.1, 3: 0.05}, {1: "a", 2: "a", 3: "b"}, 0.15)
    assert abs(capped[1] + capped[2] - 0.15) < 1e-12 and capped[3] == 0.05


def test_return_over_time_and_evidence():
    assert abs(S.ret(0.6, 0.5) - 0.2) < 1e-12
    assert S.annual(0.02, 7) > S.annual(0.05, 90)                 # a small quick edge beats a slow bigger one
    assert S.level(0, 0, None, None, None) == 0 and S.level(10, -1, None, None, None) == 1
    assert S.level(500, 10, 3.5, 0.01, 2.5) == 4 and S.level(500, 10, 2.0, 0.01, 2.5) == 2


def test_bias_table_and_bootstrap():
    t = S.bias_table([0.05] * 100 + [0.95] * 100, [0] * 97 + [1] * 3 + [1] * 97 + [0] * 3)
    assert t[0][2] < 0 < t[-1][2]                                   # longshots overpriced, favourites under
    mc = S.bootstrap([0.05, -0.05, 0.04, -0.03], 50, runs=500)
    assert 0 <= mc["dd_median"] <= mc["dd_1_in_20"] <= 1


def test_settles():
    assert wins("1X2", "Home", 2, 1) and wins("DC", "Draw/Away", 1, 1) and not wins("DC", "Home/Away", 0, 0)
    assert wins("OU2.5", "Over 2.5", 2, 1) and wins("OU3", "Over 3", 2, 1) is None
