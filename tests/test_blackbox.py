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


def test_r21_backed_by_the_pattern_held_everywhere_then_the_surest():
    from machine.sim import live as SL
    from tests.simfake import sims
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
    assert m["pick"]["id"] == "over-under-over-1-5" and m["pick"]["held"] == 12 and m["pick"]["price"] == round(1 / 0.70, 2)
    assert m["story"] == "H win, two or three goals, one side kept out"
    # 19 Dec 2026: the pick is played at a real bookmaker price of 1.30 or more whenever one qualifies
    q = {"over-under-over-1-5": {"best": 1.22, "book": "Bet365"}, "1x2-home": {"best": 1.72, "book": "DraftKings"}}
    m = SL.decide(bb, by_id, "H", "A", quotes=q, sims=sims(shares, story=2))
    assert m["pick"]["id"] == "1x2-home" and m["pick"]["price"] == 1.72 and m["pick"]["priced_by"] == "DraftKings" and m["pick"]["real"]
    # no real price at all: the Machine's own fair price, marked as not a bookmaker's
    m = SL.decide(bb, by_id, "H", "A", quotes={"over-under-over-1-5": {"best": 1.22, "book": "Bet365"}}, sims=sims(shares, story=2))
    assert m["pick"]["id"] == "1x2-home" and not m["pick"]["real"] and m["pick"]["priced_by"] == "the Machine"
    assert SL.decide({"chances": {"1x2-home": 0.45}}, by_id, "H", "A", sims=sims(shares, story=2))["pick"] is None


def test_the_pick_is_the_clearest_thing_the_match_says_never_a_near_certainty():
    from machine.sim import live as SL
    from tests.simfake import sims
    by_id = {"over-under-over-1-5": {"market": "Over/Under", "selection": "Over 1.5"},
             "over-under-under-4-5": {"market": "Over/Under", "selection": "Under 4.5"},
             "1x2-home": {"market": "1X2", "selection": "Home"}}
    bb = {"chances": {"over-under-over-1-5": 0.74, "over-under-under-4-5": 0.97, "1x2-home": 0.62}}
    shares = {"over-under-over-1-5": 0.95, "over-under-under-4-5": 0.99, "1x2-home": 0.90}
    # under 4.5 is surest and a touch above an ordinary match (0.95): it says almost nothing, the 1.03 trap.
    # over 1.5 sits below an ordinary match. Home is 0.45 normally: that is what this match says.
    nm = {"over-under-over-1-5": 0.76, "over-under-under-4-5": 0.95, "1x2-home": 0.45}
    m = SL.decide(bb, by_id, "H", "A", sims=sims(shares, story=2), normals=nm)
    assert m["pick"]["id"] == "1x2-home" and m["pick"]["voice"] > 0 and m["calls"][0]["id"] == "1x2-home"
    assert SL.clarity(0.97, 0.95) < SL.clarity(0.70, 0.55) / 4
    # nothing raised above normal: the match is silent
    m = SL.decide(bb, by_id, "H", "A", sims=sims(shares, story=2), normals={"over-under-over-1-5": 0.80, "over-under-under-4-5": 0.99, "1x2-home": 0.70})
    assert m["pick"] is None


def test_the_loop_learns_the_echo_blind_and_never_sees_the_market():
    import inspect
    from machine import loop as LP
    days = {}
    for d in range(14):         # the brain says 0.75 where 0.55 is normal; it lands 0.62: it hears matches too loud
        days[f"2026-11-{d + 1:02d}"] = [(0.75, 0.55, int(i % 50 < 31)) for i in range(50)]
    s = LP.live_again(days, write=False)
    assert s["adopted"] and s["echo"] < 0.8 and s["blind"]["loop"] < s["blind"]["said"]
    assert abs(LP.honest(0.75, 0.55, s["lean"], s["echo"]) - 0.62) < 0.03
    assert set(inspect.signature(LP.honest).parameters) == {"said", "normal", "lean", "echo"}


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
