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


A, B = "over-under-over-1-5", "over-under-under-3-5"
BY_ID = {A: {"market": "Over/Under", "selection": "Over 1.5"}, B: {"market": "Over/Under", "selection": "Under 3.5"}}


def test_collapse_vetoes_the_call():
    from machine.sim import live as SL
    from tests.simfake import sims
    bb = {"chances": {A: 0.62, B: 0.60}, "asked": {"no_file": {A: 0.40, B: 0.58}}}
    q = {A: {"median": 1.90}, B: {"median": 1.90}}               # both really priced, both with an edge
    m = SL.decide(bb, BY_ID, "H", "A", quotes=q, sims=sims({A: 0.9, B: 0.9}))
    assert [c["id"] for c in m["calls"]] == [B]


def test_r18_a_refund_market_is_judged_on_its_chance_to_win():
    # Draw No Bet Away at 62% "if not refunded", with a 30% chance of a draw, wins only 43%: never "more likely than not"
    from machine.sim import live as SL
    from tests.simfake import sims
    by_id = {"draw-no-bet-away": {"market": "Draw No Bet", "selection": "Away"}, A: BY_ID[A]}
    bb = {"chances": {"draw-no-bet-away": 0.62, A: 0.56}, "refund": {"draw-no-bet-away": 0.30}, "asked": {}}
    q = {"draw-no-bet-away": {"median": 2.60}, A: {"median": 2.00}}   # 0.43 x 2.60 = 1.13, yet under half: never
    m = SL.decide(bb, by_id, "H", "A", quotes=q, sims=sims({"draw-no-bet-away": 0.9, A: 0.9}))
    assert [c["id"] for c in m["calls"]] == [A]
    assert abs(L2.win_chance(bb, "draw-no-bet-away") - 0.434) < 1e-3
