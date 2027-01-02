"""Live: what is seen is counted right, what it means is worked out right, and nothing is said without a reason."""
from datetime import datetime, timedelta

import numpy as np

from brain import live as L

SHOT = lambda m, who, where="from the centre of the box", what="Attempt missed": {"text": f"{what}. A Man ({who}) right footed shot {where}.", "time": {"value": m * 60}}
CORNER = lambda m, who: {"text": f"Corner,  {who}. Conceded by A Man.", "time": {"value": m * 60}}
HALF = {"text": "Second Half begins Ajax 0, PSV 0.", "time": {"value": 2700}}


def test_listens():
    said = [SHOT(3, "Ajax"), CORNER(4, "Ajax"), SHOT(47, "PSV Eindhoven", "from outside the box"), HALF, SHOT(50, "Ajax", "from very close range", "Goal!  Ajax 1, PSV 0"), {"text": "Own Goal by A Man, Ajax.  Ajax 1, PSV 1.", "time": {"value": 3600}}, {"text": "Player (PSV Eindhoven) is shown the red card.", "time": {"value": 3700}}]
    seen = L.listen(said, "Ajax", "PSV"); x = L.state(seen, 99)
    assert x["h"]["goals"] == 1 and x["a"]["goals"] == 1 and x["a"]["reds"] == 1 and x["h"]["corners"] == 1 and [z[0] for z in seen][2] == 45
    assert L.worth("from very close range") > L.worth("from the centre of the box") > L.worth("from outside the box") and L.worth("converts the penalty") == .78
    assert L.listen([SHOT(1, "Reds"), SHOT(2, "Blues")], "Ajax", "PSV") is None


def test_more_shots_more_goals_and_the_score_alone_does_not_know():
    calm = {"goals": 0, "xg": .5, "xg15": .1, "shots": 6, "shots15": 2, "corners": 3, "corners15": 1, "reds": 0}; wild = calm | {"xg": 1.8, "xg15": .9, "shots": 15, "shots15": 7, "corners": 8, "corners15": 4}
    a, b = L.more({"h": calm, "a": calm}, 60, (1.5, 1.2)), L.more({"h": wild, "a": calm}, 60, (1.5, 1.2)); assert b["h"][0] > a["h"][0] * 1.1 and b["h"][1] == a["h"][1]
    assert .2 < a["h"][1] < 1.2 and L.more({"h": calm, "a": calm}, 85, (1.5, 1.2))["h"][0] < a["h"][0]


def test_the_price_before_kickoff_is_read_back_into_goals():
    P = np.outer(L.poisson(1.7), L.poisson(.9)); h, d = np.tril(P, -1).sum(), np.trace(P); a, b = L.expected(h, d, 1 - h - d, P[np.add.outer(L.GOALS, L.GOALS) > 2].sum()); assert abs(a - 1.7) < .03 and abs(b - .9) < .03


def test_chances_add_up_and_follow_the_score():
    rest = {"h": (.8, .6), "a": (.4, .5)}; c = lambda *k: L.chance(k, rest, (0, 1), 0); assert abs(sum(c("1", "", w) for w in ("Home", "Draw", "Away")) - 1) < 1e-6 and abs(sum(c("8", "goalnr=2", w) for w in ("Home", "None", "Away")) - 1) < 1e-6
    assert c("8", "goalnr=1", "Home") is None and c("18", "total=0.5", "Over 0.5") > .999 and c("999", "", "x") is None and abs(c("18", "total=1.5", "Over 1.5") - (1 - np.exp(-1.2))) < 1e-6


def test_speaks_only_when_it_sees_more_than_the_price():
    even = {"h": (.6, .6), "a": (.5, .5)}; hot = {"h": (.9, .6), "a": (.5, .5)}; fair = L.chance(("8", "goalnr=1", "Home"), even, (0, 0), 0); sale = {("8", "goalnr=1", "Home"): (round(.97 / fair, 2), fair)}
    assert L.choose(sale, even, (0, 0)) is None and L.choose(sale, hot, (0, 0))["key"][2] == "Home" and L.choose({k: (1.2, p) for k, (_, p) in sale.items()}, hot, (0, 0)) is None


def game(monkeypatch, minute, goals, seen, state="in", done=False):
    monkeypatch.setattr(L, "look", lambda r, g: {"state": state, "done": done, "off": False, "t": minute, "goals": goals, "seen": seen, "x": L.state(seen, minute), "talk": 60, "name": "STATUS_IN"})


def test_two_looks_then_a_pick_then_its_end(monkeypatch):
    seen = [(m, "S", "h", .2) for m in range(35, 60, 2)] + [(m, "C", "h", 0) for m in (40, 50, 55)]; game(monkeypatch, 60, (0, 0), seen); r = {"id": "1", "slug": "x", "home": "Ajax", "away": "PSV", "site_id": "s", "lam": (1.4, 1.2)}; doc, log = {"picks": []}, []
    rest = L.more(L.state(seen, 60), 60, r["lam"]); p = L.chance(("8", "goalnr=1", "Home"), rest, (0, 0), 1); monkeypatch.setattr(L, "on_sale", lambda i: {("8", "goalnr=1", "Home"): (round(.98 / p, 2), p)}); now = datetime.now(L.TZ)
    L.step(doc, [r], {"s": (60, (0, 0))}, now, log); assert not doc["picks"] and doc["on"][0]["shots"][0] == 13
    L.step(doc, [r], {"s": (61, (0, 0))}, now + timedelta(minutes=1), log); q = doc["picks"][0]; assert q["say"] == "Ajax to score next" and q["open"] and "last 13 shots" in q["why"] and "%" not in q["why"] and q["take"] <= q["odds"]
    game(monkeypatch, 66, (1, 0), seen + [(65, "G", "h", .3)]); L.step(doc, [r], {"s": (66, (1, 0))}, now + timedelta(minutes=6), log); assert q["result"] == "won" and not q["open"] and len(doc["picks"]) == 1
    game(monkeypatch, 90, (1, 2), seen + [(65, "G", "h", .3)], "post", True); q["result"] = None; q["key"] = ["18", "total=2.5", "Over 2.5"]; L.step(doc, [r], {}, now + timedelta(minutes=40), log); assert q["result"] == "won" and q["final"] == "1-2"


def test_a_goal_the_site_has_not_seen_yet_keeps_it_quiet(monkeypatch):
    seen = [(m, "S", "h", .2) for m in range(35, 60, 2)]; game(monkeypatch, 60, (0, 0), seen); r = {"id": "1", "slug": "x", "home": "Ajax", "away": "PSV", "site_id": "s", "lam": (1.4, 1.2)}; doc = {"picks": []}; monkeypatch.setattr(L, "on_sale", lambda i: {("8", "goalnr=1", "Home"): (9., .4)})
    for k in range(3):
        L.step(doc, [r], {"s": (60 + k, (1, 0))}, datetime.now(L.TZ), [])
    assert not doc["picks"]
