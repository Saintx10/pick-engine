"""The published score and the lines beside it are one read (17 Dec 2026): the brain's score always sides with
its own futures on the result, and on goals and both-teams-score unless the two can't both hold, when only the
line nearer a coin flip gives way. A score-settled pick still comes first."""
import json

import numpy as np

from machine import future as FU
from machine.finch import ROOT

CAT = {e["id"]: e for e in json.loads((ROOT / "machine/catalog/markets.json").read_text()) if "rule" in e}


def _futures(lh, la, seed, n=20000):
    rng = np.random.default_rng(seed)
    hg, ag = rng.poisson(lh, n), rng.poisson(la, n)
    return {"hg": hg, "ag": ag, "tg": hg + ag}


def test_score_sides_with_its_futures():
    rng = np.random.default_rng(5)
    for i in range(150):
        F = _futures(rng.uniform(0.3, 3.2), rng.uniform(0.3, 2.8), i)
        h, a = map(int, FU.one_future(F, [], 0.0)["score"].split("-"))
        r = FU.reads(F)
        assert np.sign(h - a) == [1, 0, -1][int(np.argmax(r["o"]))]
        goals_ok, btts_ok = (h + a >= 3) == (r["over"] >= 0.5), (h > 0 and a > 0) == (r["btts"] >= 0.5)
        if not (goals_ok and btts_ok):          # only ever one line gives way, and only the weaker one
            assert goals_ok != btts_ok
            weak_btts = abs(r["btts"] - 0.5) <= abs(r["over"] - 0.5)
            assert (not btts_ok) == weak_btts


def test_reads_are_shares():
    r = FU.reads(_futures(1.4, 1.1, 1))
    assert abs(sum(r["o"]) - 1) < 0.01 and 0 < r["over"] < 1 and 0 < r["btts"] < 1


def test_score_settled_pick_keeps_priority():
    F = _futures(1.0, 0.8, 3)                  # a low-scoring match: its own score is under 2.5
    assert sum(map(int, FU.one_future(F, [], 0.0)["score"].split("-"))) < 3
    pid = "over-under-over-2-5"
    h, a = map(int, FU.one_future(F, [], 0.0, {"id": pid}, CAT[pid]["rule"])["score"].split("-"))
    assert h + a >= 3                          # with an Over 2.5 pick, the score agrees with the pick


def test_the_score_comes_from_the_pick_brain_and_agrees_with_the_pick():
    import json
    import numpy as np
    from scipy.stats import poisson
    from machine.future import grid_score, grid_reads
    cat = {e["id"]: e for e in json.load(open("machine/catalog/markets.json")) if "rule" in e}
    g = np.outer(poisson.pmf(range(8), 0.8), poisson.pmf(range(8), 2.0))
    v = grid_score(g, {"id": "1x2-away"}, cat["1x2-away"]["rule"])
    assert v // 100 < v % 100                            # an away pick never gets a home or drawn score
    v = grid_score(g, {"id": "over-under-under-2-5"}, cat["over-under-under-2-5"]["rule"])
    assert v // 100 + v % 100 <= 2
    r = grid_reads(g)
    assert abs(sum(r["o"]) - 1) < 0.01 and r["o"][2] > r["o"][0]
