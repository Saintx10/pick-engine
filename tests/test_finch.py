import sqlite3

import numpy as np
import pandas as pd
import pytest

from machine import db


def test_ledger_is_append_only(tmp_path):
    c = db.connect(tmp_path / "v.db")
    db.insert(c, "audit_ledger", {"output_id": "o:1", "market_won": "win"})
    c.commit()
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("UPDATE audit_ledger SET market_won='lose'")
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("DELETE FROM audit_ledger")


def test_point_in_time(tmp_path):
    c = db.connect(tmp_path / "v.db")
    c.execute("INSERT INTO odds_snapshots (match_id, selection, ingested_at_utc) VALUES ('1','a','2026-01-01T10:00:00+00:00')")
    c.execute("INSERT INTO odds_snapshots (match_id, selection, ingested_at_utc) VALUES ('1','b','2026-01-01T20:00:00+00:00')")
    rows = db.point_in_time(c, "odds_snapshots", "1", "2026-01-01T15:00:00+00:00")
    assert [r["selection"] for r in rows] == ["a"]



def test_rejudge_needs_new_information():
    from machine.finch import rejudge
    old = {"id": "a", "bar": 0.60, "p_worst": 0.601, "p_novig": 0.66}
    d = {"quotes": {"a": {"novig": 0.655}}, "_predicted_xi": {"home": [{"name": "X"}], "away": []}}
    weak = {"_rows": {"a": {"p_worst": 0.50}}}
    # nothing new: never withdrawn, however a re-run scores it
    assert not rejudge(old, weak, d, None)["withdraw"]
    # a real price move, but the pick still clears its bar within the margin
    d["quotes"]["a"]["novig"] = 0.62
    assert not rejudge(old, {"_rows": {"a": {"p_worst": 0.59}}}, d, None)["withdraw"]
    # a real move and clearly below the bar
    v = rejudge(old, weak, d, None)
    assert v["withdraw"] and "market moved" in v["reason"]
