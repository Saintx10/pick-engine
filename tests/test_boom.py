"""Boom: the best paid answers, and a record nobody can touch up afterwards."""
import json
from datetime import datetime, timedelta

from brain import boom as B
TZ = B.TZ

SALE = {("1", "", "Home"): (1.9, .515), ("1", "", "Draw"): (3.4, .28), ("18", "total=2.5", "Over 2.5"): (1.9, .48), ("18", "total=3.5", "Under 3.5"): (1.4, .7), ("29", "", "Yes"): (1.9, .53), ("10", "", "Home or Draw"): (1.05, .93), ("47", "", "Home/Home"): (3.5, .25)}


def test_keeps_what_pays_best_and_the_brain_agrees_with():
    l = B.find(SALE, lambda k: 0 if k[0] == "29" else .9, {"1": {"name": "1X2"}}, ("Jets", "Kings")); by = {tuple(q["key"]): q for q in l}
    assert ("29", "", "Yes") not in by and ("10", "", "Home or Draw") not in by                       # the brain disagrees; too short a price
    assert by["1", "", "Home"]["say"] == "Jets" and by["1", "", "Home"]["fair"] == round(1 / .515, 3) and len([q for q in l if 1.8 <= q["odds"] < 2]) == 2
    assert all(B.pays(a) >= B.pays(b) for a, b in zip(l, l[1:]) if a["odds"] == b["odds"])


def test_a_price_that_is_gone_is_not_offered_but_stays():
    l = B.find(SALE, lambda k: .9, {}, ("Jets", "Kings")); n = len(l); B.again(l, {("1", "", "Home"): (2.0, .5)})
    assert len(l) == n and [q["odds"] for q in l if not q.get("gone")] == [2.0] and l[0]["was"] == 1.4


def test_five_a_day_one_from_a_match_and_they_stay(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "HOLD", tmp_path / "boom"); monkeypatch.setattr(B, "PUBLIC", tmp_path); side = {}; monkeypatch.setattr(B.every, "read", lambda d: side)
    now = datetime.now(TZ); ko = (now + timedelta(hours=2)).isoformat(timespec="minutes"); day = ko[:10]
    side |= {str(i): {"b": [{"n": "", "say": "x", "odds": 2.0, "was": 2.0, "fair": 1.9 + i / 100}, {"n": "", "say": "y", "odds": 9.0, "was": 9.0, "fair": 1}]} for i in range(8)}
    m = [{"id": str(i), "sport": "football", "home": "a", "away": "b", "kickoff": ko} for i in range(8)]; B.write(day, m); five = B.read(day)["five"]
    assert [z["id"] for z in five] == list("01234") and {z["bet"] for z in five} == {"b0"}
    side["7"]["b"][0]["fair"] = 1.0; side["0"]["b"][0] |= {"odds": 1.8, "r": "won"}; B.write(day, m); doc = B.read(day)["five"]
    assert [z["id"] for z in doc] == list("01234") and doc[0]["odds"] == 2.0 and doc[0]["last"] == 1.8 and doc[0]["result"] == "won"
    x = json.loads((tmp_path / "boom.json").read_text()); assert x["done"][0]["result"] == "won" and len(x["m"]) == 8 and "key" not in x["m"]["0"][0]


def test_the_fair_chance_puts_claims_in_order_where_there_is_one():
    import numpy as np
    assert B.sure(np.array([.7, 0, 1.2]), np.array([.6, .55, .5])).tolist() == [.7, .55, .5]
