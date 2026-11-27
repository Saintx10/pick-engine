import json

import numpy as np
import pandas as pd

from machine import grade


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
