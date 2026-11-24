import numpy as np

from machine import statlines, timeline
from machine.decide import eligible
from machine.simulate import MatchExpectation


def _quotes(mean):
    from scipy.stats import nbinom
    q = {}
    for line in range(6, 14):
        k = 30.0
        p_over = 1 - nbinom.cdf(line, k, k / (k + mean))
        q[f"corners-over-under-over-{line}-5"] = {"median": 1 / p_over / 1.05, "best": 1, "books": 4}
        q[f"corners-over-under-under-{line}-5"] = {"median": 1 / (1 - p_over) / 1.05, "best": 1, "books": 4}
    return q


def test_corners_anchor_moves_toward_bookmaker_line():
    e = MatchExpectation(1.5, 1.1)
    hi, rep_hi = statlines.anchor_stats(e, _quotes(12.0))
    lo, rep_lo = statlines.anchor_stats(e, _quotes(8.0))
    assert rep_hi["corners"]["anchored"] and rep_lo["corners"]["anchored"]
    assert rep_hi["corners"]["mean"] > 11 and rep_lo["corners"]["mean"] < 9


def test_actual_features_from_timeline():
    m = {"goals": [(10, 1, 1), (45, 1, 2), (60, 2, 2), (80, 2, 2)], "cards": [(30, 1, 1, False), (70, 2, 2, True)],
         "stats": {"home": {"wonCorners": 5}, "away": {"wonCorners": 3}}}
    F = timeline.actual(m)
    assert F["fg"][0] == 1 and F["lg"][0] == 2 and F["mlh"][0] == 1 and F["mla"][0] == 2
    assert F["runa"][0] == 3 and F["trh"][0] and F["tra"][0]
    assert F["hbk1"][0] == 1 and F["abk"][0] == 2 and F["tc"][0] == 8 and F["fb"][0] == 1


def test_eligibility_needs_evidence():
    d = {"stat_anchor": {}, "league_code": "E0"}
    corners = {"id": "x", "licence": "probation"}
    assert not eligible(corners, {"tc"}, d)
    d["stat_anchor"] = {"corners": {"anchored": True}}
    assert eligible(corners, {"tc"}, d)
    assert eligible({"id": "g", "licence": "licensed"}, {"hg", "ag"}, d)
    assert not eligible({"id": "s", "licence": "probation"}, {"ts"}, d)
