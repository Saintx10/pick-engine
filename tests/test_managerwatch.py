import json
from datetime import datetime, timedelta, timezone

from machine import managerwatch as MW


def test_a_sacking_after_the_call_rereads_it(tmp_path, monkeypatch):
    day = "2026-12-09"
    ko = (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat()
    (tmp_path / "data" / "picks").mkdir(parents=True)
    (tmp_path / "app").mkdir()
    doc = {"date": day, "generated_at": "2026-12-09T02:00+01:00", "fixtures": [
        {"fixture_id": 1, "classification": "RELEVANT", "kickoff": ko, "pick": {"id": "a"}},
        {"fixture_id": 2, "classification": "RELEVANT", "kickoff": ko, "pick": {"id": "b"}}]}
    (tmp_path / "data" / "picks" / f"{day}.json").write_text(json.dumps(doc))
    (tmp_path / "app" / "finch.json").write_text(json.dumps({"date": day, "one": {"fixture_id": 2, "id": "c"}}))
    (tmp_path / "app" / "number.json").write_text(json.dumps({"date": day, "legs": [{"fixture_id": 1, "id": "d"}]}))
    monkeypatch.setattr(MW, "ROOT", tmp_path)
    clubs = {"Home FC": {"fixture_id": 1}, "Away FC": {"fixture_id": 1}, "Other": {"fixture_id": 2}, "Fourth": {"fixture_id": 2}}
    monkeypatch.setattr(MW, "changes_since", lambda d: [
        {"club": "Home FC", "at": "2026-12-09T09:00+00:00", "from": "Old Man", "to": "New Man"},
        {"club": "Other", "at": "2026-12-08T20:00+00:00", "from": "X", "to": "Y"}])      # before the call: nothing to do
    from machine.blackbox import live2 as L2
    monkeypatch.setattr(L2, "ready", lambda: True)
    monkeypatch.setattr(L2, "read", lambda ds: {1: {"chances": {"a": 0.45, "d": 0.66}, "asked": {}}})
    import machine.finch as FI
    monkeypatch.setattr(FI, "public", lambda doc: None)
    done = MW.apply(day, clubs)
    out = json.loads((tmp_path / "data" / "picks" / f"{day}.json").read_text())
    assert out["fixtures"][0]["pick"]["withdrawn"] is True and "New Man" in out["fixtures"][0]["pick"]["withdrawn_reason"]
    assert "manager_check" not in out["fixtures"][1]["pick"]
    leg = json.loads((tmp_path / "app" / "number.json").read_text())["legs"][0]
    assert leg["manager_check"]["holds"] is True and not leg.get("withdrawn")
    assert {d["product"] for d in done} == {"the Machine", "The Number"}
