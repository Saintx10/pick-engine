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


def test_thinking_again_keeps_what_people_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(T, "PICKS", tmp_path)
    claim = lambda b, **k: {"bet": b, "say": b, "odds": 1.5, "about": "x", "market": ["1", "", "Home"], "weight": 1, **k}
    row = lambda bet, claims: {"id": "7", "sport": "basketball", "slug": "basketball/nba", "kickoff": "2026-12-31T01:00+01:00", "home": "A", "away": "B", "side_h": "1", "side_a": "2", "pick": bet, "bet": bet, "odds": 1.5, "claims": claims, "result": None, "final": None}
    T.write({"day": "2026-12-31", "picks": [row("old", [claim("old"), claim("both")])]})
    fx = [{"id": "7", "sport": "basketball", "ko": L("2026-12-31 01:00"), "prices": {1: 1}}]
    for name, f in {"fixtures": lambda s, *a: fx if s == "basketball" else [], "shelf": lambda s: [], "put_on_sale": lambda *a: None, "think": lambda *a: [row("new", [claim("both"), claim("new")])], "injured": lambda *a: None}.items():
        monkeypatch.setattr(T, name, f)
    monkeypatch.setattr(T.G, "load", lambda *a, **k: (None, {}))
    assert T.again("2026-12-30") == [("A v B", "old", "new")]
    p = T.read("2026-12-31")["picks"][0]
    assert p["bet"] == "new" and [c["bet"] for c in p["before"]] == ["old"]


def test_a_match_that_was_moved_is_waited_for_or_given_back():
    from brain.tonight import moved
    r = lambda: {"kickoff": "2027-01-02T02:00+01:00", "result": None, "claims": [{"result": None}]}
    a = r(); assert moved(a, "2027-01-02T21:00Z", "pre") and a["kickoff"] == "2027-01-02T22:00+01:00" and a["was_at"] == "2027-01-02T02:00+01:00" and a["result"] is None
    b = r(); assert moved(b, "2027-01-04T21:00Z", "pre") and b["result"] == "void" and b["claims"][0]["result"] == "void" and b["kickoff"] == "2027-01-02T02:00+01:00"
    assert not moved(r(), "2027-01-02T01:00Z", "pre") and not moved(r(), "2027-01-02T21:00Z", "in")
