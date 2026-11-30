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
    from machine import finch
    fx = []
    for i in range(8):
        c = {"id": f"m{i}", "market": "Over/Under", "selection": "Over 1.5", "p_base": 0.75, "p_worst": 0.66 + 0.01 * i,
             "bar": 0.6, "room": 0.04, "odds_seen": 1.35, "priced": True, "min_odds": 1.35, "knows": True,
             "reliability": 0.9}
        fx.append({"fixture_id": i, "kickoff": "2030-01-01T20:00:00+01:00", "competition": "X", "home": f"H{i}",
                   "away": f"A{i}", "pick": c, "options": [c]})
    doc = {"date": "2030-01-01", "generated_at": "x", "fixtures": fx}
    n = finch.number(doc)
    assert all(l["fixture_id"] >= 4 for l in n["legs"]) and 2 <= len(n["legs"]) <= 6   # only the 70%+ calls
    one = finch.the_one(doc)["one"]
    assert one["fixture_id"] == 7                                                       # the strongest of the day
