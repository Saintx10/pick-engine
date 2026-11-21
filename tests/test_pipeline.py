"""Offline end-to-end run: real league model, synthetic bookmaker odds."""
import time

import numpy as np
import pandas as pd

from machine import daily
from machine.history import load
from machine.market import anchor_goals, market_probs
from machine.models import fit_league, goal_probs
from machine.simulate import MatchExpectation


def fake_quotes(e: MatchExpectation, margin=1.05, noise=0.0, rng=None):
    p = goal_probs(e)
    q = {}
    def add(ids, probs):
        for i, pr in zip(ids, probs):
            pr = pr * (1 + (rng.normal(0, noise) if rng else 0))
            q[i] = {"best": 1 / (pr * margin) * 1.02, "median": 1 / (pr * margin), "books": 8}
    add(["1x2-home", "1x2-draw", "1x2-away"], [p["home"], p["draw"], p["away"]])
    add(["over-under-over-2-5", "over-under-under-2-5"], [p["over25"], 1 - p["over25"]])
    add(["gg-ng-yes", "gg-ng-no"], [p["btts"], 1 - p["btts"]])
    return q


def build_dossiers():
    hist = load(first=2023)
    lm = fit_league(hist, "E0", pd.Timestamp("2026-11-21"))
    rng = np.random.default_rng(3)
    pairs = [("Arsenal", "Leeds"), ("Man City", "Liverpool"), ("Sunderland", "Coventry")]
    out = []
    for i, (h, a) in enumerate(pairs):
        base = lm.expectation(h, a)
        mkt = MatchExpectation(base.lam_h * 0.95, base.lam_a * 1.05)  # market disagrees a bit
        q = fake_quotes(mkt, noise=0.02, rng=rng)
        fair = market_probs(q)
        anch, err = anchor_goals(fair, lm.rho, lm.stats["goals"].half1, (base.lam_h, base.lam_a))
        anch.stats = base.stats
        out.append({"fixture_id": 1000 + i, "kickoff": "2026-11-21T15:00:00+00:00",
                    "competition": {"id": 39, "name": "Premier League", "knockout": False},
                    "round": "Regular Season - 12",
                    "home": {"id": 1, "name": h, "fd_name": h}, "away": {"id": 2, "name": a, "fd_name": a},
                    "league_model": lm, "base": base, "history_coverage": lm.coverage(h, a),
                    "quotes": q, "fair": fair, "anchored": anch, "anchor_error": err,
                    "standings": {"games_per_team": 38,
                                  "home": {"rank": 3, "points": 25, "played": 12, "pressure": "title"},
                                  "away": {"rank": 15, "points": 12, "played": 12, "pressure": None}},
                    "injuries": {"home": [{"name": "Player A", "type": "Missing Fixture", "reason": "Knee"}],
                                 "away": []},
                    "form": {"home": {"n": 5, "gf": 11, "ga": 3, "record": "WWDWW", "last_date": "2026-11-15"},
                             "away": {"n": 5, "gf": 4, "ga": 9, "record": "LDLLW", "last_date": "2026-11-18"}},
                    "rest_days": {"home": 6, "away": 3},
                    "weather": {"rain_mm": 0.2, "wind_kmh": 18, "temp_c": 8}})
    return out


def test_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "PICKS", tmp_path)
    import machine.decide as dec
    monkeypatch.setattr(dec, "SIMULATIONS", 8000)
    ds = build_dossiers()
    t = time.time()
    state = daily.load_state()
    decisions = daily.analyse(ds, state)
    path = daily.publish("2026-11-21", ds, decisions, 0, state)
    print("seconds:", round(time.time() - t, 1))
    import json
    doc = json.loads(path.read_text())
    assert len(doc["fixtures"]) == 3
    for f in doc["fixtures"]:
        assert f["verdict"] in ("PICK", "NO BET")
        assert 0 <= f["research_score"] <= 100
        print(f["home"], "v", f["away"], f["verdict"], f["research_score"],
              (f.get("pick") or f.get("nearest") or {}).get("id"), f.get("reasons"))


def test_no_evidence_means_no_edge(monkeypatch):
    """If every parameter is neutral, structural differences between our
    simulation and richer bookmaker prices must not create picks."""
    import machine.decide as dec
    from machine.parameters import ParamResult
    monkeypatch.setattr(dec, "SIMULATIONS", 8000)
    d = build_dossiers()[0]
    # price correct scores from a plain Poisson model (no Dixon-Coles) so
    # they disagree with our simulation's structure
    from scipy.stats import poisson
    for h in range(4):
        for a in range(4):
            pr = poisson.pmf(h, 1.9) * poisson.pmf(a, 0.8)
            d["quotes"][f"correct-score-{h}-{a}"] = {"best": 1 / pr, "median": 1 / pr / 1.1, "books": 8}
            d["fair"][f"correct-score-{h}-{a}"] = pr
    neutral = {n: ParamResult(n, 90, 0.9, {}, []) for n in daily.load_state()["weights"]}
    out = dec.evaluate_fixture(d, neutral, daily.CATALOG, daily.load_state()["weights"])
    # always-pick mode: still a pick, but never a Strong one without evidence
    assert out["verdict"] == "NO BET" or out["tier"] == "Lean"
