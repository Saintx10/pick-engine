import json

import numpy as np
import pandas as pd

from machine import grade, learn


def fx():
    return {"fixture": {"id": 1, "status": {"short": "FT"}},
            "teams": {"home": {"id": 10}, "away": {"id": 20}},
            "goals": {"home": 2, "away": 1}, "score": {"halftime": {"home": 0, "away": 1}},
            "events": [
                {"time": {"elapsed": 30}, "team": {"id": 20}, "type": "Goal", "detail": "Normal Goal"},
                {"time": {"elapsed": 40}, "team": {"id": 10}, "type": "Card", "detail": "Yellow Card"},
                {"time": {"elapsed": 60}, "team": {"id": 10}, "type": "Goal", "detail": "Normal Goal"},
                {"time": {"elapsed": 75}, "team": {"id": 20}, "type": "Goal", "detail": "Missed Penalty"},
                {"time": {"elapsed": 88}, "team": {"id": 10}, "type": "Goal", "detail": "Penalty"},
                {"time": {"elapsed": 90}, "team": {"id": 20}, "type": "Card", "detail": "Red Card"}],
            "statistics": [{"team": {"id": 10}, "statistics": [{"type": "Corner Kicks", "value": 7}]},
                           {"team": {"id": 20}, "statistics": [{"type": "Corner Kicks", "value": 3}]}]}


def test_actual_features_and_rules():
    F = grade.actual_features(fx())
    cat = grade.CATALOG
    g = lambda i: grade.grade_rule(F, cat[i]["rule"])
    assert g("1x2-home") == "win" and g("halftime-fulltime-away-home") == "win"
    assert g("home-team-to-win-from-behind-yes") == "win"
    assert g("next-goal-away") == "win" and g("last-goal-home") == "win"
    assert g("corners-over-under-over-9-5") == "win"
    assert g("bookings-over-under-over-2-5") == "win"      # 1 yellow + red(2) = 3
    assert g("sending-off-yes") == "win"
    assert g("over-under-over-3") == "push"
    assert g("1st-half-total-corners-over-4-5") is None   # half corners unknown


def test_learn_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(learn, "STATE", tmp_path / "state")
    monkeypatch.setattr(learn, "JOURNAL", tmp_path)
    rng = np.random.default_rng(0)
    rows = []
    for i in range(60):
        p = 0.5
        rows.append({"date": f"2026-11-{1 + i % 28:02d}", "fixture_id": i, "match": "A v B", "kind": "pick",
                     "brain": "champion", "selection_id": "1x2-home", "market": "1X2", "selection": "Home",
                     "licence": "licensed", "p": p, "p_market": 0.47, "edge": 0.06, "research_score": 72,
                     "min_odds": 2.1, "drivers": json.dumps([["performance", 0.7], ["squad", 0.3]]),
                     "result": "lose" if i > 35 else ("win" if rng.random() < 0.5 else "lose")})
    pd.DataFrame(rows).to_csv(tmp_path / "ledger.csv", index=False)
    learn.learn()                                       # a normal day: record only
    assert not (tmp_path / "state" / "brain.json").exists()  # no moods, no changes
    monkeypatch.setattr(learn, "DREAM", True)
    learn.learn()                                       # the weekly dream
    brain = json.loads((tmp_path / "state" / "brain.json").read_text())
    assert brain["gates"]["min_edge"] == learn.GATES["min_edge"]   # a losing run is no grudge
    assert (tmp_path / "state" / "challenger.json").exists()
    assert brain["focus"] == {}                                      # equal value
