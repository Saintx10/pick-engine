"""The nightly study: who takes over, and what the owner is told."""
import json

import numpy as np

from brain import clock, study


def test_surprise_is_lower_for_who_saw_it_coming():
    W = np.array([[1, 0, np.nan], [1, 1, 0]], float)
    assert study.surprise(np.array([[.8, .2, .5], [.9, .7, .1]]), W) < study.surprise(np.full((2, 3), .5), W) < study.surprise(np.array([[.1, .9, .5], [.2, .2, .9]]), W)


def test_a_worse_mind_never_takes_over(monkeypatch, tmp_path):
    monkeypatch.setattr(study.S, "HOLD", tmp_path); monkeypatch.setattr(study.S, "load", lambda *a, **k: (study.S.pd.DataFrame({"day": study.S.pd.to_datetime(["2026-12-29"])}), {}))
    (tmp_path / "minds").mkdir(); (tmp_path / "minds" / "hockey.pt").write_text("old")
    def teach(sport, until, folder): (tmp_path / folder).mkdir(exist_ok=True); (tmp_path / folder / f"{sport}.pt").write_text("new")
    monkeypatch.setattr(study.S, "teach", teach)
    monkeypatch.setattr(study, "other", lambda s, f: .60 if f == "minds_new" else .50)
    assert study.study("hockey")["took"] is False and (tmp_path / "minds" / "hockey.pt").read_text() == "old"
    monkeypatch.setattr(study, "other", lambda s, f: .50)
    assert study.study("hockey")["took"] is True and (tmp_path / "minds" / "hockey.pt").read_text() == "new"


def test_the_owner_is_told(tmp_path):
    d = tmp_path / "study-hockey" / "study"; d.mkdir(parents=True); (d / "hockey.json").write_text(json.dumps({"at": 5, "games": 9, "last": "2026-12-29", "took": True}))
    f = tmp_path / "learned.json"; assert clock.learned(tmp_path, f)["hockey"]["took_at"] == 5
    (d / "hockey.json").write_text(json.dumps({"at": 7, "games": 9, "last": "2026-12-29", "took": False})); assert clock.learned(tmp_path, f)["hockey"] == {"at": 7, "games": 9, "last": "2026-12-29", "took": False, "took_at": 5}
