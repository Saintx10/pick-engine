from machine import reader as RD


def _d(fid, h="Arsenal", a="Chelsea"):
    return {"fixture_id": fid, "home": {"name": h, "fd_name": h}, "away": {"name": a, "fd_name": a},
            "competition": {"name": "Premier League"}, "kickoff": "2026-12-06T15:00:00+00:00"}


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(RD, "DIR", tmp_path)
    monkeypatch.setattr(RD, "NOTEBOOK", tmp_path / "notebook.json")
    monkeypatch.setattr(RD, "BUDGET", tmp_path / "budget.json")


def test_without_a_key_it_reads_nothing_and_nothing_breaks(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert RD.read_day("2026-12-06", [_d(1)]) == {}
    assert RD.budget()["on"] is False


def test_it_keeps_what_it_learns_and_stops_at_its_budget(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    facts = {"home": {"manager": "M. Arteta", "out": [{"player": "X", "reason": "injury", "until": None}]},
             "away": {"manager": "E. Maresca", "out": []}, "context": "A derby."}
    calls = []
    monkeypatch.setattr(RD, "_call", lambda prompt: (calls.append(1), (facts, 0.25))[1])
    got = RD.read_day("2026-12-06", [_d(1), _d(2, "Spurs", "Fulham"), _d(3, "Leeds", "Wolves")])
    assert len(calls) == 2 and set(got) == {1, 2}           # the night cap (0.60) stops the third
    assert RD.managers()["Arsenal"] == "M. Arteta"
    assert RD.budget()["spent"] == 0.5
    calls.clear()                                            # the same night again: what it read is kept, not bought twice
    again = RD.read_day("2026-12-06", [_d(1), _d(2, "Spurs", "Fulham")])
    assert calls == [] and set(again) == {1, 2}


def test_when_the_api_fails_it_stops_quietly(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "expired")

    def boom(prompt):
        raise OSError("401")
    monkeypatch.setattr(RD, "_call", boom)
    assert RD.read_day("2026-12-06", [_d(1)]) == {}
