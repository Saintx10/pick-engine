import numpy as np
import pandas as pd

from machine import hearing as H


def _frame(rows):
    fr = pd.DataFrame(rows, columns=["date", "league", "season", "home", "away", "hg", "ag", "knockout"])
    fr["date"] = pd.to_datetime(fr["date"])
    return fr


def test_meetings_testify_only_from_before_kickoff():
    rows = [(f"2025-0{m}-01", "E0", 2025, "A", "B", 2, 0, 0) for m in range(1, 6)]
    rows += [("2026-01-01", "E0", 2026, "A", "B", np.nan, np.nan, 0)]
    rows += [("2026-02-01", "E0", 2026, "A", "B", 0, 5, 0)]          # after kickoff: never read
    fr = _frame(rows)
    T = H.hear(fr, 5)
    says = {t["facts"].get("lean") for t in T if t["witness"] == "meetings"}
    assert "not_lose" in says and "both_no" in says
    t = next(t for t in T if t["witness"] == "meetings" and t["facts"]["lean"] == "not_lose")
    assert all(s // 6 != 2 for s in t["allows"])                       # the stories where A lose are ruled out


def test_second_leg_trailer_must_come_out():
    fr = _frame([("2026-02-10", "UCL", 2026, "B", "A", 2, 0, 1), ("2026-02-17", "UCL", 2026, "A", "B", np.nan, np.nan, 1)])
    T = H.knockout(H.Case(fr, 1))
    assert T[0]["facts"]["lean"] == "trailer_attacks" and "A trail by 2" in T[0]["says"]


def test_only_a_seated_witness_stops_a_call(monkeypatch):
    sw, sn = np.zeros((18, 2)), np.full(18, 100.0)
    sw[:, 0] = 90
    sw[H.RES == 2, 0] = 10                                             # call 0 wins unless the away side wins
    t = H.testimony("meetings", "B won all six", H.RES == 2, lean="not_lose")
    exam = H.cross_examine([t], sw, sn, 0)
    assert exam[0]["verdict"] == "contradicts" and not H.stopped(exam)
    monkeypatch.setattr(H, "seats", lambda: {"meetings:not_lose": {"seat": True}})
    assert H.stopped(H.cross_examine([t], sw, sn, 0))
