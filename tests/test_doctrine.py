"""The Doctrine: the Machine's mind in its own language, and Finch's restraints on it."""
import numpy as np
import pandas as pd
import pytest

from machine.doctrine import evolve as EV
from machine.doctrine import lang as L


def test_doctrine_reads_and_writes_itself_exactly():
    d = L.current()
    assert L.parse(d.text()) == L.parse(L.parse(d.text()).text())


def test_the_machine_cannot_grant_itself_new_powers():
    with pytest.raises(AssertionError):
        L.parse("DOCTRINE D9\nMUTABLE SPEAK LIMIT LISTEN NUMBER")
    with pytest.raises(ValueError):
        L.parse("DOCTRINE D9\nDELETE EVIDENCE")
    with pytest.raises(AssertionError):
        L.parse("DOCTRINE D9\nSPEAK WHEN ABOVE NORMAL >= 0.01")   # never below its floor
    with pytest.raises(AssertionError):
        L.parse("DOCTRINE D9\nIGNORE early_prices\nIGNORE team_sheets\nIGNORE table_and_form\nIGNORE shots_and_rates")


def test_variants_are_single_steps_in_what_is_mutable():
    d = L.Doctrine(mutable=frozenset({"SPEAK"}))
    vs = EV.variants(d, None)
    assert vs and all(n.startswith("SPEAK") for n, _ in vs)
    assert all(abs(v.speak - d.speak) <= 0.0201 for _, v in vs)
    abl = {"groups": {"team sheets": {"costs_when_removed": {"hi": -0.001}},
                      "early prices": {"costs_when_removed": {"hi": 0.01}}}}
    names = [n for n, _ in EV.variants(L.Doctrine(), abl)]
    assert "IGNORE team_sheets" in names and "IGNORE early_prices" not in names


def test_day_limits_are_replayed():
    C = pd.DataFrame({"above": [0.3, 0.3, 0.3, 0.3], "strength": [4, 3, 2, 1], "y": [1, 1, 1, 0],
                      "base": [0.5] * 4, "market": ["Match Cards"] * 4, "date": ["d"] * 4, "i": [0, 1, 2, 3]})
    two = L.Doctrine(limits={"cards": 2, "corners": 3, "others": 3})
    c = EV.contribution(C, 4, two)
    assert list(c) == [0.5, 0.5, 0.0, 0.0]
