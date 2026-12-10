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


def test_brain_v2_relevant_by_the_bar_then_the_call_most_likely_to_win():
    from machine.blackbox import live2 as L2
    by_id = {k: {"market": "M", "selection": k} for k in ("a", "b", "c", "d", "e")}
    # b: 72% where an ordinary match gives 66% (+0.06, priced 1.32: "safe"); c: 55% where normal is 30%
    # (+0.25, priced 1.73); a: priced under 1.30; d: less likely than not; e: no ordinary match to compare
    bb = {"chances": {"a": 0.95, "b": 0.72, "c": 0.55, "d": 0.40, "e": 0.60}}
    normal = {"a": 0.80, "b": 0.66, "c": 0.30, "d": 0.10}
    pick, top = L2.decide(bb, {}, by_id, normal, bar=0.14)
    # R20 (Admin, 10 Dec): relevant because c clears the bar; the call is the one most likely to win (b)
    assert pick["id"] == "b" and [c["id"] for c in top] == ["b", "c"]
    assert pick["price"] == round(0.95 / 0.72, 2) and not pick["booked"]
    assert L2.decide({"chances": {"b": 0.72}}, {}, by_id, normal, bar=0.14)[0] is None   # nothing far enough above normal


def test_club_names_the_feed_spells_differently(monkeypatch):
    monkeypatch.setattr(BB, "_NAMES", {"Leeds": "E0", "West Brom": "E1", "Chester": "E5", "Man United": "E0"})
    assert BB.name_in_history("Leeds United", "E0") == "Leeds"
    assert BB.name_in_history("West Bromwich Albion", "E1") == "West Brom"
    assert BB.name_in_history("Manchester United", "E0") == "Man United"     # by its alias, never "Chester"
    assert BB.name_in_history("Manchester City", "E0") is None             # not in this list: no guess


def test_or_calls_are_one_line_and_booking_points_are_gone():
    from machine.labels import allowed, label
    assert label("Home Team Or Over X.5", "Yes (2.5)", "Chelsea", "Arsenal") == "Chelsea or Over 2.5 Goals"
    assert label("Draw Or GG/NG", "Yes (GG)", "Chelsea", "Arsenal") == "Draw or Both Teams to Score"
    assert label("Corners - Over/Under", "Over 9.5", "Chelsea", "Arsenal") is None        # every other call keeps its original name
    assert label("Double Chance", "Home or Draw", "Chelsea", "Arsenal") is None
    assert allowed("Home Team Or Over X.5", "Yes (2.5)") and not allowed("Home Team Or Over X.5", "No (2.5)")
    assert allowed("Draw Or Over X.5", "Yes (2.5)") and allowed("Away Team Or Over X.5", "Yes (2.5)")
    assert not allowed("Home Team Or Over X.5", "Yes (1.5)") and not allowed("Home Team Or Over X.5", "Yes (3.5)")
    assert allowed("Home Team Or Under X.5", "Yes (2.5)") and allowed("Draw Or Under X.5", "Yes (2.5)")
    assert not allowed("Away Team Or Under X.5", "Yes (0.5)") and not allowed("Draw Or Under X.5", "Yes (1.5)")
    assert not allowed("Total Booking Points", "Over 15.5") and not allowed("Booking Points 1X2", "Home")
    assert allowed("Bookings - Over/Under", "Over 3.5") and allowed("Double Chance", "Home or Draw")
