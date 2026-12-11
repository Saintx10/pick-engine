"""Run the live research step end to end against a mock API-Football."""
from datetime import datetime, timedelta

import pandas as pd
import pytest

from machine import daily, players as PL
from machine.history import CACHE, load
from machine.models import fit_league


class MockApi:
    def __init__(self):
        self.used, self.budget = 0, 100
    @property
    def remaining(self):
        return self.budget - self.used
    def get(self, ep, reserve=0, **kw):
        self.used += 1
        ko = (datetime.now(daily.TZ) + timedelta(hours=5)).isoformat()
        night = (daily.window_end(datetime.now(daily.TZ).date().isoformat()) - timedelta(hours=2)).isoformat()
        if ep == "fixtures" and "date" in kw:
            fx = lambda fid, lid, h, a, t: {
                "fixture": {"id": fid, "date": t, "status": {"short": "NS"}, "referee": "M. Oliver, England",
                            "venue": {"city": "London"}},
                "league": {"id": lid, "season": 2026, "round": "Regular Season - 13"},
                "teams": {"home": {"id": h[0], "name": h[1]}, "away": {"id": a[0], "name": a[1]}},
                "goals": {"home": None, "away": None}, "score": {"halftime": {"home": None, "away": None}}}
            done = dict(fx(900, 39, (42, "Arsenal"), (49, "Chelsea"), ko))
            done.update(fixture={"id": 900, "date": ko, "status": {"short": "FT"}}, goals={"home": 1, "away": 0},
                        score={"halftime": {"home": 0, "away": 0}})
            return [fx(1, 39, (42, "Arsenal"), (40, "Liverpool"), ko),
                    fx(2, 253, (1600, "Inter Miami"), (1601, "LA Galaxy"), night), done]
        if ep == "odds":
            vals = lambda *v: [{"value": a, "odd": str(b)} for a, b in v]
            return [{"bookmakers": [{"bets": [
                {"name": "Match Winner", "values": vals(("Home", 2.1), ("Draw", 3.5), ("Away", 3.4))},
                {"name": "Goals Over/Under", "values": vals(("Over 2.5", 1.8), ("Under 2.5", 2.0))},
                {"name": "Both Teams Score", "values": vals(("Yes", 1.75), ("No", 2.05))}]}]}]
        if ep == "injuries":
            return [{"team": {"id": 42}, "player": {"name": "B. Saka", "type": "Missing Fixture", "reason": "Hamstring"}}]
        if ep == "fixtures/players":
            row = lambda pid, n, pos, g: {"player": {"id": pid, "name": n}, "statistics": [{
                "games": {"minutes": 90, "position": pos, "substitute": False}, "goals": {"total": g},
                "shots": {"total": 3, "on": 1}, "penalty": {"scored": 0}}]}
            return [{"team": {"id": 42}, "players": [row(7, "B. Saka", "F", 1), row(9, "G. Jesus", "F", 0)]},
                    {"team": {"id": 49}, "players": [row(20, "C. Palmer", "M", 0)]}]
        return []


@pytest.mark.skipif(not any(CACHE.glob("*.csv")) if CACHE.exists() else True,
                    reason="needs the downloaded match history (data/history); tests never go online")
def test_gather_live_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "STORE", tmp_path / "players")
    monkeypatch.setattr(daily, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(daily, "weather", lambda *a: {"rain_mm": 0, "wind_kmh": 10, "temp_c": 9})
    import machine.espn as ES
    monkeypatch.setattr(ES, "remember_team", lambda *a, **k: {"found": False})  # controlled: no live ESPN
    import machine.decide as dec
    monkeypatch.setattr(dec, "SIMULATIONS", 4000)
    hist = load(first=2024)
    models = {c: fit_league(hist, c, pd.Timestamp.now()) for c in ("E0", "USA")}
    now = datetime.now(daily.TZ)
    api = MockApi()
    ds = daily.gather(api, now.date().isoformat(), now, models, hist)
    assert [d["corner"] for d in ds] == ["main", "mls"]
    ars = ds[0]
    assert not ars["data_gaps"], ars["data_gaps"]
    assert ars["lineup"]["home"]["known"] and ars["lineup"]["home"]["out"][0]["name"] == "B. Saka"
    # the old engine (daily.analyse) ran on the Dixon-Coles market fit, removed on Admin's word (7 Dec 2026)
    assert all(d.get("fair") and not d.get("anchored") for d in ds)
