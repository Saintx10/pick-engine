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


def test_ticket_legs_are_real_prices_at_130_or_more(monkeypatch):
    """19 Dec 2026 (Admin): the odds must be real; a leg is a bookmaker's price for that exact market, 1.30 or more."""
    from machine import tickets as T
    monkeypatch.setattr(T.SG, "chance", lambda p, m=None, n=None: p)
    monkeypatch.setattr("machine.finch.live_rule", lambda r, c: None)
    fx = [{"fixture_id": i, "home": f"H{i}", "away": f"A{i}", "kickoff": "2030-01-01T20:00:00+01:00",
           "options": [{"id": "cheap", "market": "M", "selection": "S", "p_said": 0.85, "priced": True, "odds_seen": 1.12},
                       {"id": "own", "market": "M", "selection": "S", "p_said": 0.62},
                       {"id": "ok", "market": "M", "selection": "S", "p_said": 0.6, "priced": True, "odds_seen": 1.62,
                        "priced_by": "Bet365"}]} for i in range(8)]
    day = T.make({"date": "2030-01-01", "fixtures": fx}, now=T._now().replace(year=2029))
    for k in ("climb", "anchor"):
        assert day[k]["legs"] and all(l["id"] == "ok" and l["odds"] == 1.62 and l["book"] == "Bet365" for l in day[k]["legs"])
    assert 6 <= day["climb"]["odds"] <= 10 and day["anchor"]["odds"] >= 1.5


def test_a_match_pick_never_depends_on_the_others():
    import inspect
    from machine.sim import live as SL
    from tests.simfake import sims
    by_id = {"1x2-home": {"market": "1X2", "selection": "Home"}, "over-under-over-1-5": {"market": "Over/Under", "selection": "Over 1.5"}}
    alone = SL.decide({"chances": {"1x2-home": 0.55, "over-under-over-1-5": 0.6}}, by_id, "H", "A",
                      sims=sims({"1x2-home": 0.9, "over-under-over-1-5": 0.9}))["pick"]
    assert alone["id"] == "over-under-over-1-5"     # this match's own reading and simulations only; no day-wide input
    assert "doc" not in inspect.signature(SL.decide).parameters
