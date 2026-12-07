import json

from machine import absences as AB
from machine import players as PL


def _row(team, pid, name, pos, starter, goals=0, sot=0):
    return {"team": team, "id": pid, "name": name, "pos": pos, "minutes": 90 if starter else 20, "starter": starter,
            "goals": goals, "shots": sot, "sot": sot, "pen_scored": 0, "pen_missed": 0}


def test_both_clubs_players_are_kept_and_only_key_absences_warn(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path)
    for k in range(4):
        home = [_row(1, "s", "Ace Striker", "F", True, goals=1, sot=3), _row(1, "k", "Kip Keeper", "G", True),
                _row(1, "b", "Ben Bench", "M", False)] + [_row(1, f"r{i}", f"Reg Player{i}", "D", True) for i in range(4)]
        away = [_row(2, "x", "Away Man", "F", True)]
        PL.remember_rows(f"m{k}", f"2026-11-0{k + 1}", home)          # the home club's players first...
        PL.remember_rows(f"m{k}", f"2026-11-0{k + 1}", away)          # ...then the away club's: both kept
    assert PL.team_matches(2) and PL.team_matches(2)[0][0]["name"] == "Away Man"
    d = {"home": {"name": "Home FC", "id": 1}, "away": {"name": "Away FC", "id": 2},
         "injuries": {"home": [{"name": "Ben Bench", "type": "Missing Fixture"}]}}
    assert AB.judge(d)["warning"] is None                               # a squad player out: nothing to warn about
    notes = {"home": {"out": [{"player": "Ace Striker", "reason": "injury"}, {"player": "Long Gone", "reason": "injury"}]}}
    r = AB.judge(d, notes)
    assert r["warning"].startswith("Home FC without Ace Striker (regular starter")
    roles = {o["name"]: o["role"] for o in r["home"]["out"]}
    assert roles["Long Gone"] == "not in the recent line-ups" and roles["Ben Bench"] == "squad player"
    heavy = {"home": {"out": [{"player": f"Reg Player{i}"} for i in range(3)]}}
    assert "3 regular starters" in AB.judge(d, heavy)["warning"]
