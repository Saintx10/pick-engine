import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from machine.simulate import MatchExpectation, simulate, settle, price_all

CAT = [e for e in json.loads((Path(__file__).parents[1] / "machine/catalog/markets.json").read_text())
       if not (e.get("rule") or {}).get("player_slot")]  # player rules: see test_catalog_v2
def _scores(lh, la):
    """A plain scoreline distribution in the brain's shape: home 0..4+ by away 0..4+ (independent goals)."""
    from scipy.stats import poisson
    def side(lam):
        p = poisson.pmf(np.arange(4), lam)
        return np.append(p, 1 - p.sum())
    return np.outer(side(lh), side(la)).ravel()


F = simulate(MatchExpectation(1.6, 1.1, score_probs=_scores(1.6, 1.1), tail={4: 0.6, 5: 0.3, 6: 0.1}), n=40000, seed=1)


def test_every_rule_evaluates():
    for e in CAT:
        if "rule" in e:
            p, push = settle(F, e["rule"])
            assert 0 <= p <= 1 and 0 <= push <= 1, e["id"]


def test_exhaustive_markets_sum_to_one():
    groups = defaultdict(list)
    for e in CAT:
        if "rule" in e:
            groups[e["market"]].append(e)
    checks = ["1X2", "Halftime/Fulltime", "Correct Score", "Exact Goals", "Which Team To Score",
              "Winning Margin", "Multiscores", "Highest Scoring Half", "Goal Range",
              "1X2 & GG/NG", "Multigoals"]
    for m in checks:
        sels = groups[m]
        total = sum(settle(F, e["rule"])[0] for e in sels)
        if m == "Winning Margin":  # 'Away by 2' is not offered in the list
            assert total < 1
        elif m == "Multigoals":  # overlapping ranges, just sanity
            continue
        else:
            assert abs(total - 1) < 1e-9, (m, total)


def test_known_probabilities():
    p = {e["id"]: settle(F, e["rule"]) for e in CAT if "rule" in e}
    hw, d, aw = (np.mean(F["hg"] > F["ag"]), np.mean(F["hg"] == F["ag"]), np.mean(F["hg"] < F["ag"]))
    assert abs(p["1x2-home"][0] - hw) < 1e-12
    assert abs(p["double-chance-home-or-draw"][0] - (hw + d)) < 1e-9
    # whole-line refunds
    assert p["over-under-over-2"][1] > 0
    # 1UP >= plain 1X2 home
    assert p["1x2-1up-home"][0] >= hw
    # leads: leading by 2 at some point implies leading by 1
    assert p["any-team-to-lead-by-2-goals-yes"][0] <= p["any-team-to-lead-by-1-goal-yes"][0]
    # timeline consistency: first goal team equals result when 1-0
    one_nil = (F["hg"] == 1) & (F["ag"] == 0)
    assert np.all(F["fg"][one_nil] == 1) and np.all(F["lg"][one_nil] == 1)
    assert np.all(F["hst"] <= F["hs"]) and np.all(F["mlh"] >= (F["hg"] - F["ag"]).clip(0))


def test_price_all_runs():
    out = price_all(F, CAT)
    assert len(out) > 1000
