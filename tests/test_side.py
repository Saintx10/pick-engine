"""What Nod says beside its main pick, for the slips it suggests; and what is weak goes by itself."""
import json

from brain import side, weak

R = {"market": {"id": "18"}, "claims": [{"market": ["1", "", "Home"]}]}
Q = lambda k, n, say, odds, fair, **m: {"key": [k, "", say], "n": n, "say": say, "odds": odds, "fair": fair, **m}


def test_never_the_main_picks_and_the_best_paid_of_each_kind():
    x = {"s": {"key": ["45", "", "2:1"], "odds": 8.5, "fair": 9.5}, "m": [Q("18", "Total", "Over 2.5", 1.9, 1.95), Q("1", "Result", "Jets", 1.5, 1.55), *(Q(str(100 + i), "Jets bookings total", f"Over {i}.5", 1.5, 1.5 + i / 50) for i in range(6)), Q("60", "1st half - result", "Jets", 2, 2.9), Q("61", "1st half - total", "Over 0.5", 1.3, 1.35), Q("62", "2nd half - total", "Over 0.5", 1.3, 1.35, r="won")], "p": [{"key": ["800", "", "A 2+"], "k": "s", "up": True, "say": "A 2+ shots", "odds": 1.6, "fair": 1.7}], "b": [Q("9", "x", "y", 2, 2)]}
    l = side.pick(x, R); by = {q["b"]: q["f"] for q in l}
    assert "x0" not in by and "x1" not in by and not any(b[0] == "b" for b in by) and [b for b, f in by.items() if f == "cards"] == ["x2", "x3", "x4"] and by["x9"] == "half" and "x8" not in by and "x10" not in by and by["p0"] == "players" and by["s"] == "score"


def test_what_keeps_missing_is_not_said_any_more(tmp_path, monkeypatch):
    d = {str(i): {"m": [Q("18", "Total", "Over 2.5", 1.5, 1.6, r="won" if i % 4 else "lost"), Q("19", "x", "y", 1.5, 1.6, r="won" if i % 4 == 0 else "lost")], "p": [{"key": ["8", "", "z"], "k": "f", "up": True, "say": "z", "odds": 1.5, "fair": 1.6, "r": "lost"}]} for i in range(30)}
    (tmp_path / "2027-01-01.json").write_text(json.dumps(d)); monkeypatch.setattr(weak.every, "MORE", tmp_path); monkeypatch.setattr(weak, "LIST", tmp_path / "weak"); weak.said.cache_clear()
    assert weak.count({i: "football" for i in d}) == {"football": ["m19", "pf+"]} and weak.good("football", {("18", "", ""): 1, ("19", "", ""): 2}) == {("18", "", ""): 1} and weak.good("tennis", {("19", "", ""): 2})
    (tmp_path / "2027-01-01.json").write_text("{}"); assert weak.count({}) == {} and not weak.said("football")
