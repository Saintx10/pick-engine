from machine import elo


def test_update_is_zero_sum_and_moves_leagues():
    e = elo.Elo()
    e.place("A", "L1"); e.place("B", "L2")
    before = e.rating("A") + e.rating("B")
    e.update("A", "B", 3, 0)
    assert e.rating("A") > e.rating("B")
    assert abs(e.rating("A") + e.rating("B") - before) < 1e-6
    assert e.off["L1"] > 0 > e.off["L2"]


def test_place_keeps_rating_on_transfer():
    e = elo.Elo()
    e.place("A", "L1"); e.update("A", "X", 2, 0)
    r = e.rating("A")
    e.place("A", "L2")
    assert abs(e.rating("A") - r) < 1e-6


def test_resolver_is_conservative():
    names = ["Ajax", "AEK", "Sparta Rotterdam", "Man United", "Inter"]
    out = elo.resolve_all({"Ajax Amsterdam": 5, "AEK Larnaca": 5, "Sparta Prague": 5,
                           "Gzira United": 3, "Internazionale": 9}, names)
    assert out["Ajax Amsterdam"] == "Ajax" and out["Internazionale"] == "Inter"
    assert out["AEK Larnaca"] == "AEK Larnaca" and out["Sparta Prague"] == "Sparta Prague"
    assert out["Gzira United"] == "Gzira United"
