"""11 Dec 2026 (Michael): the day's board is back (relevant picks and the quiet matches' leans),
with CLIMB and ANCHOR on top; the app shows odds and words, never a percentage."""
import json

from machine import finch


def test_board_has_picks_and_leans_and_no_chances(tmp_path, monkeypatch):
    (tmp_path / "app").mkdir()
    monkeypatch.setattr(finch, "ROOT", tmp_path)
    monkeypatch.setattr(finch, "live_rule", lambda r, c: None)
    base = {"kickoff": "2030-01-01T20:00:00+01:00", "competition": "L"}
    doc = {"date": "2030-01-01", "generated_at": "x", "studied": 3, "pick_bar": 0.1, "fixtures": [
        {**base, "fixture_id": 1, "home": "A", "away": "B", "classification": "RELEVANT", "options": [{}],
         "pick": {"market": "Over/Under", "selection": "Over 1.5", "min_odds": 1.3, "p_base": 0.77}},
        {**base, "fixture_id": 2, "home": "C", "away": "D", "classification": "IRRELEVANT", "options": [{"id": "l", "result": "win"}],
         "lean": {"id": "l", "market": "Corners 1X2", "selection": "Away", "min_odds": 1.9, "p_base": 0.5}}]}
    finch.public(doc)
    pub = json.loads((tmp_path / "app" / "latest.json").read_text())
    assert [p["label"] for p in pub["fixtures"]] == ["Over 1.5 Goals"]
    assert pub["irrelevant"][0]["label"] == "D more Corners" and pub["irrelevant"][0]["result"] == "win"
    assert "chance" not in json.dumps(pub) and pub["pick_bar"] == 0.1
