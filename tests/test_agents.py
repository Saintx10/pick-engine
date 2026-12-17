import json

from machine.agents import archivist, envoy, sentinel, strategist as SG


def test_calibration_global_lowers_an_overconfident_chance():
    SG._CACHE["s"] = {"adopted": "global", "a": -0.11, "b": 0.95}
    assert SG.chance(0.75) < 0.75
    SG._CACHE["s"] = {"adopted": "none"}
    assert SG.chance(0.75) == 0.75


def test_strategist_adopts_only_what_wins_the_blind_test():
    rows = []
    for d in range(20):
        for i in range(60):            # says 0.75, lands 0.60: a correction must win the blind test
            rows.append({"day": f"2026-11-{d + 1:02d}", "fam": "Corners", "p": 0.75, "won": int(i % 5 < 3)})
    s = SG.learn(rows, write=False)
    assert s["adopted"] in ("global", "family") and s["scores"][s["adopted"]] < s["scores"]["none"]


def test_calibrated_price_is_honest(monkeypatch):
    SG._CACHE["s"] = {"adopted": "family", "family_offset": {"Corners": -0.10}, "global_offset": 0.0}
    assert abs(SG.chance(0.80, "Total Corners") - 0.70) < 1e-9
    assert SG.chance(0.80, "1X2") == 0.80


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
