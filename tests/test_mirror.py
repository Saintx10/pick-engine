"""The mirror: one correction for every kind of bet, used only when it reads the last week better."""
import random
from datetime import date

from machine import mirror as M


def _rows(n=1500, bias=-0.08, seed=3, days=14):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        p = rng.uniform(0.5, 0.85)
        out.append({"day": f"2026-12-{1 + i % days:02d}", "p": p, "won": int(rng.random() < p + bias)})
    return out


def test_too_little_record_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "STATE", tmp_path / "m.json")
    out = M.learn(_rows(100), today=date(2026, 12, 15))
    assert out["active"] is False
    assert M.chance(0.7) == 0.7


def test_it_learns_the_machine_is_too_sure(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "STATE", tmp_path / "m.json")
    out = M.learn(_rows(), today=date(2026, 12, 15))
    assert out["active"] and out["check"]["better"]
    assert M.chance(0.7) < 0.7
    assert abs(M.chance(0.7) - 0.7) <= M.MAX_SHIFT + 1e-9


def test_it_keeps_the_order_and_knows_no_kind_of_bet(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "STATE", tmp_path / "m.json")
    M.learn(_rows(), today=date(2026, 12, 15))
    qs = [M.chance(p) for p in (0.55, 0.6, 0.7, 0.8, 0.9)]
    assert qs == sorted(qs)
    assert "market" not in M.history.__code__.co_varnames


def test_an_honest_machine_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "STATE", tmp_path / "m.json")
    out = M.learn(_rows(bias=0.0, seed=5), today=date(2026, 12, 15))
    assert abs(M.chance(0.7) - 0.7) < 0.03 or not out["active"]
