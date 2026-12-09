from machine import absences as AB
from machine import players as PL


def _row(team, pid, name, minutes, goals=0):
    return {"team": team, "id": pid, "name": name, "pos": "M", "minutes": minutes, "starter": minutes >= 60,
            "goals": goals, "shots": 0, "sot": 0, "pen_scored": 0, "pen_missed": 0}


def test_both_clubs_players_and_the_score_are_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path)
    PL.remember_rows("m1", "2026-09-01", [_row(1, "a", "Home Man", 90)])
    PL.remember_rows("m1", "2026-09-01", [_row(2, "b", "Away Man", 90)])     # the other club joins the file
    PL.remember_score("m1", {1: 2, 2: 1})
    assert PL.has_match("m1", 2) and PL.season(2, "2026-07-01")[0]["gf"] == 1


def test_judged_by_what_happened_without_him_not_by_starting(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path)
    for k in range(10):
        with_sub = k < 5                      # the impact sub plays the first five (all won), not the rest (all lost)
        rows = [_row(1, "c", "Core Man", 90)] + ([_row(1, "s", "Super Sub", 25)] if with_sub else []) \
            + ([_row(1, "g", "Goal Man", 90, goals=1)] if k % 2 == 0 else []) + [_row(2, "o", "Opp", 90)]
        PL.remember_rows(f"m{k}", f"2026-09-{k + 10:02d}", rows)
        PL.remember_score(f"m{k}", {1: 2, 2: 0} if with_sub else {1: 0, 2: 1})
    d = {"home": {"name": "Home FC", "id": 1}, "away": {"name": "Away FC", "id": 2}, "league_code": "E0",
         "competition": {"id": 39}}
    notes = {"home": {"out": [{"player": "Super Sub"}, {"player": "Core Man"}, {"player": "Never Seen"}]}}
    r = AB.judge(d, notes, backfill=False)
    v = {o["name"]: o["verdict"] for o in r["home"]["out"]}
    assert v["Super Sub"] == "matters"           # never started, but the club wins with him and loses without
    assert v["Core Man"] == "key"                 # played every game: untested without him, so key (9 Dec)
    assert v["Never Seen"] == "no record"
    assert r["warning"].startswith("Home FC without Super Sub (3.0 points a game with him, 0.0 without")
    assert "Core Man (a regular: 100% of the minutes" in r["warning"]
    # the confirmed XI: a regular left out is named though nobody reported him missing
    xi = AB.judge(d, {}, backfill=False, xi={"home": ["Goal Man", "Super Sub"], "away": ["Opp"]})
    out = {o["name"]: o for o in xi["home"]["out"]}
    assert out["Core Man"]["reason"] == "not in the starting XI" and out["Core Man"]["verdict"] == "key"
    goals = AB.judge(d, {"home": {"out": [{"player": "Goal Man"}]}}, backfill=False)
    assert goals["home"]["out"][0]["verdict"] == "matters"      # half of the club's goals
