import json

from machine import trackrecord as T


def _day(tmp, day, picks):
    (tmp / "data" / "picks").mkdir(parents=True, exist_ok=True)
    fx = [{"classification": "RELEVANT", "kickoff": f"{day}T15:00:00Z",
           "pick": {"market": "Over/Under", "p_base": s, "min_odds": 1.3, "result": r}} for s, r in picks]
    (tmp / "data" / "picks" / f"{day}.json").write_text(json.dumps({"rules": "R14", "fixtures": fx}))


def test_it_flags_itself_when_picks_land_below_what_it_said(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "ROOT", tmp_path)
    monkeypatch.setattr(T, "OUT", tmp_path / "track.json")
    _day(tmp_path, "2026-12-06", [(0.75, "win")] * 30 + [(0.75, "lose")] * 10)
    ok, line = T.light()
    assert ok and "as promised" in line
    _day(tmp_path, "2026-12-07", [(0.75, "lose")] * 40 + [(0.75, "win")] * 20)
    ok, line = T.light()
    assert not ok and "drifting" in line
