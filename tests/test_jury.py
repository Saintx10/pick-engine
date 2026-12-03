import pandas as pd

from machine import jury as JU


def _hist(rows):
    return pd.DataFrame([{"date": pd.Timestamp(d), "league": "E0", "home": h, "away": a, "hg": hg, "ag": ag}
                         for d, h, a, hg, ag in rows])


def _dossier():
    q = lambda m, b: {"median": m, "best": b}
    return {"home": {"name": "Home FC", "fd_name": "H"}, "away": {"name": "Away FC", "fd_name": "A"},
            "kickoff": "2026-12-04T15:00:00+00:00", "rest_days": {"home": 5, "away": 5},
            "quotes": {"1x2-home": q(1.6, 1.65), "1x2-draw": q(4.0, 4.2), "1x2-away": q(5.5, 5.8)}}


def _rows():
    return {cid: {"id": cid, "market": cid, "selection": cid, "min_odds": 1.5} for cid in JU.SETTLE_IDS}


def _form():
    rows = []
    for k in range(6):   # H wins every home game; A loses every away game
        rows += [(f"2026-11-{k + 1:02d}", "H", f"X{k}", 2, 0), (f"2026-11-{k + 1:02d}", f"Y{k}", "A", 3, 0)]
    return rows


def test_a_clear_case_gets_a_verdict_at_the_floor():
    JU.use(_hist(_form()))
    verdicts, _ = JU.hear(_dossier(), _rows(), 1.30)
    home = next(c for c in verdicts if c["id"] == "1x2-home")
    assert sum(j["yes"] is True for j in home["jury"]) >= 7 and sum(j["yes"] is False for j in home["jury"]) <= 1
    assert len(home["jury"]) == 12 and home["min_odds"] == 1.6
    assert all(c["min_odds"] >= 1.30 for c in verdicts)
    assert "double-chance-draw-or-away" not in [c["id"] for c in verdicts]


def test_juror_8_remembers_this_fixture():
    JU.use(_hist(_form() + [("2025-03-01", "H", "A", 0, 2)]))
    out = JU._node(JU.facts(_dossier(), _rows(), 1.30))
    calls = out["verdicts"] + ([out["hung"]] if out["hung"] else [])
    for c in calls:
        if c["id"] == "1x2-home":
            assert next(j for j in c["jury"] if j["juror"] == "Juror 8")["yes"] is False


def test_cannot_judge_without_games():
    JU.use(_hist([("2026-11-01", "X", "Y", 1, 0)]))
    assert JU.hear(_dossier(), _rows(), 1.30) == ([], None)
