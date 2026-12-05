from machine.feeds import cups, __main__ as F


def _ev(details, hs, as_, done=True, note="UEFA Champions League, League Phase"):
    return {"id": "1", "date": "2026-11-25T20:00Z", "season": {"slug": "league-phase"},
            "competitions": [{"status": {"type": {"completed": done}}, "altGameNote": note,
                              "competitors": [{"homeAway": "home", "score": str(hs), "team": {"id": "10", "displayName": "Home FC"}},
                                              {"homeAway": "away", "score": str(as_), "team": {"id": "20", "displayName": "Away FC"}}],
                              "details": details}]}


def _goal(minute, team, **k):
    return {"scoringPlay": True, "clock": {"displayValue": minute}, "team": {"id": team}, **k}


def test_a_cup_match_becomes_a_history_row():
    ev = _ev([_goal("31'", "10"), _goal("90'+2'", "20"),
              {"yellowCard": True, "clock": {"displayValue": "40'"}, "team": {"id": "20"}},
              {"redCard": True, "clock": {"displayValue": "70'"}, "team": {"id": "10"}}], 1, 1)
    r = cups._event("UCL", ev)
    assert (r["hg"], r["ag"], r["hg1"], r["ag1"]) == (1, 1, 1, 0)
    assert (r["hy"], r["ay"], r["hr"], r["ar"]) == (0, 1, 1, 0)
    assert r["knockout"] == 0 and r["season"] == 2026


def test_extra_time_is_left_out_of_the_90_minute_score():
    ev = _ev([_goal("50'", "10"), _goal("88'", "20"), _goal("105'", "10")], 2, 1, note="FA Cup, Third Round")
    r = cups._event("FAC", ev)
    assert (r["hg"], r["ag"]) == (1, 1) and r["knockout"] == 1


def test_goal_times_that_dont_add_up_are_not_trusted():
    assert cups._event("UCL", _ev([_goal("10'", "10")], 2, 0)) is None
    assert cups._event("UCL", _ev([], 0, 0, done=False)) is None


def test_the_feed_board_lights(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "STATUS", tmp_path / "status.json")
    from datetime import date, timedelta
    F.record("cups", True, "ok", (date.today() - timedelta(days=1)).isoformat())
    F.record("managers", True, "ok", (date.today() - timedelta(days=5)).isoformat())
    F.record("injuries", False, "failed")
    lights = {b["feed"]: b["light"] for b in F.board()}
    assert lights["cups"] == "green" and lights["managers"] == "yellow" and lights["injuries"] == "red"


def test_absences_reach_the_match_file_in_the_shape_the_machine_reads(monkeypatch):
    from machine.feeds import people
    monkeypatch.setattr(people, "referees", lambda day, until: [])
    monkeypatch.setattr(people, "absences", lambda club: [{"player": "Saka", "reason": "injury", "news": "Thigh", "chance": 0},
                                                          {"player": "Rice", "reason": "doubtful", "news": "Knock", "chance": 75}]
                        if club == "Arsenal" else [])
    d = {"home": {"name": "Arsenal", "fd_name": "Arsenal"}, "away": {"name": "Chelsea", "fd_name": "Chelsea"},
         "kickoff": "2026-12-06T15:00:00+00:00"}
    people.apply([d], "2026-12-06", "2026-12-07")
    out = d["injuries"]["home"]
    assert out[0]["name"] == "Saka" and out[0]["type"] == "Missing Fixture" and out[1]["type"] == "Questionable"
