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


def test_no_leg_under_the_floor_or_less_likely_than_not():
    from machine import finch
    strong = [_match(i, [_call(f"s{i}", 0.6, 0.30 - 0.01 * i, odds=1.35)]) for i in range(6)]
    weak = _match(9, [_call("w", 0.45, 0.02, odds=1.4)])          # less likely than not: never a leg
    cheap = _match(8, [_call("c", 0.9, 0.05, odds=1.05)])        # under the 1.30 floor: never a leg
    for f in strong:
        f["options"][0]["p_base"] = 0.7
    weak["options"][0]["p_base"], cheap["options"][0]["p_base"] = 0.45, 0.9
    doc = {"date": "2030-01-01", "generated_at": "x", "fixtures": strong + [weak, cheap]}
    n = finch.number(doc)
    assert all(l["fixture_id"] < 6 for l in n["legs"]) and n["legs"]


def test_a_match_pick_never_depends_on_the_others():
    import inspect
    from machine.sim import live as SL
    from tests.simfake import sims
    by_id = {"1x2-home": {"market": "1X2", "selection": "Home"}, "over-under-over-1-5": {"market": "Over/Under", "selection": "Over 1.5"}}
    alone = SL.decide({"chances": {"1x2-home": 0.55, "over-under-over-1-5": 0.6}}, by_id, "H", "A",
                      quotes={"1x2-home": {"median": 2.0}, "over-under-over-1-5": {"median": 1.8}},
                      sims=sims({"1x2-home": 0.9, "over-under-over-1-5": 0.9}))["pick"]
    assert alone["id"] == "over-under-over-1-5"     # this match's own reading and simulations only; no day-wide input
    assert "doc" not in inspect.signature(SL.decide).parameters
