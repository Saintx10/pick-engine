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


def test_r21_backed_by_the_pattern_held_everywhere_then_the_surest(monkeypatch):
    from machine.sim import live as SL
    from tests.simfake import sims
    monkeypatch.setattr(SL, "BOOKMAKERS_ONLY", False)      # R21's own logic, before R22 asked for real prices
    ids = ["over-under-over-1-5", "over-under-under-3-5", "1x2-home", "gg-ng-yes"]
    by_id = {"over-under-over-1-5": {"market": "Over/Under", "selection": "Over 1.5"},
             "over-under-under-3-5": {"market": "Over/Under", "selection": "Under 3.5"},
             "1x2-home": {"market": "1X2", "selection": "Home"}, "gg-ng-yes": {"market": "Both Teams Score", "selection": "Yes"}}
    bb = {"chances": {"over-under-over-1-5": 0.70, "over-under-under-3-5": 0.74, "1x2-home": 0.60, "gg-ng-yes": 0.66}}
    # under 3.5 is the surest but breaks in one scenario; BTTS is not backed by the pattern; home is backed and holds
    shares = {"over-under-over-1-5": 0.95, "over-under-under-3-5": [0.95] * 11 + [0.40], "1x2-home": 0.90,
              "gg-ng-yes": 0.70}
    m = SL.decide(bb, by_id, "H", "A", sims=sims(shares, story=2))
    assert [c["id"] for c in m["calls"]] == ["over-under-over-1-5", "1x2-home"]
    assert m["pick"]["id"] == "over-under-over-1-5" and m["pick"]["held"] == 12 and m["pick"]["price"] == round(0.95 / 0.70, 2)
    assert m["story"] == "H win, two or three goals, one side kept out"
    # the bookmakers' price is a gate only: under 1.30 and it can't be published
    m = SL.decide(bb, by_id, "H", "A", quotes={"over-under-over-1-5": {"median": 1.22}}, sims=sims(shares, story=2))
    assert m["pick"]["id"] == "1x2-home" and m["pick"]["priced_by"] == "the Machine"
    assert SL.decide({"chances": {"1x2-home": 0.45}}, by_id, "H", "A", sims=sims(shares, story=2))["pick"] is None


def _r22_case():
    from tests.simfake import sims
    by_id = {"over-under-over-1-5": {"market": "Over/Under", "selection": "Over 1.5"},
             "1x2-home": {"market": "1X2", "selection": "Home"}, "1x2-away": {"market": "1X2", "selection": "Away"}}
    bb = {"chances": {"over-under-over-1-5": 0.70, "1x2-home": 0.60, "1x2-away": 0.10}}
    shares = {"over-under-over-1-5": 0.95, "1x2-home": 0.90, "1x2-away": 0.05}
    return bb, by_id, lambda: sims(shares, story=2)


def test_r22_no_bookmakers_price_no_call():
    from machine.sim import live as SL
    bb, by_id, S = _r22_case()
    m = SL.decide(bb, by_id, "H", "A", sims=S())
    assert m["pick"] is None and m["calls"] == []          # the Machine's own price is never enough
    # a real price for one selection: only that one can be called, and it says who priced it
    m = SL.decide(bb, by_id, "H", "A", quotes={"1x2-home": {"median": 1.85, "books": 14}}, sims=S())
    assert [c["id"] for c in m["calls"]] == ["1x2-home"]
    c = m["pick"]
    assert c["priced_by"] == "bookmakers" and c["price"] == 1.85 and c["books"] == 14
    assert c["edge"] == round(0.60 * 1.85 - 1, 4)


def test_r22_a_real_price_needs_an_edge_and_the_floor():
    from machine.sim import live as SL
    bb, by_id, S = _r22_case()
    # 0.60 x 1.70 = 1.02: a real price, but under the minimum edge
    assert SL.decide(bb, by_id, "H", "A", quotes={"1x2-home": {"median": 1.70}}, sims=S())["pick"] is None
    # 0.70 x 1.25: an edge, but under the 1.30 floor
    assert SL.decide(bb, by_id, "H", "A", quotes={"over-under-over-1-5": {"median": 1.25}}, sims=S())["pick"] is None
    # both priced with an edge: the surest wins
    m = SL.decide(bb, by_id, "H", "A", quotes={"1x2-home": {"median": 1.80}, "over-under-over-1-5": {"median": 1.50}},
                  sims=S())
    assert [c["id"] for c in m["calls"]] == ["over-under-over-1-5", "1x2-home"]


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
