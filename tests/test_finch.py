import sqlite3

import numpy as np
import pandas as pd
import pytest

from machine import db, relational as R
from machine.finch import holds_up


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


def test_noise_learns_nothing():
    rng = np.random.default_rng(0)
    n = 4000
    res = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=n, freq="6h"), "league": "E0",
                        "mk_h": 1.5, "mk_a": 1.1, "hg": rng.poisson(1.5, n), "ag": rng.poisson(1.1, n)})
    for s in ("h", "a"):
        res[f"perf_gap_{s}"] = rng.normal(0, 0.2, n)
        res[f"rest_gap_{s}"] = rng.normal(0, 0.5, n)
    art = R.fit(res)
    assert art["oos"]["gain_per_game"] >= 0          # never worse than the market on unseen data
    assert abs(R.multiplier(art, {"perf_gap": 0.3, "rest_gap": 1}) - 1) < 0.03


def test_holds_up_needs_price_near_150_and_survival():
    q = {"a": {"median": 1.52, "best": 1.55, "books": 5}, "b": {"median": 2.4, "best": 2.5, "books": 5}}
    nv = {"a": 0.63, "b": 0.40}
    sim = {"worst": {"a": 0.62, "b": 0.45}, "base": {"a": 0.64, "b": 0.46}, "worst_branch": {"a": "x", "b": "y"}}
    from machine import finch
    finch.CATALOG.setdefault("a", {"market": "M", "selection": "A", "rule": {"win": "hg>ag"}})
    out = holds_up(sim, nv, q, {"a", "b"}, None)
    assert out["classification"] == "RELEVANT" and out["pick"]["id"] == "a"
    sim["worst"]["a"] = 0.58  # the attack breaks it
    assert holds_up(sim, nv, q, {"a", "b"}, None)["classification"] == "IRRELEVANT"
