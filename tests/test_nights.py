"""The other sports' nights: a game is thought about with everything before it known, and rest is counted as in the history."""
import json

import pandas as pd

from brain import tonight as T

L = lambda s: pd.Timestamp(s, tz=T.TZ)


def page(*games):
    side = lambda i, k: {"homeAway": k, "id": i, "team": {"id": i, "displayName": f"Team {i}"}, "score": "0"}
    return json.dumps({"events": [{"id": str(n), "date": ko.tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"), "season": {"type": 2, "year": 2027}, "competitions": [
        {"id": str(n), "date": ko.tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"), "status": {"type": {"state": st, "name": name}}, "competitors": [side(f"{n}1", "home"), side(f"{n}2", "away")]}]} for n, (ko, st, name) in enumerate(games)]}).encode()


def on(monkeypatch, now, *games):
    monkeypatch.setattr(T, "get", lambda url, **k: page(*games))
    return sorted(r["id"] for r in T.fixtures("hockey", L(now), L("2026-12-31 08:00")))


def test_tonight_waits_for_last_night(monkeypatch):
    last, late, tonight = L("2026-12-30 01:00"), L("2026-12-30 04:00"), L("2026-12-31 01:00")
    pre, live, over = ("pre", "STATUS_SCHEDULED"), ("in", "STATUS_IN_PROGRESS"), ("post", "STATUS_FINAL")
    assert on(monkeypatch, "2026-12-30 00:05", (last, *pre), (late, *pre), (tonight, *pre)) == ["0", "1"]
    assert on(monkeypatch, "2026-12-30 05:00", (last, *over), (late, *live), (tonight, *pre)) == []
    assert on(monkeypatch, "2026-12-30 07:30", (last, *over), (late, *over), (tonight, *pre)) == ["2"]
    assert on(monkeypatch, "2026-12-30 08:30", (last, *over), (late, "pre", "STATUS_POSTPONED"), (tonight, *pre)) == ["2"]      # called off: nothing to wait for
    assert on(monkeypatch, "2026-12-30 08:30", (last, *over), (late, *pre), (tonight, *pre)) == ["2"]                            # a page that never woke up doesn't hold the day


def test_a_night_is_one_day():
    assert T.night(L("2026-12-31 01:00")) == T.night(L("2026-12-30 20:00")) == T.night(L("2026-12-31 04:30")) == pd.Timestamp("2026-12-30")
    assert (T.night(L("2026-12-31 01:00")) - T.night(L("2026-12-30 04:30"))).days == 1                                            # played last night
