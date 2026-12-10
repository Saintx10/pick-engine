import json

from machine import mind as M


def test_same_person_by_surname_and_initial():
    assert M.same_person("Saka", "Bukayo Saka") and M.same_person("Kylian Mbappé", "K. Mbappe")
    assert not M.same_person("Bukayo Saka", "Tom Saka") and not M.same_person("Rodrygo", "Rodri")


def test_a_claim_is_right_only_if_the_player_did_not_play():
    sheet = {"home": {"started": ["A One"] * 11, "played": ["Bukayo Saka", "Martin Odegaard"]}, "away": {"played": ["X"]}}
    assert M.verdict({"kind": "out", "side": "home", "player": "Saka"}, sheet) is False        # he played: wrong
    assert M.verdict({"kind": "out", "side": "home", "player": "Martin Zubimendi"}, sheet) is True


def test_a_source_that_keeps_missing_loses_its_voice(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "DIR", tmp_path)
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(M, "TRUST", tmp_path / "trust.json")
    rows = [{"day": "2026-12-01", "fixture_id": i, "match": "A v B", "source": "agent", "kind": "out", "side": "home",
             "team": "A", "player": f"P{i}", "said": f"P{i} out", "right": i % 2 == 0} for i in range(40)]
    rows += [{**r, "source": "injuries", "right": True} for r in rows]
    M.LEDGER.write_text("\n".join(json.dumps(r) for r in rows))
    t = M.rebuild()
    assert t["agent"]["voice"] is False and t["injuries"]["voice"] is True
    assert not M.trusts("agent") and M.trusts("injuries") and M.trusts("reader")      # unchecked: still heard
    assert len(t["agent"]["misses"]) == 5
