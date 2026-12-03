import pandas as pd

from machine import jury as JU


def _hist(rows):
    return pd.DataFrame([{"date": pd.Timestamp(d), "league": "E0", "home": h, "away": a, "hg": hg, "ag": ag}
                         for d, h, a, hg, ag in rows])


def _dossier():
    return {"home": {"name": "Home FC", "fd_name": "H"}, "away": {"name": "Away FC", "fd_name": "A"},
            "kickoff": "2026-12-04T15:00:00+00:00",
            "quotes": {"1x2-home": {"median": 1.6}, "1x2-draw": {"median": 4.0}, "1x2-away": {"median": 5.5}}}


def _rows():
    return {cid: {"id": cid, "market": cid, "selection": cid, "min_odds": 1.5} for cid in JU.SETTLE_IDS}


def test_unanimous_home_or_draw_and_juror_8():
    rows = []
    for k in range(6):   # H: unbeaten at home and overall; A: loses away, every time
        rows += [(f"2026-11-{k + 1:02d}", "H", f"X{k}", 2, 0), (f"2026-11-{k + 1:02d}", f"Y{k}", "A", 3, 0)]
    JU.use(_hist(rows))
    verdicts, _ = JU.hear(_dossier(), _rows(), 1.30)
    ids = [c["id"] for c in verdicts]
    assert "1x2-home" in ids and "double-chance-draw-or-away" not in ids
    assert all(all(j["yes"] is not False for j in c["jury"]) for c in verdicts)
    assert all(c["min_odds"] >= 1.30 for c in verdicts)
    # Juror 8: they met last month and the away side won, so a home call is now hung
    JU.use(_hist(rows + [("2026-11-20", "A", "H", 1, 0)]))
    verdicts, hung = JU.hear(_dossier(), _rows(), 1.30)
    assert "1x2-home" not in [c["id"] for c in verdicts]


def test_cannot_judge_without_six_games():
    JU.use(_hist([("2026-11-01", "H", "A", 1, 0)]))
    assert JU.hear(_dossier(), _rows(), 1.30) == ([], None)
