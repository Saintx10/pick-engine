import numpy as np

from machine.catalog.clean import clean
from machine.catalog.tiers import complexity, tier
from machine.funnel import price
from machine.simulate import MatchExpectation, simulate


def test_cleaning_fixes_the_four_artifacts():
    rows, rep = clean()
    sel = lambda m: [r["selection"] for r in rows if r["market"] == m]
    assert rep["split_rows"] == 4
    assert "1st Half - Handicap" not in sel("1st Half - Handicap")
    assert sel("Excluded Goals - 1st Half") == ["0", "1", "2", "3+"] and "Other" in sel("1st Half - Correct Score")
    assert "Over 1.5" in sel("1st Half - Away Total Bookings")
    assert "Away Team Goal Kicks Over/Under" not in sel("Home Team Goal Kicks Over/Under")
    assert set(sel("Anytime Goalscorer")) == {"No Goal", "Home Player", "Away Player"}  # names stripped
    assert sel("Player Goals") == ["{side} Player {n}+"]                               # one template
    assert all(r["live_only"] for r in rows if r["market"].startswith("Rest"))


def _scores(lh, la):
    """A plain scoreline distribution in the brain's shape: home 0..4+ by away 0..4+ (independent goals)."""
    from scipy.stats import poisson
    def side(lam):
        p = poisson.pmf(np.arange(4), lam)
        return np.append(p, 1 - p.sum())
    return np.outer(side(lh), side(la)).ravel()


def test_tiers():
    assert tier("1X2 - 1UP") == 1 and tier("Corners 1X2") == 2 and tier("Shots Over/Under") == 3
    assert tier("Odd/Even") == 4 and tier("Throw-Ins Over/Under") == 4 and tier("H2H Most Goals") == 4
    assert complexity("Correct Score")[1] > complexity("1X2 & GG/NG")[1] > complexity("1X2")[1]


def test_player_markets_price_from_the_timeline():
    e = MatchExpectation(1.6, 1.0, players={"home": [("Striker", 0.4)], "away": []}, score_probs=_scores(1.6, 1.0))
    F = simulate(e, n=50000, seed=3)
    P = price(F, [{"id": "anytime", "rule": {"win": "(pg >= 1)", "player_slot": "home"}},
                  {"id": "no-goal", "rule": {"win": "(tg == 0)"}}])
    lam = 1.6 * 0.4
    assert abs(P["anytime@Striker"] - (1 - np.exp(-lam))) < 0.01
    assert abs(P["no-goal"] - (F["tg"] == 0).mean()) < 1e-9
