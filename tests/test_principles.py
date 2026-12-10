"""Admin's first principles (8 Dec 2026): how the Machine thinks. They change no number, the Machine can
never change or drop them, and the one about matches is enforced, not just written."""
from dataclasses import replace

from machine.doctrine import lang as L


def test_the_principles_are_written_and_survive_every_revision():
    d = L.current()
    heads = [p.split(".")[0] for p in d.principles]
    assert heads == ["Act without certainty", "Adapt after the move", "Every human life is valuable",
                     "No match is sacrificed"]
    revised = replace(d, speak=0.15)                   # what the Machine's own revision may do...
    assert L.parse(revised.text()).principles == d.principles   # ...keeps every principle, word for word
    assert "PRINCIPLE" not in d.text(principles=False)  # and they are no part of the rules' fingerprint


def _match(i, options):
    return {"fixture_id": i, "kickoff": "2030-01-01T20:00:00+01:00", "competition": "X", "home": f"H{i}",
            "away": f"A{i}", "pick": None, "options": options}


def _call(cid, p, above, odds=1.6):
    return {"id": cid, "market": "1X2", "selection": "Home", "p_base": p, "p_worst": p, "above_normal": above,
            "min_odds": odds, "odds_seen": odds, "priced": True, "knows": True, "reliability": 0.9}


def test_no_match_is_sacrificed_or_padded_into_the_number():
    from machine import finch
    strong = [_match(i, [_call(f"s{i}", 0.6, 0.30 - 0.01 * i)]) for i in range(3)]
    weak = _match(9, [_call("w", 0.45, 0.02, odds=3.5)])          # less likely than not: never a leg
    cheap = _match(8, [_call("c", 0.9, 0.05, odds=1.05)])        # under the 1.30 floor: never a leg
    doc = {"date": "2030-01-01", "generated_at": "x", "fixtures": strong + [weak, cheap]}
    legs = [l["fixture_id"] for l in finch.number(doc)["legs"]]
    assert sorted(legs) == [0, 1, 2]                               # no padding to reach a bigger number
    # each match stands on its own: taking one away changes nothing about the others' legs
    doc2 = {**doc, "fixtures": strong[1:] + [weak, cheap]}
    assert sorted(l["fixture_id"] for l in finch.number(doc2)["legs"]) == [1, 2]
    for f in strong:                                               # and each leg is that match's own best call
        assert next(l for l in finch.number(doc)["legs"] if l["fixture_id"] == f["fixture_id"])["id"] == f["options"][0]["id"]


def test_a_match_pick_never_depends_on_the_others():
    from machine.blackbox import live2 as L2
    by_id = {k: {"market": "M", "selection": k} for k in ("a", "b")}
    normal = {"a": 0.3, "b": 0.5}
    alone = L2.decide({"chances": {"a": 0.55, "b": 0.6}}, {}, by_id, normal, bar=0.14)[0]
    assert alone["id"] == "b"        # decided from this match's own chances only (R20: the likelier to win); no day-wide input
