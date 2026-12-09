import pandas as pd

from machine.blackbox import context as CX


def frame():
    d = pd.to_datetime(["2026-06-01", "2026-08-01", "2026-10-01", "2026-11-01"])
    return pd.DataFrame({"date": d, "home": ["A", "A", "A", "A"], "away": ["B", "B", "B", "B"]})


def test_new_man_from_his_start_old_man_before():
    fr = frame()
    mgr = pd.DataFrame({"mgr_h": ["Old Guy", None, None, None], "mgr_a": ["Bee Man", None, None, None]}, dtype=object)
    now = {"A": ("New Guy", pd.Timestamp("2026-09-15"), None), "B": ("Bee Man", None, None)}
    out = CX.fill_recent(fr, mgr, now)
    assert list(out["mgr_h"]) == ["Old Guy", "Old Guy", "New Guy", "New Guy"]
    assert list(out["mgr_a"]) == ["Bee Man"] * 4          # the same man: every match since is his


def test_unknown_start_stays_unknown():
    fr = frame()
    mgr = pd.DataFrame({"mgr_h": ["Old Guy", None, None, None], "mgr_a": [None] * 4}, dtype=object)
    out = CX.fill_recent(fr, mgr, {"A": ("New Guy", None, None)})
    assert out["mgr_h"].iloc[1:].isna().all()
