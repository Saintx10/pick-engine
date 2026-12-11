"""The judge: learns calibration from graded options, never moves a chance far, and picks the longer one."""
import random
from datetime import date

from machine import judge as J


def _rows(n=1200, bias=-0.08, market="Bookings - Over/Under", seed=3):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        p = rng.uniform(0.5, 0.8)
        out.append({"day": f"2026-12-{1 + i % 10:02d}", "fixture": i, "market": market, "selection": "x",
                    "p": p, "normal": p - 0.02, "won": int(rng.random() < p + bias)})
    return out


def test_too_little_record_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(J, "STATE", tmp_path / "j.json"); monkeypatch.setattr(J, "APP", tmp_path / "a.json")
    monkeypatch.setattr(J, "SCHOOL", tmp_path / "none.json")
    out = J.learn(_rows(100), today=date(2026, 12, 11))
    assert out["active"] is False
    assert J.judged(0.7, 0.6, "Corners") == 0.7


def test_it_learns_a_market_that_runs_high(tmp_path, monkeypatch):
    monkeypatch.setattr(J, "STATE", tmp_path / "j.json"); monkeypatch.setattr(J, "APP", tmp_path / "a.json")
    monkeypatch.setattr(J, "SCHOOL", tmp_path / "none.json")
    out = J.learn(_rows() + _rows(800, bias=0.0, market="Corners - Over/Under", seed=4), today=date(2026, 12, 11))
    assert out["active"]
    cards, corners = J.judged(0.7, 0.68, "Total Booking Points"), J.judged(0.7, 0.68, "Corners - Over/Under")
    assert cards < 0.68 and corners > cards
    assert 0.7 - J.MAX_SHIFT <= cards
    assert any("bookings" in line for line in out["lessons"])


def test_worth_at_is_the_break_even_price():
    assert J.worth_at(0.5) == 2.0 and J.worth_at(0.625) == 1.6 and J.worth_at(None) is None


def test_the_longer_one(monkeypatch):
    monkeypatch.setattr(J, "_CACHE", {"s": {"active": False}})
    rec = {"pick": {"id": "a"}, "options": [
        {"id": "a", "market": "Over/Under", "selection": "Over 1.5", "p_base": 0.55, "held": 12},
        {"id": "b", "market": "Handicap", "selection": "Home -1", "p_base": 0.52, "held": 12},
        {"id": "c", "market": "1X2", "selection": "Home", "p_base": 0.58, "held": 12},
        {"id": "d", "market": "Corners", "selection": "Over 9.5", "p_base": 0.61, "held": 9},
        {"id": "e", "market": "Over/Under", "selection": "Over 0.5", "p_base": 0.9, "held": 12}]}
    st = J.stretch(rec)
    assert st["id"] == "c" and st["worth_at"] == round(1 / 0.58, 2)
    assert J.stretch({"options": [{"id": "e", "market": "x", "selection": "y", "p_base": 0.9}]}) is None


def test_the_school_gives_the_judge_a_start(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(J, "STATE", tmp_path / "j.json"); monkeypatch.setattr(J, "APP", tmp_path / "a.json")
    w = {c: 0.0 for c in J.COLS}; w["Bookings"] = -0.4
    (tmp_path / "s.json").write_text(json.dumps({"weights": w}))
    monkeypatch.setattr(J, "SCHOOL", tmp_path / "s.json")
    out = J.learn(_rows(50), today=date(2026, 12, 11))          # too few real results: the school speaks
    assert out["active"] and out["school"]
    assert J.judged(0.7, 0.7, "Bookings - Over/Under") < 0.65
    assert J.judged(0.7, 0.7, "Over/Under") == 0.7
