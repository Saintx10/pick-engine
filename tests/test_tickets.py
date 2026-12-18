import math
from datetime import datetime, timedelta, timezone

from machine import tickets as T


def _opts(fid, odds_chances):
    return [{"fixture_id": fid, "id": f"o{fid}-{i}", "home": "A", "away": "B", "kickoff": "2026-12-11T20:00:00+01:00",
             "market": "M", "selection": "S", "odds": o, "chance": c} for i, (o, c) in enumerate(odds_chances)]


def test_search_respects_window_and_one_leg_per_match():
    by = {k: _opts(k, [(1.3, 0.72), (1.8, 0.53), (2.5, 0.38)]) for k in range(6)}
    ls = T.search(by, 6.0, 10.0, 10)
    tot = math.prod(l["odds"] for l in ls)
    assert 6.0 <= tot <= 10.0
    assert len({l["fixture_id"] for l in ls}) == len(ls)


def test_search_takes_the_likeliest_combination():
    # one match has a leg far likelier than its price says: it must be on the ticket
    by = {k: _opts(k, [(1.5, 0.62)]) for k in range(5)}
    by[9] = _opts(9, [(1.55, 0.80)])
    ls = T.search(by, 1.5, 2.2, 3)
    assert [l["fixture_id"] for l in ls] == [9]


def test_search_none_when_impossible():
    assert T.search({1: _opts(1, [(1.3, 0.7)])}, 6.0, 10.0, 10) is None


def test_settle():
    t = {"legs": [{"fixture_id": 1, "id": "a", "odds": 1.5}, {"fixture_id": 2, "id": "b", "odds": 2.0}], "result": None}
    doc = {"fixtures": [{"fixture_id": 1, "options": [{"id": "a", "result": "win"}]},
                        {"fixture_id": 2, "options": [{"id": "b", "result": "push"}]}]}
    T._settle(t, doc)
    assert t["result"] == "win" and t["settled_odds"] == 1.5
    t2 = {"legs": [{"fixture_id": 1, "id": "a", "odds": 1.5}], "result": None}
    T._settle(t2, {"fixtures": [{"fixture_id": 1, "options": [{"id": "a", "result": "lose"}]}]})
    assert t2["result"] == "lose"


def test_legs_no_floor_and_started(monkeypatch):
    monkeypatch.setattr(T.SG, "chance", lambda p, m=None, n=None: p)
    monkeypatch.setattr("machine.finch.live_rule", lambda r, c: None)
    now = datetime(2026, 12, 11, 12, tzinfo=timezone(timedelta(hours=1)))
    doc = {"fixtures": [
        {"fixture_id": 1, "home": "A", "away": "B", "kickoff": "2026-12-11T20:00:00+01:00",
         "options": [{"id": "x", "market": "M", "selection": "S", "p_said": 0.9},      # 1.06: a leg too, no floor
                     {"id": "y", "market": "M", "selection": "S", "p_said": 0.6, "p_worst": 0.5}]},
        {"fixture_id": 2, "home": "C", "away": "D", "kickoff": "2026-12-11T11:00:00+01:00",   # already started
         "options": [{"id": "z", "market": "M", "selection": "S", "p_said": 0.6}]}]}
    out = T.legs(doc, now)
    assert list(out) == [1] and sorted(o["id"] for o in out[1]) == ["x", "y"]
    y = next(o for o in out[1] if o["id"] == "y")
    assert y["chance"] == 0.5 and y["odds"] == round(0.95 / 0.6, 2)


def test_no_more_than_two_legs_of_one_kind():
    """11 Dec 2026: a ticket mixes kinds; corners alone may fill at most two legs."""
    by = {i: [{"fixture_id": i, "id": f"c{i}", "market": "Corners - Over/Under", "odds": 1.6, "chance": 0.9,
               "kickoff": "2026-12-12T20:00:00+01:00"},
              {"fixture_id": i, "id": f"g{i}", "market": "Over/Under", "odds": 1.6, "chance": 0.6,
               "kickoff": "2026-12-12T20:00:00+01:00"}] for i in range(6)}
    ls = T.search(by, 6, 10, 10)
    assert ls and sum(1 for o in ls if T.kind(o["market"]) == "corners") <= 2


def test_the_one_is_one_pick_when_one_fits():
    """11 Dec 2026 (Michael): THE ONE is a single pick at 1.50 or more when one fits."""
    by = {i: [{"fixture_id": i, "id": f"a{i}", "market": "Over/Under", "odds": 1.25, "chance": 0.95,
               "kickoff": "2026-12-12T20:00:00+01:00"}] for i in range(3)}
    by[9] = [{"fixture_id": 9, "id": "single", "market": "Draw No Bet", "odds": 1.55, "chance": 0.6,
              "kickoff": "2026-12-12T20:00:00+01:00"}]
    t = T.TICKETS["anchor"]
    ls = T.search(by, t["low"], t["high"], t["prefer_legs"])
    assert [o["id"] for o in ls] == ["single"] and T.TICKETS["anchor"]["name"] == "THE ONE"
