import numpy as np

from machine.future import one_future
from machine.simulate import MatchExpectation, simulate


def _probs():
    S = np.zeros(25)
    S[1 * 5 + 0] = 0.5   # 1-0
    S[1 * 5 + 1] = 0.3   # 1-1
    S[2 * 5 + 1] = 0.2   # 2-1
    return S


def test_learned_scoreline_distribution_is_what_the_futures_follow():
    e = MatchExpectation(1.2, 0.5, score_probs=_probs(), tail={4: 0.7, 5: 0.3})
    F = simulate(e, n=40000, seed=1)
    share = np.mean((F["hg"] == 1) & (F["ag"] == 0))
    assert abs(share - 0.5) < 0.01
    assert set(np.unique(F["tg"])) <= {1, 2, 3}


def test_one_future_names_one_scorer_per_goal_or_none():
    players = {"home": [("Striker", 0.6), ("Winger", 0.2)], "away": [("Nine", 0.5)]}
    e = MatchExpectation(1.2, 0.5, score_probs=_probs(), players=players)
    F = simulate(e, n=40000, seed=2)
    fut = one_future(F, [], 0.0, None, None, {"home": True, "away": True}, doubt_scores=[_probs()],
                     chance={"Striker": 0.5, "Winger": 0.15, "Nine": 0.35}, name_p=0.30)
    assert fut["score"] == "1-0"
    h, a = (int(x) for x in fut["score"].split("-"))
    assert len(fut["scorers"]["home"]) + fut["unnamed"]["home"] == h
    assert len(fut["scorers"]["away"]) + fut["unnamed"]["away"] == a
    assert "Winger" not in fut["scorers"]["home"]      # the model is not serious about him


def test_number_and_the_one_from_sure_calls():
    """Any studied match; never the Machine's pick or a call that falls with it; Finch's match is his alone."""
    from machine import finch
    fx = []
    for i in range(8):
        c = {"id": f"m{i}", "market": "Over/Under", "selection": "Over 1.5", "p_base": 0.75, "p_worst": 0.45 + 0.03 * i,
             "bar": 0.6, "room": 0.04, "odds_seen": 1.35, "priced": True, "min_odds": 1.35, "knows": True,
             "reliability": 0.9, "above_normal": 0.30 - 0.03 * i}       # the less sure, the more it knows
        fx.append({"fixture_id": i, "kickoff": "2030-01-01T20:00:00+01:00", "competition": "X", "home": f"H{i}",
                   "away": f"A{i}", "pick": None, "options": [c]})
    two = {"id": "two", "market": "1X2", "selection": "Draw", "p_worst": 0.5, "min_odds": 2.0, "knows": True,
           "reliability": 0.9, "priced": True, "odds_seen": 2.0, "above_normal": 0.2, "p_base": 0.55}
    weak = {**two, "id": "weak", "p_worst": 0.55, "above_normal": 0.1, "p_base": 0.62}   # more likely to win, knows less
    fx[7]["options"].append(two)
    fx[6]["options"].append(weak)
    doc = {"date": "2030-01-01", "generated_at": "x", "fixtures": fx}
    one = finch.the_one(doc)["one"]
    assert (one["fixture_id"], one["id"]) == (6, "weak")             # R19: in Admin's band, the most likely to win
    doc["the_one"] = one
    n = finch.number(doc)
    ids = [l["fixture_id"] for l in n["legs"]]
    # more likely than not (matches 2..), furthest above normal first, never Finch's match, at most six
    assert sorted(ids) == [2, 3, 4, 5, 7] and 6 not in ids      # never the One's match


def test_finch_and_number_never_ride_on_the_machines_pick():
    from machine import finch
    pick = {"id": "p", "market": "Match Winner", "selection": "Home", "p_worst": 0.9, "knows": True, "reliability": 0.9,
            "is_pick": True, "odds_seen": 1.2, "priced": True}
    rides = {"id": "dnb", "market": "Draw No Bet", "selection": "Home", "p_worst": 0.92, "knows": True,
             "reliability": 0.9, "p_if_pick_loses": 0.2, "odds_seen": 1.1, "priced": True}
    free = {"id": "cards", "market": "Cards Over/Under", "selection": "Over 4.5", "p_worst": 0.5, "knows": True,
            "reliability": 0.9, "p_if_pick_loses": 0.48, "odds_seen": 2.0, "priced": True, "min_odds": 2.0}
    rides_two = {**free, "id": "rides2", "p_worst": 0.52, "p_if_pick_loses": 0.2}
    r = {"fixture_id": 1, "kickoff": "2030-01-01T20:00:00+01:00", "competition": "X", "home": "H", "away": "A",
         "pick": pick, "options": [pick, rides, free]}
    r["options"].append(rides_two)
    assert not finch.free_of_pick(r, pick, 0.7) and not finch.free_of_pick(r, rides, 0.7)
    assert finch.free_of_pick(r, free, hold=0.9) and not finch.free_of_pick(r, rides_two, hold=0.9)
    one = finch.the_one({"date": "2030-01-01", "generated_at": "x", "fixtures": [r]})["one"]
    assert one["id"] == "cards"


def test_independence_reads_the_futures_where_the_pick_loses():
    import numpy as np
    from machine import finch
    win = np.zeros(10000, bool); win[:6000] = True             # the Machine's pick wins in 60%
    same = win.copy()                                           # a call that wins exactly when it does
    other = np.zeros(10000, bool); other[6000:] = True          # wins exactly where the pick loses
    # player calls ("@"): judged on this match's futures alone
    sim = {"pick": {"id": "p@x"}, "survivors": [{"id": "p@x", "p_worst": 0.6}, {"id": "s@x", "p_worst": 0.6},
                                                {"id": "o@x", "p_worst": 0.4}],
           "_masks": {"p@x": np.packbits(win), "s@x": np.packbits(same), "o@x": np.packbits(other)}}
    finch.independence(sim)
    s, o = sim["survivors"][1], sim["survivors"][2]
    assert sim["survivors"][0]["is_pick"] and s["p_if_pick_loses"] == 0.0 and o["p_if_pick_loses"] == 1.0


def test_history_says_draw_no_bet_falls_with_the_win_and_corners_do_not():
    import pytest
    from machine import finch
    r = finch._history_pair("1x2-home", "draw-no-bet-home")
    if r is None:
        pytest.skip("no match history here")
    assert r == 0.0
    assert 0.9 < finch._history_pair("1x2-home", "home-team-total-corners-over-4-5") < 1.1


def test_a_pick_is_never_chosen_because_its_price_is_short_and_silent_matches_get_a_lean():
    from machine import finch
    low = {"id": "a", "market": "Double Chance", "selection": "Home/Draw", "min_odds": 1.12, "strength": 0.5, "room": 0.1,
           "p_base": 0.9, "above_normal": 0.2}
    safe = {"id": "s", "market": "Over/Under", "selection": "Over 1.5", "min_odds": 1.32, "strength": 0.15, "room": 0.01,
            "p_base": 0.72, "above_normal": 0.15}
    two = {"id": "b", "market": "1X2", "selection": "Away", "min_odds": 1.95, "strength": 0.25, "room": 0.11,
           "p_base": 0.52, "above_normal": 0.25}
    assert finch.DOCTRINE.min_odds == 1.30                   # Admin, 7 Dec: every call at 1.30 or more
    assert [c["id"] for c in finch.prefer([low, safe, two])] == ["b", "s"]   # under 1.30 never; 1.95 knows more
    sims = [{"survivors": finch.prefer([low, safe, two])}, {"survivors": [low]}]
    finch.diversify(sims)
    assert sims[0]["pick"]["id"] == "b"                      # the 1.95 call that knows more beats the "safer" 1.32
    assert sims[1]["pick"] is None                           # a 1.12 alone is no call
    assert finch.prefer([{**two, "p_base": 0.32}]) == []     # never a long shot: more likely to land than not
    ok = {**two, "min_odds": 1.55}
    assert finch.lean({"survivors": [], "rows": {"x": {**ok, "id": "x", "above_normal": 0.05}}})["lean_kind"] == "below its bar"
    assert finch.lean({"survivors": [], "rows": {"y": {**ok, "id": "y@Some Player"}}}) is None   # never a goalscorer


def test_late_kickoffs_carry_over_and_are_never_decided_twice(tmp_path, monkeypatch):
    import json
    from machine import finch
    monkeypatch.setattr(finch, "PICKS", tmp_path)
    pick = {"id": "1x2-home", "market": "1X2", "selection": "Home", "min_odds": 1.5, "p_base": 0.6, "normal": 0.45}
    rec = lambda fid, ko, cls="RELEVANT": {"fixture_id": fid, "kickoff": ko, "competition": "Brasileirao", "league_id": 71,
                                           "home": "A", "away": "B", "classification": cls, "pick": pick if cls == "RELEVANT" else None,
                                           "options": [pick], "prediction": {"score": "1-0"}}
    (tmp_path / "2026-12-02.json").write_text(json.dumps({"date": "2026-12-02", "fixtures": [
        rec(1, "2026-12-02T15:00:00+01:00"),            # long finished by the next board
        rec(2, "2026-12-03T01:30:00+01:00"),            # after midnight: carried
        rec(3, "2026-12-02T22:30:00+01:00"),            # late evening, may still be playing: carried
        rec(4, "2026-12-03T02:00:00+01:00", "IRRELEVANT")]}))
    c = finch.carried("2026-12-03")
    assert sorted(x["fixture_id"] for x in c) == [2, 3] and all(x["product"] == "Machine" for x in c)
    assert finch.yesterdays_matches("2026-12-03") == {1, 2, 3, 4}
