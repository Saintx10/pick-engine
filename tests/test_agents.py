import json

from machine.agents import archivist, envoy, sentinel, strategist as SG


def test_strategist_applies_the_loop_the_same_for_every_kind_of_bet():
    SG._CACHE["s"] = {"adopted": "loop", "lean": -0.1, "echo": 0.85}
    assert SG.chance(0.75, "Total Corners", 0.6) == SG.chance(0.75, "1X2", 0.6) < 0.75
    SG._CACHE["s"] = {"adopted": "none"}
    assert SG.chance(0.75, "1X2", 0.6) == 0.75


def test_sentinel_finds_and_redacts_a_leaked_secret(tmp_path, monkeypatch):
    monkeypatch.setattr(sentinel, "ROOT", tmp_path)
    monkeypatch.setenv("ODDS_API_KEY", "abcdef0123456789abcdef")
    f = tmp_path / "leak.json"
    f.write_text(json.dumps({"k": "abcdef0123456789abcdef", "t": "ghp_" + "x" * 30}))
    found = sentinel.gate(["leak.json"], redact=True)
    assert found and found[0]["level"] == "fault"
    assert "abcdef0123456789abcdef" not in f.read_text() and "ghp_" not in f.read_text()


def test_sentinel_leaves_clean_files_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(sentinel, "ROOT", tmp_path)
    (tmp_path / "ok.json").write_text('{"a": 1}')
    assert sentinel.gate(["ok.json"]) == []


def test_envoy_mood():
    assert envoy.mood(None, 0) == "quiet"
    assert envoy.mood({"landed": 8, "fell": 2}, 5) == "high"
    assert envoy.mood({"landed": 3, "fell": 5}, 5) == "humble"


def test_archivist_tape_reads_a_comeback():
    s = {"header": {"competitions": [{"status": {"type": {"completed": True}},
                                      "competitors": [{"team": {"id": "1"}, "homeAway": "home", "score": "2"},
                                                      {"team": {"id": "2"}, "homeAway": "away", "score": "1"}]}]},
         "keyEvents": [{"scoringPlay": True, "team": {"id": "2"}, "clock": {"displayValue": "10'"}},
                       {"scoringPlay": True, "team": {"id": "1"}, "clock": {"displayValue": "60'"}},
                       {"scoringPlay": True, "team": {"id": "1"}, "clock": {"displayValue": "90'+3'"}},
                       {"type": {"type": "red-card"}}]}
    t = archivist.tape(s)
    assert t["comeback"] and t["late"] == 1 and t["reds"] == 1 and t["goals"] == [10, 60, 93]
