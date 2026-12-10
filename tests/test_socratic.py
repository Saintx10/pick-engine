from machine.blackbox import live2 as L2


def test_questioned_held_and_broke():
    bb = {"chances": {"m": 0.70},
          "asked": {"no_meetings": {"m": 0.68}, "no_file": {"m": 0.45}, "last5": {"m": 0.66}}}
    q = L2.questioned(bb, "m")
    assert [x["held"] for x in q] == [True, False, True]
    assert q[1]["fell"] == 0.25


def test_questioned_collapse_even_above_half():
    bb = {"chances": {"m": 0.80}, "asked": {"no_meetings": {"m": 0.55}}}
    assert L2.questioned(bb, "m")[0]["held"] is False


def test_questioned_without_asking_is_empty():
    assert L2.questioned({"chances": {"m": 0.7}}, "m") == []


def test_collapse_vetoes_the_call():
    by_id = {"a": {"market": "Total Goals", "selection": "Over 2.5"}, "b": {"market": "Total Goals", "selection": "Under 3.5"}}
    bb = {"chances": {"a": 0.62, "b": 0.60}, "asked": {"no_file": {"a": 0.40, "b": 0.58}}}
    num, top = L2.decide(bb, {}, by_id, {"a": 0.40, "b": 0.50}, bar=0.0)
    assert [c["id"] for c in top] == ["b"]


def test_r18_a_refund_market_is_judged_on_its_chance_to_win():
    # Draw No Bet Away at 62% "if not refunded", with a 30% chance of a draw, wins only 43%: never "more likely than not"
    by_id = {"dnb": {"market": "Draw No Bet", "selection": "Away"}, "ou": {"market": "Total Goals", "selection": "Over 1.5"}}
    bb = {"chances": {"dnb": 0.62, "ou": 0.56}, "refund": {"dnb": 0.30}, "asked": {}}
    num, top = L2.decide(bb, {}, by_id, {"dnb": 0.40, "ou": 0.50}, bar=0.0)
    assert [c["id"] for c in top] == ["ou"]
    assert abs(L2.win_chance(bb, "dnb") - 0.434) < 1e-3
