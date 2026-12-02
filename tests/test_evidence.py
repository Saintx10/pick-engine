"""The evidence: frozen rules, outside yardsticks, honest scoring, pre-registered verdicts."""
import json

import numpy as np
import pandas as pd

from machine.evidence import baseline as BL
from machine.evidence import rules as RU
from machine.evidence import scoring as S
from machine.evidence import scorecard as SCD


def test_rules_are_frozen():
    """A change to any publishing rule must be registered as a new version, never slipped in."""
    assert RU.version() == RU.frozen()["version"], "rules changed without a new version: register R2 deliberately"


def test_score_matrix_settles_calls_like_the_markets_do():
    M = BL.matrix(1.6, 1.0)
    win = BL.chance("1x2-home", M)
    dnb = BL.chance("draw-no-bet-home", M)
    hh, aa = np.meshgrid(np.arange(BL.G), np.arange(BL.G), indexing="ij")
    assert abs(win - M[hh > aa].sum()) < 1e-9
    assert abs(dnb - M[hh > aa].sum() / (1 - M[hh == aa].sum())) < 1e-9   # draws are void
    assert BL.score_settled("draw-no-bet-home") and not BL.score_settled("match-cards-4")


def test_dixon_coles_learns_who_is_stronger():
    rng = np.random.default_rng(1)
    teams = [f"T{i}" for i in range(10)]
    strength = dict(zip(teams, np.linspace(-0.5, 0.5, 10)))
    rows = []
    for d in range(400):
        h, a = rng.choice(teams, 2, replace=False)
        rows.append({"date": pd.Timestamp("2025-01-01") + pd.Timedelta(days=d), "home": h, "away": a,
                     "hg": rng.poisson(np.exp(0.3 + strength[h] - strength[a])),
                     "ag": rng.poisson(np.exp(0.1 + strength[a] - strength[h]))})
    fit = BL.fit_dc(pd.DataFrame(rows), pd.Timestamp("2026-03-01"))
    strong, weak = BL.dc_matrix(fit, "T9", "T0"), BL.dc_matrix(fit, "T0", "T9")
    assert BL.chance("1x2-home", strong) > 0.6 > BL.chance("1x2-home", weak)


def test_closing_line_implied_matrix_matches_its_prices():
    c = {"h": 0.5, "d": 0.27, "a": 0.23, "o25": 0.52}
    M = BL.implied_matrix(c)
    hh, aa = np.meshgrid(np.arange(BL.G), np.arange(BL.G), indexing="ij")
    assert abs(M[hh > aa].sum() - 0.5) < 0.02 and abs(M[hh + aa > 2].sum() - 0.52) < 0.03


def test_scoring_is_honest_about_small_samples():
    rows = [{"p_base": 0.7, "y": 1.0, "odds": 1.4}] * 7 + [{"p_base": 0.7, "y": 0.0, "odds": 1.4}] * 3
    s = S.summary(rows)
    assert s["graded"] == 10 and abs(s["landed"] - 0.7) < 1e-9
    assert s["landed_minus_said"]["lo"] < 0 < s["landed_minus_said"]["hi"]
    proto = json.loads(SCD.PROTOCOL.read_text())
    v = SCD.verdict("Machine", 10, s["landed_minus_said"], proto)
    assert v["status"] == "not enough evidence yet"


def test_verdicts_follow_the_protocol():
    proto = json.loads(SCD.PROTOCOL.read_text())
    bad = {"mean": -0.15, "lo": -0.2, "hi": -0.1}
    good = {"mean": 0.0, "lo": -0.03, "hi": 0.03}
    assert SCD.verdict("Machine", 120, bad, proto)["status"] == "kill"
    assert SCD.verdict("Machine", 250, good, proto)["status"] == "no verdict yet"
    assert SCD.verdict("Machine", 400, good, proto)["status"] == "keep"
    assert SCD.verdict("The Number", 40, {"mean": -0.08, "lo": -0.2, "hi": 0.05}, proto)["status"] == "fix"


def test_knew_first_and_relevance_map():
    rows = [{"clv": 0.03}] * 40 + [{"clv": -0.01}] * 10
    k = S.knew_first(rows)
    assert k["n"] == 50 and k["clv"]["lo"] > 0 and k["moved_toward"] == 0.8
    # one group really better than the closing line, many groups that are noise: only the real one survives
    rng = np.random.default_rng(3)
    rows = []
    for g in range(12):
        for _ in range(60):
            y = float(rng.random() < 0.6)
            good = g == 0
            rows.append({"competition": f"C{g}", "market": "1X2", "y": y, "p_close": 0.6,
                         "p_base": (0.85 if y else 0.35) if good else 0.6})
    m = S.relevance_map(rows)
    assert [x["group"] for x in m["found"] if x["axis"] == "competition"] == ["C0"]
