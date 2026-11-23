import json

from machine import players as PL


class FakeApi:
    def __init__(self, data): self.data, self.calls = data, 0
    def get(self, ep, **kw):
        self.calls += 1
        return self.data[kw["fixture"]]


def block(team, rows):
    return {"team": {"id": team}, "players": [
        {"player": {"id": pid, "name": name},
         "statistics": [{"games": {"minutes": mins, "position": pos, "substitute": sub},
                         "goals": {"total": g}, "shots": {"total": sh, "on": on},
                         "penalty": {"scored": pen, "missed": 0}}]}
        for pid, name, pos, mins, sub, g, sh, on, pen in rows]}


XI = [(1, "A. Keeper", "G", 90, False, 0, 0, 0, 0), (2, "B. Back", "D", 90, False, 0, 1, 0, 0),
      (3, "C. Back", "D", 90, False, 0, 0, 0, 0), (4, "D. Back", "D", 90, False, 0, 1, 1, 0),
      (5, "E. Back", "D", 90, False, 0, 0, 0, 0), (6, "F. Mid", "M", 90, False, 0, 2, 1, 0),
      (7, "G. Mid", "M", 85, False, 1, 3, 2, 0), (8, "H. Mid", "M", 75, False, 0, 1, 0, 0),
      (9, "I. Wing", "F", 80, False, 0, 3, 1, 0), (10, "J. Striker", "F", 90, False, 2, 5, 3, 1),
      (11, "K. Wing", "F", 70, False, 0, 2, 1, 0), (12, "L. Striker", "F", 25, True, 0, 1, 1, 0)]


def test_memory_xi_and_scorers(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path)
    api = FakeApi({500: [block(77, XI), block(88, XI[:11])]})
    PL.remember_match(api, 500)
    PL.remember_match(api, 500)
    assert api.calls == 1                         # cached: never pay twice
    pred = PL.predicted_xi(77, {"J. Striker"})
    names = [p["name"] for p in pred["xi"]]
    assert "J. Striker" not in names and "L. Striker" in names and len(names) == 11
    assert PL.importance_out(pred) > 0.1          # the striker carried the attack
    full = PL.predicted_xi(77, set())
    sc = PL.scorers(full, team_xg=1.8)
    assert sc[0]["name"] == "J. Striker" and sc[0]["penalties"]
    assert 0.3 < sc[0]["p"] < 0.75


def test_remember_rows_dates_and_dedupe(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path)
    r = lambda pid, n, start, g: {"team": 5, "id": pid, "name": n, "pos": "F", "minutes": 90 if start else 24,
                                  "starter": start, "goals": g, "shots": 2, "sot": 1, "pen_scored": 0, "pen_missed": 0}
    PL.remember_rows("espn-1", "2026-11-01T15:00Z", [r(1, "A. One", True, 1), r(2, "B. Two", False, 0)])
    PL.remember_rows("espn-2", "2026-11-08T15:00Z", [r(1, "A. One", False, 0), r(2, "B. Two", True, 2)])
    PL.remember_rows("espn-2", "2026-11-08T15:00Z", [r(1, "A. One", False, 0)])  # repeat: ignored
    m = PL.team_matches(5)
    assert len(m) == 2 and m[0][1]["starter"]           # most recent first
    assert [p["name"] for p in PL.predicted_xi(5, set())["xi"]] == ["B. Two"]
